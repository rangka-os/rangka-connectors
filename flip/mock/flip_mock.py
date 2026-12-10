#!/usr/bin/env python3
"""A local stand-in for Flip for Business's Money Transfer API as connector `flip` uses it: create a transfer from the
deposit, check an account holder, read the balance, and send the DONE / CANCELLED callback, for demos and tests
without a Flip account.

    FLIP_MOCK_SECRET_KEY=dummy-secret FLIP_MOCK_VALIDATION_TOKEN=dummy-token FLIP_MOCK_PUBLIC_KEY=/path/to/test_public.pem \\
        python3 flip/mock/flip_mock.py --port 8911 --hook-url http://127.0.0.1:8080/hooks/<org>/flip/disbursement_done

Dummy values only: the secret key and the validation token must say they are a dummy (a part "dummy" or "test"
between - _ or .), and the public key is the half of a key pair made for the test. Values come from the environment,
never argv. It listens on 127.0.0.1 only. Never give it a key from Flip. RSA verification runs the `openssl` command;
everything else is stdlib.

Rules (https://docs.flip.id, read 10 Dec 2026; the shapes are the OpenAPI the pages embed):

- Every call: HTTP Basic with the secret key as user name and an empty password, else 401 {name, message, status}.
- Signed APIs (POST /api/v3/disbursement, GET /api/v3/get-disbursement, GET /api/v3/disbursement): X-Signature must be
  base64 SHA256withRSA over Flip's payload: the query parameters in the order sent, then the body's top-level keys in
  the order sent, every value as a string, as compact JSON with Money Transfer escaping (/ and UTF-8 kept, & < > as
  \\u0026 \\u003c \\u003e); {} with no parameters. Else 403. So a JSON body whose values are not all strings, or a GET
  signed over an empty text, is refused, as Flip does once signing is enabled.
- POST /api/v3/disbursement: idempotency-key required (letters, digits, hyphens), else 422. The same key again
  answers the first transfer and charges nothing (until that transfer is CANCELLED: Flip then deletes the key and
  the same key makes a new transfer); a new key debits amount + fee (2500) from the deposit or answers
  422 code 1035 when the deposit is short. account_number, bank_code and amount are required (422 code 1001). The
  answer is the transaction with status PENDING and a 19-digit id as a JSON number, as Flip sends it.
- POST /api/v2/disbursement/bank-account-inquiry (not signed): Flip's dummy accounts (list-dummy-acc) answer their
  documented status; any other number answers SUCCESS with a made-up holder. GET /api/v2/general/balance (not signed).
- POST /simulate/done/<id> and /simulate/cancel/<id>?reason=INACTIVE_ACCOUNT: the transfer ends (a cancel gives amount
  and fee back to the deposit) and the callback goes to --hook-url as application/x-www-form-urlencoded data=<the
  transaction as PHP's json_encode writes it, / escaped> & token=<validation token>. POST /simulate/redeliver[?token=x]
  sends the last callback again (optionally with another token).
- GET /calls (every request, secrets redacted), GET /callbacks (what the hook answered), GET /healthz.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIB = timezone(timedelta(hours=7))
FEE = 2500
DUMMY = re.compile(r"(^|[-_.])(dummy|test)([-_.]|$)", re.I)
KEY = re.compile(r"^[A-Za-z0-9-]+$")
SIGNED = {("POST", "/api/v3/disbursement"), ("GET", "/api/v3/get-disbursement"), ("GET", "/api/v3/disbursement")}
# https://docs.flip.id/docs/money-transfer/list-dummy-acc/ (sandbox, bank account inquiry)
DUMMY_ACCOUNTS = {
    ("bri", "570000002233331"): ("Dummy Bank Account BRI A", "SUCCESS"),
    ("bri", "570000002233332"): ("Dummy Bank Account BRI B", "INVALID_ACCOUNT_NUMBER"),
    ("bri", "570000002233333"): ("Dummy Bank Account BRI C", "BLACK_LISTED"),
    ("bri", "570000002233334"): ("Dummy Bank Account BRI D", "SUSPECTED_ACCOUNT"),
    ("bni", "6700012345"): ("Dummy Bank Account BNI A", "SUCCESS"),
    ("bni", "6700012346"): ("Dummy Bank Account BNI B", "INVALID_ACCOUNT_NUMBER"),
    ("bni", "6700012347"): ("Dummy Bank Account BNI C", "BLACK_LISTED"),
    ("bni", "6700012348"): ("Dummy Bank Account BNI D", "SUSPECTED_ACCOUNT"),
    ("mandiri", "1360006473001"): ("Dummy Bank Account Mandiri A", "SUCCESS"),
    ("mandiri", "1360006473002"): ("Dummy Bank Account Mandiri B", "INVALID_ACCOUNT_NUMBER"),
    ("bsm", "7101234567"): ("Dummy Bank Account BSI A", "SUCCESS"),
}


def rsa_verify(public_pem_path: str, message: bytes, signature_b64: str) -> bool:
    try:
        sig = base64.b64decode(signature_b64, validate=True)
    except Exception:
        return False
    with tempfile.TemporaryDirectory() as d:
        sp, mp = os.path.join(d, "sig"), os.path.join(d, "msg")
        open(sp, "wb").write(sig)
        open(mp, "wb").write(message)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", public_pem_path, "-signature", sp, mp], capture_output=True)
        return r.returncode == 0


def flip_payload(query: list[tuple[str, str]], body: "OrderedDict | None") -> bytes:
    """Flip's Money Transfer signature payload: query then body parameters, first occurrence of a name wins, every
    value as a string, compact JSON, / and UTF-8 unescaped, & < > as \\u0026 \\u003c \\u003e; {} when empty."""
    params: OrderedDict = OrderedDict()
    for k, v in query:
        params.setdefault(k, v)
    for k, v in (body or {}).items():
        params.setdefault(k, v if isinstance(v, str) else json.dumps(v))
    if not params:
        return b"{}"
    s = json.dumps(params, separators=(",", ":"), ensure_ascii=False)
    return s.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").encode()


def php_json(d: dict) -> str:
    """PHP's json_encode default: compact, / escaped as \\/, non-ASCII as \\uXXXX."""
    return json.dumps(d, separators=(",", ":")).replace("/", "\\/")


