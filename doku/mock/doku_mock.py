#!/usr/bin/env python3
"""A local stand-in for the DOKU Non-SNAP Checkout API, for demos and tests without a DOKU account.

    DOKU_MOCK_SECRET_KEY=SK-test-dummy-demo python3 doku/mock/doku_mock.py --port 8901 --client-id BRN-0001-CONTOH \
        --notify-url http://127.0.0.1:8080/hooks/<org>/doku/payment_notified

Dummy keys only. The mock signs any notification it is asked for (/simulate/*), without authentication: it is a
signing oracle for its key. So it listens on 127.0.0.1 only, reads the key from DOKU_MOCK_SECRET_KEY (not argv, which
`ps` shows), and refuses a key that does not say it is a dummy (a part "dummy" or "test" between - _ or .). Never give it a
key from DOKU Back Office, sandbox or production.

Stdlib only. What it does, in DOKU's formats (rangka connector doku, research in Juragan's
reports/keputusan-riset/doku-connector.md):

- POST /checkout/v1/payment  checks Client-Id and the signature (HMACSHA256= + base64 HMAC-SHA256 over Client-Id,
  Request-Id, Request-Timestamp, Request-Target and Digest lines), answers like DOKU Checkout (response.payment.url,
  token_id, expired_date). A bad signature is 401 {"error": {"code": "invalid_signature"}}.
- GET  /checkout-link-v2/<token>  a small page standing in for DOKU's payment page (QRIS text and a pay button).
- POST /simulate/pay/<token>[?status=FAILED][&channel=QRIS_DOKU|VIRTUAL_ACCOUNT_BCA|CREDIT_CARD]  marks the payment and
  sends the signed HTTP notification to --notify-url, the way DOKU's sandbox simulator does, in the shape of DOKU's
  sample for that channel; answers with the notification's status code.
- POST /simulate/refund/<token>[?amount=N]  a paid payment refunded from Back Office (all, or N), as DOKU's samples
  show it: no transaction.type, original_request_id DOKU's Back Office refund id (BO-...), not the payment's. A full
  refund is status REFUNDED with no refund amount (the card refund notification); a partial one PARTIAL_REFUNDED with
  transaction.amount and refund.amount as texts ("500"; the status API's partial refund). Not money in.
- POST /simulate/void/<token>  a paid payment voided before settlement: status VOIDED, a BO- id, the whole amount.
- POST /simulate/notify  body {"invoice_number", "amount", "status", "channel", "original_request_id", "type"}: a
  notification for an invoice without Checkout (a static QRIS paid at the counter); channel QRIS_DOKU by default, type
  only when given.
- GET  /calls  every request it received (for tests).

Shapes, from DOKU's notification samples (developers.doku.com/get-started-with-doku-api/notification/
http-notification-sample-non-snap): QRIS is service QRIS, acquirer DOKU, channel QRIS_DOKU, no
transaction.original_request_id, no type, order.amount a decimal ("20000.00"); a virtual account carries
original_request_id and no type; a card sale carries type SALE and original_request_id. DOKU never sends type REFUND
with status SUCCESS, so neither does this mock.

The kernel only sends signed requests over https to api-sandbox.doku.com or api.doku.com (rangka-os contract 0017
§5), so a local kernel never calls this mock: the mock is the payer's side. Its Checkout endpoint is what a test calls
with requests signed the same way, and sign_lines() below is the reference used to check the kernel's signatures.
"""
from __future__ import annotations

import argparse
import base64
import html
import os
import re
import hashlib
import hmac
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def digest(body: bytes) -> str:
    return base64.b64encode(hashlib.sha256(body).digest()).decode()


def sign_lines(secret: str, client_id: str, request_id: str, timestamp: str, target: str, body: bytes | None) -> str:
    """DOKU Non-SNAP signature: HMACSHA256= + base64(HMAC-SHA256(secret, lines)); no Digest line without a body."""
    lines = [f"Client-Id:{client_id}", f"Request-Id:{request_id}", f"Request-Timestamp:{timestamp}", f"Request-Target:{target}"]
    if body:
        lines.append(f"Digest:{digest(body)}")
    mac = hmac.new(secret.encode(), "\n".join(lines).encode(), hashlib.sha256).digest()
    return "HMACSHA256=" + base64.b64encode(mac).decode()


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class State:
    """The mock's memory. secret is a dummy key: whoever reaches the mock can have anything signed with it."""

    def __init__(self, client_id, secret, notify_url):
        self.client_id, self.secret, self.notify_url = client_id, secret, notify_url
        self.payments = {}   # token -> {invoice_number, amount, request_id, status, channel, refunded}
        self.bo = 34200      # the next Back Office refund id (BO-...)
        self.calls = []
        self.lock = threading.Lock()


