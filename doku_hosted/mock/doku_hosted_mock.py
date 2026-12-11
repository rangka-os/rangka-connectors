#!/usr/bin/env python3
"""A local stand-in for both sides of connector `doku_hosted`, for demos and tests without DOKU and without Rangka
Cloud: DOKU's Checkout and order status for one or more brands (what the kernel's actions call), and the host that
posts signed `entry_posted` ledger entries to the kernel (what Rangka Cloud does after DOKU notifies it).

    DOKU_HOSTED_MOCK_SHARED_KEY=SK-test-dummy-brand DOKU_HOSTED_MOCK_WEBHOOK_KEY=dummy-hook-demo \
        python3 doku_hosted/mock/doku_hosted_mock.py --port 8905 --brand-id BRN-0001-CONTOH \
        --hook-url http://127.0.0.1:8080/hooks/<org>/doku_hosted/entry_posted

Dummy keys only: the mock signs whatever it is asked (/simulate/*), so the brand key and the webhook key must say they
are a dummy (a part "dummy" or "test" between - _ or .). Keys come from the environment, never argv (`ps` shows argv).
It listens on 127.0.0.1 only. Never give it a key from DOKU or from Rangka Cloud.

Stdlib only. What it does:

- POST /checkout/v1/payment  DOKU Checkout: Client-Id must be a known brand and Signature (HMACSHA256= + base64
  HMAC-SHA256 with that brand's key over Client-Id, Request-Id, Request-Timestamp, Request-Target and Digest lines)
  must match, else 401 invalid_signature. Answers response.payment.url, token_id, expired_date and
  response.order.invoice_number. A page for any method but QRIS keeps the Request-Id as its original_request_id.
- GET  /orders/v1/status/<invoice>  DOKU's order status for that brand's latest payment of the invoice: the same
  signature without the Digest line, over the path as sent (an invoice with / arrives as %2F). As DOKU answers for
  accounts from December 2024: a fresh page is order.status ORDER_GENERATED with transaction.status PENDING and an empty
  channel (not 404); then SUCCESS, PARTIAL_REFUNDED or REFUNDED. QRIS carries no original_request_id and the amount as
  a decimal ("150000.00"). A payment of another brand is 404, as is an unknown invoice.
- POST /simulate/pay/<token>[?channel=VIRTUAL_ACCOUNT_BCA]  the payment succeeds and the host posts a `capture`
  entry (amount +), signed with X-Rangka-Signature: sha256=<hex HMAC-SHA256 with the webhook key>.
- POST /simulate/refund/<token>[?amount=N]  a refund of what is left of a paid payment (all, or N): a `refund` entry,
  amount negative, keyed on a new Back Office refund id (BO-...) as DOKU's refund notification carries it.
- POST /simulate/entry {kind, amount, gateway_ref, external_id, method, payout_ref, note, entry_key}  any entry of the contract's
  kinds. Phase 1's real host also sends a `fee` entry per capture (estimated from Zafdoz's rates); /simulate/pay does
  not emit one, so this is how a flow is tried with a fee, a payout or the rest.
- POST /simulate/redeliver[?key=<other>]  the last entry again, the same bytes (the host retries an entry that got no
  2xx), optionally signed with another key to test the receiver's check.
- GET  /calls  every request it received (Signature headers redacted), for tests. GET /entries. GET /healthz.

entry_key is what Rangka Cloud makes, never from DOKU's notification Request-Id: doku:<invoice_number>:capture and
doku:<invoice_number>:refund:<BO id>; the real host's fee is doku:<invoice_number>:fee (the mock's pay never makes it). gateway_ref is the payment's original_request_id, else the invoice number (QRIS
sends none); a refund's gateway_ref is always the invoice number.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIB = timezone(timedelta(hours=7))
KINDS = {"capture": 1, "refund": -1, "fee": -1, "chargeback": -1, "payout": -1, "payout_returned": 1, "adjustment": 0}


def is_dummy(value: str) -> bool:
    """True for a key that says it is a dummy: the mock signs whatever it is asked, so a real key must never reach it."""
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", value or "", re.IGNORECASE))


def digest(body: bytes) -> str:
    return base64.b64encode(hashlib.sha256(body).digest()).decode()


def sign_lines(secret: str, client_id: str, request_id: str, timestamp: str, target: str, body: bytes | None) -> str:
    """DOKU Non-SNAP signature: HMACSHA256= + base64(HMAC-SHA256(secret, lines)); no Digest line without a body."""
    lines = [f"Client-Id:{client_id}", f"Request-Id:{request_id}", f"Request-Timestamp:{timestamp}", f"Request-Target:{target}"]
    if body:
        lines.append(f"Digest:{digest(body)}")
    mac = hmac.new(secret.encode(), "\n".join(lines).encode(), hashlib.sha256).digest()
    return "HMACSHA256=" + base64.b64encode(mac).decode()


def sign_event(key: str, body: bytes) -> str:
    return "sha256=" + hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def method_of(channel: str) -> str:
    """The entry's method from DOKU's channel: qris for QRIS_DOKU (any channel starting QRIS), va for VIRTUAL_ACCOUNT_*."""
    if channel.startswith("QRIS"):
        return "qris"
    if channel.startswith("VIRTUAL_ACCOUNT"):
        return "va"
    return "other"


def service_of(channel: str) -> str:
    if channel.startswith("QRIS"):
        return "QRIS"
    if channel.startswith("VIRTUAL_ACCOUNT"):
        return "VIRTUAL_ACCOUNT"
    return channel


class State:
    def __init__(self, brands: dict, webhook_key: str, hook_url: str | None):
        for k in list(brands.values()) + [webhook_key]:
            if not is_dummy(k):
                raise ValueError("dummy keys only (a part dummy or test, e.g. SK-test-dummy-brand)")
        self.brands, self.webhook_key, self.hook_url = dict(brands), webhook_key, hook_url
        self.payments = {}   # token -> {brand, invoice_number, amount, request_id, status, channel, paid_at, refunded}
        self.bo = 34200      # the next Back Office refund id (BO-...)
        self.entries = []    # every entry posted, with the hook's answer
        self.last = None     # (body bytes) of the last entry, for redelivery
        self.calls = []
        self.lock = threading.Lock()


def post_entry(state: State, entry: dict | None = None, body: bytes | None = None, key: str | None = None) -> int:
    """Post one entry to the hook, signed with the webhook key (or `key`); returns the HTTP status (0 if unreachable)."""
    if body is None:
        body = json.dumps(entry, separators=(",", ":")).encode()
    state.last = body
    if not state.hook_url:
        code = 0
    else:
        req = urllib.request.Request(state.hook_url, data=body, method="POST", headers={
            "Content-Type": "application/json", "X-Rangka-Signature": sign_event(key or state.webhook_key, body)})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except OSError:
            code = 0
    with state.lock:
        state.entries.append({"entry": json.loads(body), "hook_status": code})
    return code


def gateway_ref(p: dict) -> str:
    """The payment's identity: original_request_id when DOKU sends one (not for QRIS), else the invoice number."""
    return p.get("request_id") or p.get("invoice_number", "")


