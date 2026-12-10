#!/usr/bin/env python3
"""A local stand-in for BCA's SNAP API as connector `bca` uses it: the B2B access token, the bank statement and the
balance inquiry of one KlikBCA Bisnis account, for demos and tests without a BCA account.

    BCA_MOCK_CLIENT_SECRET=dummy-client-secret BCA_MOCK_PUBLIC_KEY=/path/to/test_public.pem \\
        python3 bca/mock/bca_mock.py --port 8910 --client-id dummy-client --partner-id KBCADUMMY1 --account-no 1234567890

Dummy keys only: the client secret must say it is a dummy (a part "dummy" or "test" between - _ or .), and the public
key is the half of a key pair made for the test (`openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048`).
Keys come from the environment, never argv (`ps` shows argv). It listens on 127.0.0.1 only. Never give it a key from
BCA. RSA verification runs the `openssl` command (no third-party Python package); everything else is stdlib.

What it checks and answers (rules from https://developer.bca.co.id/en/Dokumentasi, read 10 Dec 2026):

- POST /openapi/v1.0/access-token/b2b  body exactly {"grantType":"client_credentials"}; X-CLIENT-KEY the client id;
  X-TIMESTAMP ISO 8601 with an offset, within 5 minutes of now; X-SIGNATURE base64 SHA256withRSA over
  "<client id>|<X-TIMESTAMP>", checked with the registered public key. Answers responseCode 2007300, accessToken,
  tokenType "bearer", expiresIn "900" (a string, as BCA sends it). Refusals 401 4017300 (signature) or 400 4007300.
- POST /openapi/v1.0/bank-statement and /openapi/v1.0/balance-inquiry  Authorization: Bearer <a live token> (else 401
  4011400 / 4011100, a token past 900 s included); X-PARTNER-ID and CHANNEL-ID as configured; X-EXTERNAL-ID numeric,
  at most 32 characters and unique per day (a repeat is 409 4091400); X-TIMESTAMP as above; X-SIGNATURE base64
  HMAC-SHA512(client secret, METHOD:path:token:lowercase hex SHA-256 of the body bytes received:X-TIMESTAMP), so a body
  that is not byte for byte what was signed is refused (401 4011401). accountNo must be the configured account.
  The statement answers the lines between fromDateTime and toDateTime, newest first, at most 31 days back (400 4001401
  beyond), at most 20,000 lines (429 4291400), with balance[], totalCreditEntries, totalDebitEntries and detailData[]
  (amount {value: "0.00", currency: "IDR"}, transactionDate, remark, type CREDIT or DEBIT), and echoes
  partnerReferenceNo. The balance inquiry answers accountInfos[0] amount, floatAmount, holdAmount, availableBalance.
- POST /simulate/mutation {type: CREDIT|DEBIT, amount: <whole rupiah or "0.00" text>, remark, at?: ISO 8601}  a new
  line on the account (now when at is missing); the running balance moves with it.
- GET /calls (every request, signatures and tokens redacted), GET /lines, GET /healthz.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIB = timezone(timedelta(hours=7))
TOKEN_TTL = 900
DUMMY = re.compile(r"(^|[-_.])(dummy|test)([-_.]|$)", re.I)


def rsa_verify(public_pem_path: str, message: bytes, signature_b64: str) -> bool:
    """SHA256withRSA (RSASSA-PKCS1-v1_5) verification through the openssl command."""
    try:
        sig = base64.b64decode(signature_b64, validate=True)
    except Exception:
        return False
    with tempfile.TemporaryDirectory() as d:
        sp, mp = os.path.join(d, "sig"), os.path.join(d, "msg")
        open(sp, "wb").write(sig)
        open(mp, "wb").write(message)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", public_pem_path, "-signature", sp, mp],
                           capture_output=True)
        return r.returncode == 0


def parse_ts(ts: str) -> datetime | None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)", ts or ""):
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def money(v: Decimal) -> dict:
    return {"value": f"{v:.2f}", "currency": "IDR"}


class Bank:
    """The mock's state: one account, its lines, live tokens and the X-EXTERNAL-IDs seen per day."""

    def __init__(self, client_id: str, client_secret: str, public_key: str, partner_id: str, channel_id: str,
                 account_no: str, opening: Decimal = Decimal("200000000")):
        self.client_id, self.client_secret, self.public_key = client_id, client_secret, public_key
        self.partner_id, self.channel_id, self.account_no = partner_id, channel_id, account_no
        self.opening = opening
        self.lines: list[dict] = []  # oldest first: {at: datetime, type, amount: Decimal, remark}
        self.tokens: dict[str, datetime] = {}
        self.external_ids: set[tuple[str, str]] = set()
        self.calls: list[dict] = []
        self.lock = threading.Lock()

    def add(self, typ: str, amount, remark: str, at: datetime | None = None) -> dict:
        line = {"at": at or datetime.now(WIB), "type": typ, "amount": Decimal(str(amount)), "remark": remark}
        with self.lock:
            self.lines.append(line)
            self.lines.sort(key=lambda x: x["at"])
        return line

    def balance_at(self, at: datetime) -> Decimal:
        bal = self.opening
        for x in self.lines:
            if x["at"] <= at:
                bal += x["amount"] if x["type"].startswith("C") else -x["amount"]
        return bal