def channel_parts(channel: str) -> tuple[str, str]:
    """(service.id, acquirer.id) DOKU sends with a channel.id."""
    if channel.startswith("QRIS"):
        return "QRIS", "DOKU"
    if channel.startswith("VIRTUAL_ACCOUNT"):
        return "VIRTUAL_ACCOUNT", channel.rsplit("_", 1)[-1]
    if channel == "CREDIT_CARD":
        return "CREDIT_CARD", "BANK_MANDIRI"
    return channel, channel


def notification(invoice: str, amount: int, status: str, channel: str = "QRIS_DOKU", original_request_id: str | None = None,
                 type_: str | None = None, extra_tx: dict | None = None, refund: dict | None = None) -> dict:
    """One notification body in the shape of DOKU's sample for the channel (module docstring)."""
    service, acquirer = channel_parts(channel)
    tx = {"status": status, "date": now_utc()}
    if type_:
        tx["type"] = type_
    if original_request_id:
        tx["original_request_id"] = original_request_id
    tx.update(extra_tx or {})
    body = {"service": {"id": service}, "acquirer": {"id": acquirer}, "channel": {"id": channel},
            # QRIS sends the amount as a decimal (20000.00); the other samples as a whole number
            "order": {"invoice_number": invoice, "amount": f"{amount}.00" if service == "QRIS" else amount},
            "transaction": tx,
            "additional_info": {"origin": {"product": "QRIS" if service == "QRIS" else "CHECKOUT", "source": "doku-mock"}}}
    if refund:
        body["refund"] = refund
    return body


def payment_notification(p: dict, status: str) -> dict:
    """The notification of a Checkout payment: QRIS without original_request_id, a card with type SALE."""
    ch = p["channel"]
    rid = None if ch.startswith("QRIS") else p["request_id"]
    return notification(p["invoice_number"], p["amount"], status, ch, rid, "SALE" if ch == "CREDIT_CARD" else None)


def notify(state: State, body: dict) -> int:
    """Send one signed notification to the notify URL, as DOKU does; returns the HTTP status (0 when unreachable)."""
    raw = json.dumps(body, separators=(",", ":")).encode()
    req_id, ts = str(uuid.uuid4()), now_utc()
    target = urllib.parse.urlparse(state.notify_url).path
    req = urllib.request.Request(state.notify_url, data=raw, method="POST", headers={
        "Content-Type": "application/json", "Client-Id": state.client_id, "Request-Id": req_id, "Request-Timestamp": ts,
        "Signature": sign_lines(state.secret, state.client_id, req_id, ts, target, raw)})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return 0