def entry(kind: str, amount: int, p: dict | None = None, refund_id: str | None = None, **extra) -> dict:
    p = p or {}
    inv = p.get("invoice_number", "")
    key = f"doku:{inv}:capture" if kind == "capture" else (f"doku:{inv}:refund:{refund_id}" if kind == "refund" and refund_id
                                                           else f"doku:{inv or uuid.uuid4()}:{kind}:{uuid.uuid4()}")
    out = {
        "entry_key": key,
        "kind": kind,
        "amount": int(amount),
        "gateway_ref": inv if kind == "refund" else gateway_ref(p),
        "external_id": p.get("invoice_number", ""),
        "method": method_of(p.get("channel", "QRIS")),
        "occurred_at": datetime.now(WIB).isoformat(timespec="seconds"),
        "payout_ref": "",
        "note": "",
    }
    out.update({k: v for k, v in extra.items() if v is not None})
    return out


def handler(state: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, obj):
            raw = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def record(self, method, path, raw=b""):
            hdr = {k: ("REDACTED" if k.lower() == "signature" else v) for k, v in self.headers.items()}
            with state.lock:
                state.calls.append({"method": method, "path": path, "headers": hdr, "body": raw.decode(errors="replace")})

        def signed(self, target: str, raw: bytes | None):
            """The brand of a rightly signed DOKU request, else None (the brand's own key, never another's)."""
            h = self.headers
            brand = h.get("Client-Id", "")
            key = state.brands.get(brand)
            if key is None:
                return None
            want = sign_lines(key, brand, h.get("Request-Id", ""), h.get("Request-Timestamp", ""), target, raw)
            return brand if hmac.compare_digest(h.get("Signature", ""), want) else None

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            self.record("GET", u.path)
            if u.path == "/healthz":
                return self.send(200, {"ok": True})
            if u.path == "/calls":
                with state.lock:
                    return self.send(200, state.calls)
            if u.path == "/entries":
                with state.lock:
                    return self.send(200, state.entries)
            if u.path.startswith("/orders/v1/status/"):
                brand = self.signed(u.path, None)
                if brand is None:
                    return self.send(401, {"error": {"code": "invalid_signature", "message": "Invalid Header Signature"}})
                invoice = urllib.parse.unquote(u.path[len("/orders/v1/status/"):])
                with state.lock:
                    mine = [p for p in state.payments.values() if p["brand"] == brand and p["invoice_number"] == invoice]
                if not mine:
                    return self.send(404, {"error": {"code": "not_found", "message": "Order not found"}})
                p = mine[-1]
                ch = p["channel"] if p["status"] != "PENDING" else ""
                qris = ch.startswith("QRIS") or (not ch and p["types"][0] == "QRIS")
                tx = {"status": p["status"], "date": p.get("paid_at") or p["created_at"]}
                if p["request_id"]:
                    tx["original_request_id"] = p["request_id"]
                return self.send(200, {
                    "order": {"invoice_number": p["invoice_number"], "amount": f"{p['amount']}.00" if qris else p["amount"],
                              "status": "ORDER_GENERATED"},
                    "transaction": tx,
                    "service": {"id": service_of(ch)},
                    "acquirer": {"id": ("DOKU" if ch.startswith("QRIS") else ch.rsplit("_", 1)[-1]) if ch else ""},
                    "channel": {"id": ch}})
            self.send(404, {"error": {"code": "not_found"}})

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            raw = self.body()
            self.record("POST", u.path, raw)
            q = urllib.parse.parse_qs(u.query)
            if u.path == "/checkout/v1/payment":
                brand = self.signed(u.path, raw)
                if brand is None:
                    return self.send(401, {"error": {"code": "invalid_signature", "message": "Invalid Header Signature"}})
                try:
                    req = json.loads(raw)
                    order, pay = req["order"], req.get("payment", {})
                    amount = int(float(order["amount"]))
                    invoice = str(order["invoice_number"])
                except (ValueError, KeyError, TypeError):
                    return self.send(400, {"error": {"code": "invalid_request"}})
                types = pay.get("payment_method_types") or ["QRIS"]
                due = int(pay.get("payment_due_date") or 60)
                tok = "tok-" + uuid.uuid4().hex[:12]
                with state.lock:
                    # QRIS notifications carry no original_request_id: only other methods keep the Request-Id
                    state.payments[tok] = {"brand": brand, "invoice_number": invoice, "amount": amount, "types": types,
                                           "request_id": None if types[0] == "QRIS" else self.headers.get("Request-Id"),
                                           "status": "PENDING", "refunded": 0,
                                           "channel": "QRIS_DOKU" if types[0] == "QRIS" else types[0],
                                           "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
                expires = (datetime.now(WIB) + timedelta(minutes=due)).strftime("%Y%m%d%H%M%S")
                host = self.headers.get("Host", "127.0.0.1")
                return self.send(200, {"message": ["SUCCESS"], "response": {
                    "order": {"amount": str(amount), "invoice_number": invoice, "currency": "IDR", "session_id": "sess-" + tok},
                    "payment": {"payment_method_types": types, "payment_due_date": due, "token_id": tok,
                                "url": f"http://{host}/checkout-link-v2/{tok}", "expired_date": expires},
                    "headers": {"request_id": self.headers.get("Request-Id")}}})
            if u.path.startswith("/simulate/pay/"):
                p = state.payments.get(u.path.rsplit("/", 1)[-1])
                if not p:
                    return self.send(404, {"error": {"code": "not_found"}})
                if p["status"] != "PENDING":
                    return self.send(409, {"error": {"code": "already_paid"}})
                p["channel"] = q.get("channel", [p["channel"]])[0]
                if p["channel"].startswith("QRIS"):
                    p["request_id"] = None
                p["status"], p["paid_at"] = "SUCCESS", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                code = post_entry(state, entry("capture", p["amount"], p))
                return self.send(200, {"hook_status": code})
            if u.path.startswith("/simulate/refund/"):
                p = state.payments.get(u.path.rsplit("/", 1)[-1])
                if not p or p["status"] not in ("SUCCESS", "PARTIAL_REFUNDED"):
                    return self.send(404, {"error": {"code": "not_paid"}})
                left = p["amount"] - p["refunded"]
                try:
                    amount = int(q.get("amount", [str(left)])[0])
                except ValueError:
                    return self.send(400, {"error": {"code": "invalid_amount"}})
                if amount <= 0 or amount > left:
                    return self.send(400, {"error": {"code": "invalid_amount"}})
                with state.lock:
                    state.bo += 1
                    bo = f"BO-{state.bo}"
                    p["refunded"] += amount
                    p["status"] = "REFUNDED" if p["refunded"] == p["amount"] else "PARTIAL_REFUNDED"
                code = post_entry(state, entry("refund", -amount, p, refund_id=bo))
                return self.send(200, {"hook_status": code, "amount": -amount, "refund_id": bo})
            if u.path == "/simulate/entry":
                try:
                    b = json.loads(raw or b"{}")
                    kind, amount = b["kind"], int(b["amount"])
                except (ValueError, KeyError, TypeError):
                    return self.send(400, {"error": {"code": "invalid_request"}})
                if kind not in KINDS or (KINDS[kind] and amount * KINDS[kind] <= 0):
                    return self.send(400, {"error": {"code": "invalid_kind_or_sign"}})
                p = {"request_id": b.get("gateway_ref", ""), "invoice_number": b.get("external_id", ""), "channel": "OTHER"}
                e = entry(kind, amount, p, payout_ref=b.get("payout_ref"), note=b.get("note"), entry_key=b.get("entry_key"))
                if "method" in b:
                    e["method"] = b["method"]
                return self.send(200, {"hook_status": post_entry(state, e)})
            if u.path == "/simulate/redeliver":
                if state.last is None:
                    return self.send(404, {"error": {"code": "nothing_sent"}})
                key = q.get("key", [None])[0]
                return self.send(200, {"hook_status": post_entry(state, body=state.last, key=key)})
            self.send(404, {"error": {"code": "not_found"}})
    return H


def make_server(port: int, brands: dict, webhook_key: str, hook_url: str | None):
    state = State(brands, webhook_key, hook_url)
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler(state))
    return srv, state


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8905)
    ap.add_argument("--brand-id", required=True, help="the brand's DOKU Brand ID (Client-Id), e.g. BRN-0001-CONTOH")
    ap.add_argument("--hook-url", required=True, help="http://<kernel>/hooks/<org>/doku_hosted/entry_posted")
    a = ap.parse_args(argv)
    try:
        srv, _ = make_server(a.port, {a.brand_id: os.environ.get("DOKU_HOSTED_MOCK_SHARED_KEY", "")},
                             os.environ.get("DOKU_HOSTED_MOCK_WEBHOOK_KEY", ""), a.hook_url)
    except ValueError as e:
        ap.error(f"set DOKU_HOSTED_MOCK_SHARED_KEY and DOKU_HOSTED_MOCK_WEBHOOK_KEY: {e}")
    print(f"doku_hosted mock on http://127.0.0.1:{srv.server_address[1]} (entries to {a.hook_url})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
