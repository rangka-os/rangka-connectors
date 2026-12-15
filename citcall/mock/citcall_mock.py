#!/usr/bin/env python3
"""A local stand-in for the Citcall HTTP API v3 (SMS, SMS OTP, missed-call OTP and the delivery report callback), for
demos and tests of connector `citcall` without an account, and of the kernel's sms notify step through
`notify.sms.call: citcall.notify_sms` (rangka-os contract 0136 section 4).

    CITCALL_MOCK_API_KEY=test-dummy-citcall-key python3 citcall/mock/citcall_mock.py serve --port 8941 \
        [--sender-id contoh] [--balance 100000] [--callback-url http://127.0.0.1:8080/hooks/<org>/citcall/delivery_report]

Dummy keys only: the mock listens on 127.0.0.1 only, reads its key from CITCALL_MOCK_API_KEY (not argv, which `ps`
shows), refuses a key that does not say it is a dummy (a part "dummy" or "test" between - _ or .), and never prints
it. Synthetic data only. Stdlib only.

It answers as https://docs.citcall.com describes (sections Authorization, API reference, Callback, Response Code):
- POST /v3/sms, /v3/smsotp   {msisdn, senderid, text, callback_url?, client_id?}
- POST /v3/motp              {msisdn, retry 0-4, callback_url?, client_id?}  the answer's token is the caller number
- Authorization: "Apikey <key>". Citcall answers business errors with HTTP 200 and `rc` != 0, so does the mock:
  rc 98 authorization failed (no or malformed header), 96 API key not found (another key), 42 invalid msisdn,
  44 sender id closed (not an approved sender id), 14 insufficient balance, 88 missing parameter (a mock code: the
  docs' table has no code for an empty text; a flow reads `ok`, never a specific code).
- A number is read the way Citcall's examples write it: 08..., 62... or +62..., spaces, dots, dashes and brackets
  allowed; the answer's msisdn is 62... (SMS) or +62... (missed call), as in the docs' examples.
- Price: 450 per SMS part (160 characters for one part, 153 per part beyond), 300 per missed call; taken from the
  balance (--balance).
- Every accepted message is kept with its client_id; Citcall has no idempotency of its own, so the same client_id
  twice is two messages here as at Citcall (the kernel's idempotency on input.message_ref is what sends once).
- GET  /calls                    every request (Authorization masked), for tests
- GET  /messages                 the accepted messages
- POST /simulate/deliver/<trxid> [?result=1|0]  posts the delivery report of that message to its callback_url (or
                                  --callback-url), in the docs' callback shape; answers {"hook_status": <status>}
- POST /simulate/next            body {"status": 429} makes the next send answer that HTTP status (rate limit, outage)
- POST /simulate/balance         body {"balance": n}
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIB = timezone(timedelta(hours=7))
PRICE_SMS, PRICE_MISCALL = 450, 300


def dummy_key(secret: str) -> bool:
    """True for a key that says it is a dummy: a real key must never reach a mock."""
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret or "", re.IGNORECASE))


def normalize_msisdn(raw) -> str | None:
    """62... digits of an Indonesian mobile number written 08..., 8..., 62... or +62..., else None."""
    if not isinstance(raw, str):
        return None
    s = re.sub(r"[\s.\-()]", "", raw)
    if s.startswith("+"):
        s = s[1:]
        if not s.startswith("62"):
            return None
    if not s.isdigit():
        return None
    if s.startswith("0"):
        s = "62" + s[1:]
    elif s.startswith("8"):
        s = "62" + s
    if s.startswith("620"):
        s = "62" + s[3:]
    if not s.startswith("628") or not 10 <= len(s) <= 15:
        return None
    return s


def sms_parts(text: str) -> int:
    return 1 if len(text) <= 160 else -(-len(text) // 153)


class State:
    def __init__(self, api_key: str, sender_ids=("contoh",), balance: int = 100_000, callback_url: str | None = None):
        if not dummy_key(api_key):
            raise ValueError("the mock takes dummy keys only (a part dummy or test)")
        self.api_key, self.sender_ids, self.balance, self.callback_url = api_key, set(sender_ids), int(balance), callback_url
        self.lock = threading.Lock()
        self.calls: list[dict] = []
        self.messages: list[dict] = []
        self.next_status: list[int] = []
        self.seq = 0

    def trxid(self) -> str:
        self.seq += 1
        return datetime.now(WIB).strftime("%Y%m%d%H%M%S") + f"{self.seq:04d}"

    def send(self, route: str, auth: str, body: dict) -> tuple[int, dict]:
        """(HTTP status, answer) of one send."""
        with self.lock:
            if self.next_status:
                st = self.next_status.pop(0)
                return st, {"rc": st, "info": "Too many requests" if st == 429 else "Service unavailable"}
            m = re.fullmatch(r"Apikey (\S+)", auth or "")
            if not m:
                return 200, {"rc": 98, "info": "Authorization failed"}
            if m.group(1) != self.api_key:
                return 200, {"rc": 96, "info": "API key not found"}
            msisdn = normalize_msisdn(body.get("msisdn"))
            if msisdn is None:
                return 200, {"rc": 42, "info": "Invalid msisdn"}
            client_id = body.get("client_id")
            if route == "motp":
                retry = str(body.get("retry", "0"))
                if retry not in ("0", "1", "2", "3", "4"):
                    return 200, {"rc": 88, "info": "Missing or invalid parameter retry"}
                if self.balance < PRICE_MISCALL:
                    return 200, {"rc": 14, "info": "Insufficient balance"}
                self.balance -= PRICE_MISCALL
                trx = self.trxid()
                token = "6221" + trx[-8:]
                msg = {"route": route, "trxid": trx, "msisdn": "+" + msisdn, "token": token, "client_id": client_id,
                       "callback_url": body.get("callback_url"), "price": PRICE_MISCALL}
                self.messages.append(msg)
                out = {"rc": 0, "trxid": trx, "msisdn": "+" + msisdn, "token": token, "gateway": 0}
                if client_id is not None:
                    out["client_id"] = client_id
                return 200, out
            text, sender = body.get("text"), body.get("senderid")
            if not isinstance(text, str) or not text:
                return 200, {"rc": 88, "info": "Missing parameter text"}
            if sender not in self.sender_ids:
                return 200, {"rc": 44, "info": "Sender ID closed"}
            parts = sms_parts(text)
            price = PRICE_SMS * parts
            if self.balance < price:
                return 200, {"rc": 14, "info": "Insufficient balance"}
            self.balance -= price
            trx = self.trxid()
            msg = {"route": route, "trxid": trx, "msisdn": msisdn, "senderid": sender, "text": text, "client_id": client_id,
                   "callback_url": body.get("callback_url"), "price": price, "sms_count": parts}
            self.messages.append(msg)
            out = {"rc": 0, "info": "Ok", "sms_count": parts, "senderid": sender, "msisdn": msisdn, "text": text,
                   "trxid": trx, "currency": "IDR", "price": str(price)}
            if client_id is not None:
                out["client_id"] = client_id
            return 200, out

    def report(self, trxid: str, result: str = "1") -> tuple[int, dict]:
        """The callback body of a message (docs, Callback) and the URL it goes to."""
        msg = next((x for x in self.messages if x["trxid"] == trxid), None)
        if not msg:
            return 0, {}
        now = datetime.now(WIB)
        if msg["route"] == "motp":
            body = {"rc": 0, "trxid": trxid, "msisdn": msg["msisdn"], "via": "gsm", "token": msg["token"],
                    "dial_code": "200" if result == "1" else "486", "dial_status": "ANSWERED" if result == "1" else "BUSY",
                    "call_status": "CALLED", "price": str(msg["price"]), "result": "0" if result == "1" else "1"}
        else:
            body = {"trxid": trxid, "result": result, "description": "Delivered" if result == "1" else "Failed",
                    "currency": "IDR", "price": str(msg["price"] if result == "1" else 0)}
        body["reported_date"] = now.strftime("%Y-%m-%d %H:%M:%S")
        body["reported_date_iso"] = now.isoformat(timespec="seconds")
        if msg.get("client_id") is not None:
            body["client_id"] = msg["client_id"]
        url = msg.get("callback_url") or self.callback_url
        if not url:
            return 0, body
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, body
        except urllib.error.HTTPError as e:
            return e.code, body
        except OSError:
            return 0, body


def handler(st: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code: int, obj):
            raw = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def body(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                return json.loads(raw or b"{}"), raw
            except ValueError:
                return None, raw

        def do_GET(self):
            if self.path == "/calls":
                with st.lock:
                    return self.send(200, {"calls": list(st.calls)})
            if self.path == "/messages":
                with st.lock:
                    return self.send(200, {"messages": list(st.messages), "balance": st.balance})
            self.send(404, {"rc": 404, "info": "Not found"})

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            body, raw = self.body()
            if path.startswith("/simulate/"):
                return self.simulate(path, body or {})
            auth = self.headers.get("Authorization", "")
            with st.lock:
                st.calls.append({"method": "POST", "path": path, "authorization": "REDACTED" if auth else "",
                                 "body": body, "at": int(time.time())})
            if body is None or not isinstance(body, dict):
                return self.send(400, {"rc": 88, "info": "Body is not JSON"})
            route = {"/v3/sms": "sms", "/v3/smsotp": "smsotp", "/v3/motp": "motp"}.get(path)
            if not route:
                return self.send(404, {"rc": 404, "info": "Not found"})
            code, out = st.send(route, auth, body)
            self.send(code, out)

        def simulate(self, path: str, body: dict):
            parts = path.strip("/").split("/")
            if parts[1:2] == ["deliver"] and len(parts) == 3:
                q = self.path.split("?", 1)[1] if "?" in self.path else ""
                result = "0" if "result=0" in q else "1"
                code, sent = st.report(parts[2], result)
                return self.send(200 if sent else 404, {"hook_status": code, "report": sent})
            if parts[1:] == ["next"]:
                with st.lock:
                    st.next_status.append(int(body.get("status") or 429))
                return self.send(200, {"queued": True})
            if parts[1:] == ["balance"]:
                with st.lock:
                    st.balance = int(body.get("balance") or 0)
                return self.send(200, {"balance": st.balance})
            self.send(404, {"error": "no such simulation"})

    return H


def make_server(port: int, api_key: str, sender_ids=("contoh",), balance: int = 100_000, callback_url: str | None = None):
    st = State(api_key, sender_ids, balance, callback_url)
    return ThreadingHTTPServer(("127.0.0.1", port), handler(st)), st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8941)
    s.add_argument("--sender-id", action="append", default=None, help="an approved sender id (repeat; default contoh)")
    s.add_argument("--balance", type=int, default=100_000)
    s.add_argument("--callback-url", default=None, help="the kernel hook: http://<kernel>/hooks/<org>/citcall/delivery_report")
    a = ap.parse_args(argv)
    key = os.environ.get("CITCALL_MOCK_API_KEY", "")
    if not dummy_key(key):
        ap.error("set CITCALL_MOCK_API_KEY to a dummy key (a part dummy or test, e.g. test-dummy-citcall-key); never a real key")
    srv, _ = make_server(a.port, key, a.sender_id or ["contoh"], a.balance, a.callback_url)
    print(f"citcall mock: http://127.0.0.1:{srv.server_address[1]}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