class Handler(BaseHTTPRequestHandler):
    bank: Bank = None  # set by serve()

    def log_message(self, *a):
        pass

    def answer(self, status: int, body: dict):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def refuse(self, status: int, code: str, msg: str):
        self.answer(status, {"responseCode": code, "responseMessage": msg})

    def record(self, raw: bytes):
        h = {k: ("[redacted]" if k.lower() in ("x-signature", "authorization") else v) for k, v in self.headers.items()}
        with self.bank.lock:
            self.bank.calls.append({"method": self.command, "path": self.path, "headers": h, "body": raw.decode("utf-8", "replace")})

    def do_GET(self):
        b = self.bank
        if self.path == "/healthz":
            return self.answer(200, {"ok": True})
        if self.path == "/calls":
            return self.answer(200, {"calls": b.calls})
        if self.path == "/lines":
            return self.answer(200, {"lines": [{"at": x["at"].isoformat(), "type": x["type"], "amount": f"{x['amount']:.2f}", "remark": x["remark"]} for x in b.lines]})
        self.refuse(404, "4040000", "Not found")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.record(raw)
        path = self.path.split("?")[0]
        if path == "/openapi/v1.0/access-token/b2b":
            return self.token(raw)
        if path == "/openapi/v1.0/bank-statement":
            return self.service(raw, path, "14", self.statement)
        if path == "/openapi/v1.0/balance-inquiry":
            return self.service(raw, path, "11", self.balance)
        if path == "/simulate/mutation":
            try:
                d = json.loads(raw)
                at = datetime.fromisoformat(d["at"]) if d.get("at") else None
                line = self.bank.add(d["type"], d["amount"], d["remark"], at)
            except Exception as e:
                return self.answer(400, {"error": str(e)})
            return self.answer(200, {"at": line["at"].isoformat(), "amount": f"{line['amount']:.2f}"})
        self.refuse(404, "4040000", "Not found")

    def fresh(self, ts: str) -> bool:
        t = parse_ts(ts)
        return t is not None and t.utcoffset() is not None and abs((datetime.now(timezone.utc) - t).total_seconds()) <= 300

    def token(self, raw: bytes):
        b = self.bank
        ts, key, sig = self.headers.get("X-TIMESTAMP", ""), self.headers.get("X-CLIENT-KEY", ""), self.headers.get("X-SIGNATURE", "")
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        if body != {"grantType": "client_credentials"}:
            return self.refuse(400, "4007302", "Invalid Mandatory Field grantType")
        if key != b.client_id or not self.fresh(ts):
            return self.refuse(401, "4017300", "Unauthorized. [Unknown client or stale X-TIMESTAMP]")
        if not rsa_verify(b.public_key, f"{key}|{ts}".encode(), sig):
            return self.refuse(401, "4017300", "Unauthorized. [Signature]")
        tok = secrets.token_urlsafe(40)
        with b.lock:
            b.tokens[tok] = datetime.now(timezone.utc) + timedelta(seconds=TOKEN_TTL)
        self.answer(200, {"responseCode": "2007300", "responseMessage": "Successful", "accessToken": tok,
                          "tokenType": "bearer", "expiresIn": str(TOKEN_TTL)})

    def service(self, raw: bytes, path: str, svc: str, run):
        b = self.bank
        auth = self.headers.get("Authorization", "")
        tok = auth[7:] if auth.startswith("Bearer ") else ""
        exp = b.tokens.get(tok)
        if exp is None or exp < datetime.now(timezone.utc):
            return self.refuse(401, f"401{svc}01", "Invalid Token (B2B)")
        ts, ext = self.headers.get("X-TIMESTAMP", ""), self.headers.get("X-EXTERNAL-ID", "")
        if self.headers.get("X-PARTNER-ID") != b.partner_id or self.headers.get("CHANNEL-ID") != b.channel_id:
            return self.refuse(401, f"401{svc}00", "Unauthorized. [Unknown partner or channel]")
        if not self.fresh(ts):
            return self.refuse(400, f"400{svc}01", "Invalid Field Format X-TIMESTAMP")
        if not re.fullmatch(r"[0-9]{1,32}", ext):
            return self.refuse(400, f"400{svc}01", "Invalid Field Format X-EXTERNAL-ID")
        line = f"POST:{path}:{tok}:{hashlib.sha256(raw).hexdigest()}:{ts}"
        want = base64.b64encode(hmac.new(b.client_secret.encode(), line.encode(), hashlib.sha512).digest()).decode()
        if not hmac.compare_digest(self.headers.get("X-SIGNATURE", ""), want):
            return self.refuse(401, f"401{svc}00", "Unauthorized. [Signature]")
        day = datetime.now(WIB).strftime("%Y-%m-%d")
        with b.lock:
            if (day, ext) in b.external_ids:
                return self.refuse(409, f"409{svc}00", "Conflict")
            b.external_ids.add((day, ext))
        try:
            body = json.loads(raw)
        except ValueError:
            return self.refuse(400, f"400{svc}00", "Bad Request")
        if body.get("accountNo") != b.account_no:
            return self.refuse(404, f"404{svc}11", "Invalid Account")
        if not body.get("partnerReferenceNo"):
            return self.refuse(400, f"400{svc}02", "Invalid Mandatory Field partnerReferenceNo")
        run(body, svc)

    def statement(self, body: dict, svc: str):
        b = self.bank
        start, end = parse_ts(body.get("fromDateTime", "")), parse_ts(body.get("toDateTime", ""))
        if start is None or end is None or start > end:
            return self.refuse(400, "4001401", "Invalid Field Format fromDateTime/toDateTime")
        if start < datetime.now(WIB) - timedelta(days=31):
            return self.refuse(400, "4001401", "Invalid Field Format fromDateTime (31 days at most)")
        lines = [x for x in b.lines if start <= x["at"] <= end]
        if len(lines) > 20000:
            return self.refuse(429, "4291400", "Too Many Requests")
        cr = [x for x in lines if x["type"].startswith("C")]
        db = [x for x in lines if not x["type"].startswith("C")]
        opening, closing = b.balance_at(start - timedelta(microseconds=1)), b.balance_at(end)
        self.answer(200, {
            "responseCode": "2001400", "responseMessage": "Successful",
            "referenceNo": datetime.now(WIB).strftime("%Y%m%d%H%M%S") + secrets.token_hex(4),
            "partnerReferenceNo": body["partnerReferenceNo"],
            "balance": [{"amount": dict(money(closing), dateTime=end.isoformat()),
                         "startingBalance": dict(money(opening), dateTime=start.isoformat()),
                         "endingBalance": dict(money(closing), dateTime=end.isoformat())}],
            "totalCreditEntries": {"numberOfEntries": str(len(cr)), "amount": money(sum((x["amount"] for x in cr), Decimal(0)))},
            "totalDebitEntries": {"numberOfEntries": str(len(db)), "amount": money(sum((x["amount"] for x in db), Decimal(0)))},
            "detailData": [{"amount": money(x["amount"]), "transactionDate": x["at"].isoformat(timespec="seconds"),
                            "remark": x["remark"], "type": x["type"]} for x in reversed(lines)],
        })

    def balance(self, body: dict, svc: str):
        b = self.bank
        bal = b.balance_at(datetime.now(WIB))
        self.answer(200, {"responseCode": "2001100", "responseMessage": "Successful",
                          "referenceNo": secrets.token_hex(8), "partnerReferenceNo": body["partnerReferenceNo"],
                          "accountNo": b.account_no, "name": "PT CONTOH DUMMY",
                          "accountInfos": [{"amount": money(bal), "floatAmount": money(Decimal(0)),
                                            "holdAmount": money(Decimal(0)), "availableBalance": money(bal)}]})


def serve(bank: Bank, port: int = 0) -> ThreadingHTTPServer:
    """Start the mock on 127.0.0.1 in a background thread; port 0 picks a free one (server.server_port)."""
    handler = type("BoundHandler", (Handler,), {"bank": bank})
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8910)
    ap.add_argument("--client-id", default="dummy-client")
    ap.add_argument("--partner-id", default="KBCADUMMY1")
    ap.add_argument("--channel-id", default="95051")
    ap.add_argument("--account-no", default="1234567890")
    a = ap.parse_args()
    secret, pub = os.environ.get("BCA_MOCK_CLIENT_SECRET", ""), os.environ.get("BCA_MOCK_PUBLIC_KEY", "")
    if not DUMMY.search(secret):
        sys.exit("BCA_MOCK_CLIENT_SECRET must be a dummy value (a part 'dummy' or 'test'); never a key from BCA")
    if not os.path.isfile(pub):
        sys.exit("BCA_MOCK_PUBLIC_KEY must name a PEM public key file made for the test")
    srv = serve(Bank(a.client_id, secret, pub, a.partner_id, a.channel_id, a.account_no), a.port)
    print(f"bca mock on http://127.0.0.1:{srv.server_port}", flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    main()