def handler(state: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, obj, ctype="application/json"):
            raw = obj.encode() if isinstance(obj, str) else json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path == "/calls":
                with state.lock:
                    return self.send(200, state.calls)
            if path.startswith("/checkout-link-v2/"):
                tok = path.rsplit("/", 1)[-1]
                p = state.payments.get(tok)
                if not p:
                    return self.send(404, {"error": {"code": "not_found"}})
                return self.send(200, f"<!doctype html><meta charset=utf-8><title>DOKU (mock)</title>"
                                      f"<h1>Bayar {html.escape(str(p['invoice_number']))}</h1><p>QRIS Rp {p['amount']:,}</p>"
                                      f"<form method=post action=/simulate/pay/{urllib.parse.quote(tok)}><button>Simulasi bayar</button></form>",
                                 "text/html; charset=utf-8")
            self.send(404, {"error": {"code": "not_found"}})

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            raw = self.body()
            with state.lock:
                state.calls.append({"method": "POST", "path": u.path, "headers": {k: v for k, v in self.headers.items()},
                                    "body": raw.decode(errors="replace")})
            if u.path == "/checkout/v1/payment":
                h = self.headers
                want = sign_lines(state.secret, state.client_id, h.get("Request-Id", ""), h.get("Request-Timestamp", ""), u.path, raw)
                if h.get("Client-Id") != state.client_id or not hmac.compare_digest(h.get("Signature", ""), want):
                    return self.send(401, {"error": {"code": "invalid_signature", "message": "Invalid Header Signature"}})
                try:
                    req = json.loads(raw)
                    order, pay = req["order"], req.get("payment", {})
                    amount = int(float(order["amount"]))
                    invoice = str(order["invoice_number"])
                except (ValueError, KeyError, TypeError):
                    return self.send(400, {"error": {"code": "invalid_request"}})
                tok = "tok-" + uuid.uuid4().hex[:12]
                due = int(pay.get("payment_due_date") or 60)
                with state.lock:
                    types = pay.get("payment_method_types") or ["QRIS"]
                    state.payments[tok] = {"invoice_number": invoice, "amount": amount, "request_id": h.get("Request-Id"),
                                           "status": "PENDING", "refunded": 0,
                                           "channel": "QRIS_DOKU" if types[0] == "QRIS" else types[0]}
                host = self.headers.get("Host", "127.0.0.1")
                expires = (datetime.now(timezone(timedelta(hours=7))) + timedelta(minutes=due)).strftime("%Y%m%d%H%M%S")
                return self.send(200, {"message": ["SUCCESS"], "response": {
                    "order": {"amount": str(amount), "invoice_number": invoice, "currency": "IDR", "session_id": "sess-" + tok},
                    "payment": {"payment_method_types": pay.get("payment_method_types") or ["QRIS"], "payment_due_date": due,
                                "token_id": tok, "url": f"http://{host}/checkout-link-v2/{tok}", "expired_date": expires},
                    "headers": {"request_id": h.get("Request-Id")}}})
            q = urllib.parse.parse_qs(u.query)
            if u.path.startswith("/simulate/pay/"):
                tok = u.path.rsplit("/", 1)[-1]
                p = state.payments.get(tok)
                if not p:
                    return self.send(404, {"error": {"code": "not_found"}})
                status = q.get("status", ["SUCCESS"])[0]
                p["status"], p["channel"] = status, q.get("channel", [p["channel"]])[0]
                code = notify(state, payment_notification(p, status))
                return self.send(200, {"notified": code, "status": status})
            if u.path.startswith("/simulate/refund/") or u.path.startswith("/simulate/void/"):
                tok = u.path.rsplit("/", 1)[-1]
                p = state.payments.get(tok)
                if not p or p["status"] != "SUCCESS":
                    return self.send(404, {"error": {"code": "not_paid"}})
                left = p["amount"] - p["refunded"]
                void = u.path.startswith("/simulate/void/")
                try:
                    amount = left if void else int(q.get("amount", [str(left)])[0])
                except ValueError:
                    return self.send(400, {"error": {"code": "invalid_amount"}})
                if amount <= 0 or amount > left or (void and p["refunded"]):
                    return self.send(400, {"error": {"code": "invalid_amount"}})
                with state.lock:
                    state.bo += 1
                    bo = f"BO-{state.bo}"
                    p["refunded"] += amount
                if void:
                    body = notification(p["invoice_number"], p["amount"], "VOIDED", p["channel"], bo)
                elif amount == p["amount"]:
                    body = notification(p["invoice_number"], p["amount"], "REFUNDED", p["channel"], bo)
                else:
                    body = notification(p["invoice_number"], p["amount"], "PARTIAL_REFUNDED", p["channel"], bo,
                                        extra_tx={"amount": str(amount)}, refund={"amount": str(amount)})
                code = notify(state, body)
                return self.send(200, {"notified": code, "status": body["transaction"]["status"], "amount": amount, "refund_id": bo})
            if u.path == "/simulate/notify":
                try:
                    req = json.loads(raw or b"{}")
                    body = notification(str(req["invoice_number"]), int(req["amount"]), req.get("status", "SUCCESS"),
                                        req.get("channel", "QRIS_DOKU"), req.get("original_request_id"), req.get("type"))
                except (ValueError, KeyError, TypeError):
                    return self.send(400, {"error": {"code": "invalid_request"}})
                return self.send(200, {"notified": notify(state, body)})
            self.send(404, {"error": {"code": "not_found"}})
    return H


def dummy_key(secret: str) -> bool:
    """True for a key that says it is a dummy: the mock signs whatever it is asked, so a real key must never reach it."""
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret, re.IGNORECASE))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8901)
    ap.add_argument("--client-id", required=True)
    ap.add_argument("--secret-key", help="deprecated (visible in ps): set DOKU_MOCK_SECRET_KEY instead")
    ap.add_argument("--notify-url", required=True, help="the kernel hook: http://<kernel>/hooks/<org>/doku/payment_notified")
    a = ap.parse_args(argv)
    secret = os.environ.get("DOKU_MOCK_SECRET_KEY") or a.secret_key or ""
    if not dummy_key(secret):
        ap.error("set DOKU_MOCK_SECRET_KEY to a dummy key (a part dummy or test, e.g. SK-test-dummy-demo); never a real DOKU key")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(State(a.client_id, secret, a.notify_url)))
    print(f"doku mock on http://127.0.0.1:{srv.server_address[1]} (notifications to {a.notify_url})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