class Flip:
    def __init__(self, secret_key: str, validation_token: str, public_key: str, hook_url: str = "", balance: int = 100_000_000):
        self.secret_key, self.validation_token, self.public_key, self.hook_url = secret_key, validation_token, public_key, hook_url
        self.balance = balance
        self.tx: dict[str, dict] = {}       # id -> transaction
        self.by_key: dict[str, str] = {}    # idempotency key -> id
        self.calls: list[dict] = []
        self.callbacks: list[dict] = []
        self.last_callback: dict | None = None
        self.seq = 1234567890123400000
        self.lock = threading.Lock()

    def callback(self, t: dict, token: str | None = None) -> int:
        data = dict(t, id=str(t["id"]), user_id=str(t["user_id"]), amount=str(t["amount"]))
        form = urllib.parse.urlencode({"data": php_json(data), "token": self.validation_token if token is None else token}).encode()
        self.last_callback = {"t": t}
        status = 0
        if self.hook_url:
            req = urllib.request.Request(self.hook_url, data=form, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    status = r.status
            except urllib.error.HTTPError as e:
                status = e.code
        self.callbacks.append({"id": str(t["id"]), "status": t["status"], "answer": status})
        return status


class Handler(BaseHTTPRequestHandler):
    flip: Flip = None

    def log_message(self, *a):
        pass

    def answer(self, status: int, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=UTF-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def gate(self, method: str, raw: bytes) -> bool:
        """Basic auth and, on a signed API, X-Signature over Flip's payload. Answers and returns False on refusal."""
        f = self.flip
        h = {k: ("[redacted]" if k.lower() in ("x-signature", "authorization") else v) for k, v in self.headers.items()}
        with f.lock:
            f.calls.append({"method": method, "path": self.path, "headers": h, "body": raw.decode("utf-8", "replace")})
        want = "Basic " + base64.b64encode((f.secret_key + ":").encode()).decode()
        if self.headers.get("Authorization") != want:
            self.answer(401, {"name": "Unauthorized", "message": "Your request was made with invalid credentials.", "status": 401})
            return False
        u = urllib.parse.urlsplit(self.path)
        if (method, u.path) in SIGNED:
            body = None
            if raw:
                try:
                    body = json.loads(raw, object_pairs_hook=OrderedDict)
                except ValueError:
                    body = None
            payload = flip_payload(urllib.parse.parse_qsl(u.query, keep_blank_values=True), body)
            if not rsa_verify(f.public_key, payload, self.headers.get("X-Signature", "")):
                self.answer(403, {"name": "Forbidden", "message": "Invalid signature", "status": 403})
                return False
        return True

    def do_GET(self):
        f = self.flip
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/healthz":
            return self.answer(200, {"ok": True})
        if u.path == "/calls":
            return self.answer(200, {"calls": f.calls})
        if u.path == "/callbacks":
            return self.answer(200, {"callbacks": f.callbacks})
        if not self.gate("GET", b""):
            return
        if u.path == "/api/v2/general/balance":
            return self.answer(200, {"balance": f.balance})
        if u.path == "/api/v3/get-disbursement":
            q = dict(urllib.parse.parse_qsl(u.query))
            tid = q.get("id") or f.by_key.get(q.get("idempotency-key", ""), "")
            if tid in f.tx:
                return self.answer(200, f.tx[tid])
            return self.answer(422, {"code": "VALIDATION_ERROR", "errors": [{"attribute": "id", "code": 1099, "message": "Disbursement not found"}]})
        self.answer(404, {"name": "Not Found", "status": 404})

    def do_POST(self):
        f = self.flip
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        u = urllib.parse.urlsplit(self.path)
        if u.path.startswith("/simulate/"):
            return self.simulate(u)
        if not self.gate("POST", raw):
            return
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            return self.answer(422, {"code": "VALIDATION_ERROR", "errors": [{"attribute": "body", "code": 1001, "message": "Body is not JSON"}]})
        if u.path == "/api/v3/disbursement":
            return self.create(body)
        if u.path == "/api/v2/disbursement/bank-account-inquiry":
            acc, bank = str(body.get("account_number", "")), str(body.get("bank_code", ""))
            if not acc or not bank:
                return self.answer(422, {"code": "VALIDATION_ERROR", "errors": [{"attribute": "account_number", "code": 1001, "message": "Account number cannot be empty"}]})
            holder, status = DUMMY_ACCOUNTS.get((bank, acc), (f"PENERIMA {acc[-4:]}", "SUCCESS"))
            return self.answer(200, {"bank_code": bank, "account_number": acc, "account_holder": holder, "status": status,
                                     "inquiry_key": body.get("inquiry_key", ""), "is_virtual_account": False})
        self.answer(404, {"name": "Not Found", "status": 404})

    def create(self, body: dict):
        f = self.flip
        key = self.headers.get("idempotency-key", "")
        if not KEY.match(key):
            return self.answer(422, {"code": "VALIDATION_ERROR", "errors": [{"attribute": "idempotency-key", "code": 1001, "message": "Idempotency key is invalid"}]})
        errs = [{"attribute": a, "code": 1001, "message": f"{a} cannot be empty"} for a in ("account_number", "bank_code", "amount") if not body.get(a)]
        if errs:
            return self.answer(422, {"code": "VALIDATION_ERROR", "errors": errs})
        with f.lock:
            if key in f.by_key:
                return self.answer(200, f.tx[f.by_key[key]])
            amount = int(body["amount"])
            if f.balance < amount + FEE:
                return self.answer(422, {"code": "VALIDATION_ERROR", "errors": [{"attribute": "balance", "code": 1035, "message": "Balance is not enough"}]})
            f.balance -= amount + FEE
            f.seq += 1
            tid = str(f.seq)
            now = datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S")
            t = {"id": int(tid), "user_id": 20, "amount": amount, "status": "PENDING", "reason": "", "timestamp": now,
                 "bank_code": body["bank_code"], "account_number": body["account_number"], "recipient_name": "-",
                 "sender_bank": "bri", "remark": body.get("remark", ""), "receipt": "", "time_served": "0000-00-00 00:00:00",
                 "bundle_id": 0, "company_id": 7, "recipient_city": int(body.get("recipient_city") or 391),
                 "created_from": "API", "direction": "DOMESTIC_TRANSFER", "sender": None, "fee": FEE,
                 "beneficiary_email": body.get("beneficiary_email", ""), "idempotency_key": key, "is_virtual_account": False}
            f.tx[tid], f.by_key[key] = t, tid
        self.answer(200, t)

    def simulate(self, u):
        f = self.flip
        q = dict(urllib.parse.parse_qsl(u.query))
        parts = u.path.split("/")
        if u.path == "/simulate/redeliver":
            if not f.last_callback:
                return self.answer(404, {"error": "no callback yet"})
            return self.answer(200, {"hook": f.callback(f.last_callback["t"], q.get("token"))})
        if len(parts) == 4 and parts[2] in ("done", "cancel") and parts[3] in f.tx:
            with f.lock:
                t = f.tx[parts[3]]
                if t["status"] != "PENDING":
                    return self.answer(409, {"error": "already " + t["status"]})
                if parts[2] == "done":
                    t.update(status="DONE", time_served=datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S"),
                             receipt=f"https://flip-receipt.example/debit_receipt/{parts[3]}.jpg", recipient_name=f"PENERIMA {t['account_number'][-4:]}")
                else:
                    t.update(status="CANCELLED", reason=q.get("reason", "INACTIVE_ACCOUNT"))
                    f.balance += t["amount"] + t["fee"]
                    f.by_key.pop(t["idempotency_key"], None)  # Flip deletes the key of a cancelled transfer
            return self.answer(200, {"hook": f.callback(t)})
        self.answer(404, {"error": "unknown simulation or transaction"})


def serve(flip: Flip, port: int = 0) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"flip": flip})
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8911)
    ap.add_argument("--hook-url", default="")
    ap.add_argument("--balance", type=int, default=100_000_000)
    a = ap.parse_args()
    key, token, pub = (os.environ.get(n, "") for n in ("FLIP_MOCK_SECRET_KEY", "FLIP_MOCK_VALIDATION_TOKEN", "FLIP_MOCK_PUBLIC_KEY"))
    if not DUMMY.search(key) or not DUMMY.search(token):
        sys.exit("FLIP_MOCK_SECRET_KEY and FLIP_MOCK_VALIDATION_TOKEN must be dummy values (a part 'dummy' or 'test')")
    if not os.path.isfile(pub):
        sys.exit("FLIP_MOCK_PUBLIC_KEY must name a PEM public key file made for the test")
    srv = serve(Flip(key, token, pub, a.hook_url, a.balance), a.port)
    print(f"flip mock on http://127.0.0.1:{srv.server_port}", flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    main()
