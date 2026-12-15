#!/usr/bin/env python3
"""A local stand-in for the Lazada Open Platform API (Indonesia), and a poll relay that does what the kernel's poll
triggers of connector `lazada` will do once the kernel signs query strings (marketplace/README.md, "Until the kernel
signs these requests"). For demos and tests without a Lazada developer account.

    LAZADA_MOCK_APP_SECRET=test-dummy-lazada-secret python3 lazada/mock/lazada_mock.py serve --port 8951 \
        [--app-key 100001] [--max-page-size 2]

    LAZADA_APP_KEY=100001 LAZADA_APP_SECRET=test-dummy-lazada-secret LAZADA_ACCESS_TOKEN=... LAZADA_REFRESH_TOKEN=... \
    RANGKA_TOKEN=... python3 lazada/mock/lazada_mock.py poll --api http://127.0.0.1:8951 --rangka http://127.0.0.1:8101 \
        --token-file ~/.lazada-tokens.json [--since-days 2] [--dry-run]

Dummy keys only. The mock listens on 127.0.0.1 only, reads its secret from LAZADA_MOCK_APP_SECRET (not argv, which `ps`
shows), refuses a secret that does not say it is a dummy (a part "dummy" or "test" between - _ or .), and never prints a
secret or a token. Its first token pair comes from LAZADA_MOCK_ACCESS_TOKEN and LAZADA_MOCK_REFRESH_TOKEN (dummy
defaults when unset).

serve answers in Lazada's formats (the reference read as JSON from
https://open.lazada.com/handler/share/apidoc/getApi.json?path=<path>, and the signing guide docId=108068). Every /rest
call is checked as Lazada documents it: app_key, timestamp in milliseconds (within 7200 seconds of the mock's clock: the
window is the mock's choice, Lazada does not publish one), sign_method sha256, sign = UPPER-CASE hex HMAC-SHA256(app
secret, api path + every parameter sorted by name as name+value, sign excluded), and for a shop call an access token
that is known and not expired. Answers use Lazada's envelope {"code": "0", "data", "request_id"}; errors
{"type", "code", "message", "request_id"} with IncompleteSignature, MissingParameter, InvalidParameter,
IllegalAccessToken and InvalidTimestamp (Lazada's common error codes).
- GET  /rest/orders/get                         update_after (ISO 8601) required, limit 1-100 (capped by
                                                 --max-page-size), offset; orders carry statuses[] (the unique item
                                                 statuses) and, as at Lazada, masked buyer fields the connector drops
- GET  /rest/order/items/get                    order_id: the order's items, one entry per unit
- GET  /rest/finance/transaction/details/get    start_time, end_time (YYYY-MM-DD) required, trade_order_id, limit
                                                 1-500, offset: one line per fee per order item
- POST /rest/product/price_quantity/update      form payload (XML <Request><Product><Skus><Sku>...): absolute quantity;
                                                 a quantity below what open orders hold is refused (E501)
- GET|POST /rest/auth/token/refresh             public call (no access_token in the sign): a new pair; the refresh token
                                                 rotates and the old one stops working
- GET  /calls                                    every request (tokens, secrets and sign masked), for tests
- POST /simulate/create [body {"skus": ["TH-ORI", ...], "cod": false}]   a new order, one item per unit, unpaid (pending
                                                 when cod: Lazada reads a COD order as pending, to confirm in the sandbox)
- POST /simulate/pay/<id>, pack/<id>, ship/<id>, deliver/<id> (fee lines appear, paid_status No), release/<id> (paid_status
  Yes: the payout), cancel/<id> (every item, before shipping), cancel_item/<id>/<order_item_id>, expire_token
The catalogue and its stock come from fixtures/get_order_detail.json (TH-ORI, TH-PDS; 50 units each): the mock starts
with no order of its own.

poll is the relay that stands in for the kernel: it signs every request, refreshes once on IllegalAccessToken and sends
the call again, lists the orders updated in the last --since-days (every page), reads each order's items, lists the fee
lines of the last month and reads each order's lines of the last three months, builds every event with exactly the emit
mapping of order_changed and order_settled in lazada/connector.rk, and posts it to the tenant's flow lazada_order_staged
or lazada_order_settled (POST /api/v1/flows/<name>/run, Bearer RANGKA_TOKEN). --dry-run prints the events as JSON lines.
--token-file (0600) keeps the rotated pair. The app secret and tokens go only over https to the hosts of connector.rk, or
plain http to 127.0.0.1 or localhost; RANGKA_TOKEN only over https, or plain http to 127.0.0.1 or localhost.

Synthetic data only. Stdlib only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIB = timezone(timedelta(hours=7))
HOSTS = ("api.lazada.co.id", "auth.lazada.com")
LOCAL = ("127.0.0.1", "localhost", "::1")
# the flag rule of marketplace/README.md, column lazada
LIVE = ("pending", "repacked", "packed", "ready_to_ship_pending", "ready_to_ship", "shipping", "delivered")
BEFORE_SHIPPING = ("pending", "repacked", "packed", "ready_to_ship_pending", "ready_to_ship")
ACCESS_TTL, REFRESH_TTL, TS_WINDOW = 7 * 86400, 30 * 86400, 7200
FLOW_STAGED, FLOW_SETTLED = "lazada_order_staged", "lazada_order_settled"
PUBLIC_PATHS = ("/auth/token/refresh",)
BUYER_FIELDS = ("customer_first_name", "customer_last_name", "address_shipping", "address_billing", "buyer_id")


# ---- signing (pure, used by the tests) ------------------------------------------------------------------------------

def base_string(api_path: str, params: dict) -> str:
    """Lazada's base string: the api path (without /rest) + every parameter sorted by name as name+value, sign excluded."""
    return api_path + "".join(f"{k}{params[k]}" for k in sorted(params) if k != "sign")


def sign(app_secret: str, api_path: str, params: dict) -> str:
    return hmac.new(app_secret.encode(), base_string(api_path, params).encode(), hashlib.sha256).hexdigest().upper()


def dummy_key(secret: str) -> bool:
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret or "", re.IGNORECASE))


def epoch_iso(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


# ---- the emit mappings of lazada/connector.rk -----------------------------------------------------------------------

def project_items(items: list) -> dict:
    """Action get_order_detail's output `detail`: the items projected to the fields a flow needs."""
    return {"lines": [{"order_item_id": i["order_item_id"], "sku": i["sku"], "name": i["name"], "item_price": i["item_price"],
                       "paid_price": i["paid_price"], "status": i["status"], "product_id": i.get("product_id"),
                       "sku_id": i.get("sku_id"), "tracking_code": i["tracking_code"], "shipment_provider": i["shipment_provider"],
                       "payment_time": i.get("payment_time")} for i in items]}


def order_event(order: dict, item: dict) -> dict:
    """Trigger order_changed: order = the /orders/get row, item = get_order_detail's detail."""
    s = order["statuses"]
    sold = "unpaid" not in s and any(x in s for x in LIVE)
    pt = item["lines"][0]["payment_time"] if item["lines"] else None
    return {
        "channel": "lazada", "storefront": "LAZADA", "order_id": order["order_id"], "status": s,
        "sold": sold,
        "shipped": "unpaid" not in s and not any(x in s for x in BEFORE_SHIPPING) and ("shipping" in s or "delivered" in s),
        "completed": "unpaid" not in s and not any(x in s for x in BEFORE_SHIPPING + ("shipping",)) and "delivered" in s,
        "cancelled": len(s) == 1 and s[0] == "canceled",
        "created_at": epoch_iso(order["created_at"]), "paid_at": pt // 1000 if pt is not None else None,
        "updated_at": epoch_iso(order["updated_at"]), "currency": "IDR", "buyer_total": None, "lines": item["lines"],
    }


def settled_event(line: dict, settlement: dict) -> dict:
    """Trigger order_settled: line = a list_settlements line, settlement = get_settlement's whole answer."""
    return {"channel": "lazada", "order_id": line["order_no"], "currency": "IDR", "settled_at": None, "net": None,
            "adjusted_net": None, "commission_fee": None, "service_fee": None, "transaction_fee": None, "withheld_tax": None,
            "income": settlement.get("data")}


# ---- the mock -------------------------------------------------------------------------------------------------------

class LazadaError(Exception):
    def __init__(self, status: int, code: str, message: str, typ: str = "ISV"):
        super().__init__(f"{code}: {message}")
        self.status, self.code, self.message, self.type = status, code, message, typ


def _rid() -> str:
    return uuid.uuid4().hex[:24]


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, WIB).isoformat(timespec="seconds")


class Mock:
    def __init__(self, fixtures: str, app_key: str, app_secret: str, access_token: str, refresh_token: str,
                 max_page_size: int = 100, clock=None):
        if not dummy_key(app_secret):
            raise ValueError("the mock takes dummy secrets only (a part dummy or test)")
        self.app_key, self.app_secret = str(app_key), app_secret
        self.max_page_size = max(1, int(max_page_size))
        self.clock = clock or time.time
        self.lock = threading.RLock()
        self.calls: list[dict] = []
        items = json.load(open(os.path.join(fixtures, "get_order_detail.json")))["data"]
        self.catalogue = {i["sku"]: {k: i[k] for k in ("sku", "shop_sku", "name", "item_price", "product_id", "sku_id")} for i in items}
        self.stock = {(c["product_id"], c["sku_id"]): 50 for c in self.catalogue.values()}
        now = self.now()
        self.access = {access_token: now + ACCESS_TTL}
        self.refresh = {refresh_token: now + REFRESH_TTL}
        self.orders: dict[str, dict] = {}
        self.items: dict[str, list] = {}
        self.fees: list[dict] = []
        self.seq = 0

    def now(self) -> int:
        return int(self.clock())

    # -- checks
    def check(self, api_path: str, q: dict):
        for k in ("app_key", "timestamp", "sign_method", "sign"):
            if not q.get(k):
                raise LazadaError(400, "MissingParameter", f"The input parameter '{k}' that is mandatory for processing this request is not supplied.", "ISV")
        if q["app_key"] != self.app_key:
            raise LazadaError(400, "InvalidParameter", "Invalid app_key", "ISV")
        if q["sign_method"] != "sha256":
            raise LazadaError(400, "InvalidParameter", "Invalid sign_method", "ISV")
        try:
            ts = int(q["timestamp"]) // 1000
        except ValueError:
            raise LazadaError(400, "InvalidTimestamp", "Invalid timestamp", "ISV")
        if abs(ts - self.now()) > TS_WINDOW:
            raise LazadaError(400, "InvalidTimestamp", "Timestamp is out of range", "ISV")
        if not hmac.compare_digest(q["sign"], sign(self.app_secret, api_path, q)):
            raise LazadaError(400, "IncompleteSignature", "The request signature does not conform to platform standards", "ISV")
        if api_path in PUBLIC_PATHS:
            return
        exp = self.access.get(q.get("access_token") or "")
        if exp is None or exp < self.now():
            raise LazadaError(400, "IllegalAccessToken", "The specified access token is invalid or expired", "ISV")

    # -- reads
    def list_orders(self, q: dict) -> dict:
        after = q.get("update_after") or q.get("created_after")
        if not after:
            raise LazadaError(400, "MissingParameter", "update_after or created_after is mandatory")
        try:
            t0 = epoch_iso(after)
            t1 = epoch_iso(q["update_before"]) if q.get("update_before") else None
            limit, offset = int(q.get("limit") or 100), int(q.get("offset") or 0)
        except ValueError:
            raise LazadaError(400, "InvalidParameter", "Invalid date or number")
        if not 1 <= limit <= 100:
            raise LazadaError(400, "InvalidParameter", "limit must be between 1 and 100")
        key = "created_at" if q.get("created_after") and not q.get("update_after") else "updated_at"
        rows = [o for o in self.orders.values() if epoch_iso(o[key]) >= t0 and (t1 is None or epoch_iso(o[key]) <= t1)]
        rows.sort(key=lambda o: (epoch_iso(o["updated_at"]), o["order_id"]), reverse=q.get("sort_direction") == "DESC")
        page = rows[offset:offset + min(limit, self.max_page_size)]
        return {"count": len(page), "countTotal": len(rows), "orders": copy.deepcopy(page)}

    def order_items(self, q: dict) -> list:
        oid = q.get("order_id")
        if not oid:
            raise LazadaError(400, "MissingParameter", "order_id is mandatory")
        if oid not in self.items:
            raise LazadaError(400, "InvalidParameter", "order not found")
        return copy.deepcopy(self.items[oid])

    def fee_lines(self, q: dict) -> list:
        try:
            d0 = datetime.strptime(q["start_time"], "%Y-%m-%d").date()
            d1 = datetime.strptime(q["end_time"], "%Y-%m-%d").date()
            limit, offset = int(q.get("limit") or 500), int(q.get("offset") or 0)
        except KeyError:
            raise LazadaError(400, "MissingParameter", "start_time and end_time are mandatory")
        except ValueError:
            raise LazadaError(400, "InvalidParameter", "start_time and end_time are YYYY-MM-DD")
        if not 1 <= limit <= 500:
            raise LazadaError(400, "InvalidParameter", "limit must be between 1 and 500")
        rows = [f for f in self.fees if d0 <= datetime.strptime(f["transaction_date"], "%d %b %Y").date() <= d1
                and (not q.get("trade_order_id") or f["order_no"] == q["trade_order_id"])]
        return copy.deepcopy(rows[offset:offset + limit])

    # -- writes
    def update_stock(self, form: dict):
        payload = form.get("payload") or ""
        skus = re.findall(r"<Sku>(.*?)</Sku>", payload, re.S)
        if not skus:
            raise LazadaError(400, "MissingParameter", "payload is mandatory")
        if len(skus) > 50:
            raise LazadaError(400, "E204", "Too many SKUs in one request")
        wanted = []
        for s in skus:
            def tag(t):
                mm = re.search(rf"<{t}>\s*(-?\d+)\s*</{t}>", s)
                return mm.group(1) if mm else None
            pid, sid, qty = tag("ItemId"), tag("SkuId"), tag("Quantity")
            if pid is None or sid is None or qty is None:
                raise LazadaError(400, "InvalidParameter", "ItemId, SkuId and Quantity are mandatory")
            wanted.append((pid, sid, int(qty)))
        detail = []
        for pid, sid, qty in wanted:
            if (pid, sid) not in self.stock:
                detail.append({"field": "SkuId", "message": "SKU not found", "seller_sku": sid})
            elif qty < 0 or qty < self.held(pid, sid):
                detail.append({"field": "Quantity", "message": "Quantity below the locked stock", "seller_sku": sid})
        if detail:
            err = LazadaError(400, "E501", "Update product failed", "ISP")
            err.detail = detail
            raise err
        for pid, sid, qty in wanted:
            self.stock[(pid, sid)] = qty   # absolute, never a delta

    def held(self, pid: str, sid: str) -> int:
        """Units of open orders (paid or COD, not yet shipped): Lazada's locked stock."""
        return sum(1 for its in self.items.values() for i in its
                   if i["product_id"] == pid and i["sku_id"] == sid and i["status"] in BEFORE_SHIPPING)

    def token_refresh(self, q: dict) -> dict:
        rt = q.get("refresh_token") or ""
        exp = self.refresh.get(rt)
        if exp is None or exp < self.now():
            raise LazadaError(400, "IllegalRefreshToken", "The specified refresh token is invalid or expired")
        del self.refresh[rt]
        at, nrt = uuid.uuid4().hex, uuid.uuid4().hex
        self.access[at] = self.now() + ACCESS_TTL
        self.refresh[nrt] = self.now() + REFRESH_TTL
        return {"access_token": at, "refresh_token": nrt, "expires_in": ACCESS_TTL, "refresh_expires_in": REFRESH_TTL,
                "account_platform": "seller_center", "country": "id", "code": "0", "request_id": _rid()}

    # -- simulate
    def touch(self, oid: str):
        o = self.orders[oid]
        o["statuses"] = sorted({i["status"] for i in self.items[oid]})
        o["updated_at"] = _iso(max(self.now(), epoch_iso(o["updated_at"]) + 1))
        for i in self.items[oid]:
            i["updated_at"] = o["updated_at"]

    def create(self, body: dict) -> dict:
        skus = body.get("skus") or ["TH-ORI"]
        if any(s not in self.catalogue for s in skus):
            raise LazadaError(400, "InvalidParameter", "unknown seller sku")
        self.seq += 1
        now = self.now()
        oid = f"49{now % 10**9:09d}{self.seq:02d}"
        cod = bool(body.get("cod"))
        items = []
        for n, s in enumerate(skus, 1):
            c = self.catalogue[s]
            items.append({"order_id": oid, "order_item_id": f"{oid}{n}", "name": c["name"], "sku": s, "shop_sku": c["shop_sku"],
                          "sku_id": c["sku_id"], "product_id": c["product_id"], "item_price": c["item_price"], "paid_price": c["item_price"],
                          "voucher_amount": "0.00", "voucher_seller": "0.00", "voucher_platform": "0.00", "shipping_amount": "6000.00",
                          "currency": "IDR", "status": "pending" if cod else "unpaid", "tracking_code": "", "shipment_provider": "LEX ID",
                          "shipping_type": "Dropshipping", "buyer_id": "1000001", "is_digital": 0, "created_at": _iso(now),
                          "updated_at": _iso(now), "reason": "", "reason_detail": "", "cancel_return_initiator": "", "return_status": "",
                          "package_id": "", "order_type": "Normal", "order_flag": "NORMAL", "warehouse_code": "dropshipping"})
        price = sum(float(i["item_price"]) for i in items)
        self.items[oid] = items
        self.orders[oid] = {"order_id": oid, "order_number": oid, "statuses": [], "created_at": _iso(now), "updated_at": _iso(now),
                            "price": f"{price:.2f}", "voucher": "0.00", "voucher_seller": "0.00", "voucher_platform": "0.00",
                            "shipping_fee": "12000.00", "payment_method": "COD" if cod else "", "items_count": len(items),
                            "warehouse_code": "dropshipping", "gift_option": "0", "customer_first_name": "contoh", "customer_last_name": "",
                            "address_shipping": {"first_name": "contoh", "last_name": "", "phone": "08****0000", "address1": "contoh",
                                                 "city": "contoh", "country": "Indonesia"},
                            "address_billing": {"first_name": "contoh", "last_name": "", "phone": "08****0000", "address1": "contoh",
                                                "city": "contoh", "country": "Indonesia"}}
        self.orders[oid]["statuses"] = sorted({i["status"] for i in items})
        return self.orders[oid]

    def move(self, oid: str, what: str, item_id: str | None = None):
        its = self.items.get(oid)
        if its is None:
            raise LazadaError(404, "InvalidParameter", "order not found")
        live = [i for i in its if i["status"] != "canceled"]
        now = self.now()
        if what == "pay":
            if not all(i["status"] == "unpaid" for i in live):
                raise LazadaError(409, "InvalidStatus", "only an unpaid order can be paid")
            for i in live:
                i["status"], i["payment_time"] = "pending", now * 1000
            self.orders[oid]["payment_method"] = "ShopeePay"
        elif what == "pack":
            self._step(live, ("pending", "repacked"), "packed")
        elif what == "ship":
            self._step(live, BEFORE_SHIPPING, "shipping")
            for i in live:
                i["tracking_code"] = f"LXID{oid[-8:]}"
        elif what == "deliver":
            self._step(live, ("shipping",), "delivered")
            day = datetime.fromtimestamp(now, WIB).strftime("%d %b %Y")
            for i in live:
                price = float(i["paid_price"])
                for ft, name, ttype, amt, wht in (("13", "Item Price Credit", "Item Price Credit", price, 0),
                                                   ("16", "Commission", "Commissions", -round(price * 0.08), round(price * 0.08 * 0.02)),
                                                   ("3", "Payment Fee", "Payment Fee", -round(price * 0.02), 0)):
                    self.fees.append({"fee_type": ft, "fee_name": name, "transaction_type": ttype, "transaction_date": day,
                                      "transaction_number": f"ID10CT-{uuid.uuid4().hex[:8].upper()}", "amount": f"{amt:.2f}",
                                      "VAT_in_amount": "0.00", "WHT_amount": f"{wht:.2f}", "WHT_included_in_amount": "No",
                                      "statement": day, "paid_status": "No", "order_no": oid, "orderItem_no": i["order_item_id"],
                                      "orderItem_status": "delivered", "seller_sku": i["sku"], "lazada_sku": i["shop_sku"],
                                      "shipping_provider": "LEX ID", "shipping_speed": "standard", "shipment_type": "Dropshipping",
                                      "reference": i["order_item_id"], "comment": "", "payment_ref_id": "", "details": ""})
        elif what == "release":
            lines = [f for f in self.fees if f["order_no"] == oid]
            if not lines:
                raise LazadaError(409, "InvalidStatus", "no fee lines: deliver the order first")
            for f in lines:
                f["paid_status"] = "Yes"
            return
        elif what == "cancel":
            if any(i["status"] not in ("unpaid",) + BEFORE_SHIPPING for i in live):
                raise LazadaError(409, "InvalidStatus", "an order that left the seller cannot be cancelled")
            for i in live:
                i["status"], i["reason"], i["cancel_return_initiator"] = "canceled", "Customer request", "buyer-cancel"
        elif what == "cancel_item":
            i = next((x for x in live if x["order_item_id"] == item_id), None)
            if i is None or i["status"] not in ("unpaid",) + BEFORE_SHIPPING:
                raise LazadaError(409, "InvalidStatus", "no such item, or it left the seller")
            i["status"], i["reason"], i["cancel_return_initiator"] = "canceled", "Out of stock", "seller-cancel"
        else:
            raise LazadaError(404, "InvalidParameter", "no such simulation")
        self.touch(oid)

    @staticmethod
    def _step(items, frm, to):
        if not items or any(i["status"] not in frm for i in items):
            raise LazadaError(409, "InvalidStatus", f"items must be in {', '.join(frm)}")
        for i in items:
            i["status"] = to


def _mask(q: dict) -> dict:
    return {k: ("***" if k in ("access_token", "refresh_token", "sign", "app_secret") and v else v) for k, v in q.items()}


def handler(m: Mock):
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

        def handle_any(self, method):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if method == "POST" else b""
            form = {}
            if raw and "application/x-www-form-urlencoded" in (self.headers.get("Content-Type") or ""):
                form = dict(urllib.parse.parse_qsl(raw.decode(), keep_blank_values=True))
            if u.path == "/calls" and method == "GET":
                with m.lock:
                    return self.send(200, {"calls": list(m.calls)})
            if u.path.startswith("/simulate/") and method == "POST":
                return self.simulate(u.path, raw)
            if not u.path.startswith("/rest/"):
                return self.send(404, {"code": "InvalidApiPath", "message": "not found", "request_id": _rid()})
            api_path = u.path[len("/rest"):]
            with m.lock:
                m.calls.append({"method": method, "path": u.path, "query": _mask(q), "form": {k: v for k, v in form.items()}})
                try:
                    # a POST's form fields are application parameters and are signed with the query
                    m.check(api_path, {**q, **form})
                    if api_path == "/orders/get" and method == "GET":
                        out = m.list_orders(q)
                    elif api_path == "/order/items/get" and method == "GET":
                        out = m.order_items(q)
                    elif api_path == "/finance/transaction/details/get" and method == "GET":
                        out = m.fee_lines(q)
                    elif api_path == "/product/price_quantity/update" and method == "POST":
                        m.update_stock(form)
                        out = {}
                    elif api_path == "/auth/token/refresh":
                        return self.send(200, m.token_refresh({**q, **form}))
                    else:
                        raise LazadaError(404, "InvalidApiPath", "The specified API path is invalid")
                except LazadaError as e:
                    err = {"type": e.type, "code": e.code, "message": e.message, "request_id": _rid()}
                    if getattr(e, "detail", None):
                        err["detail"] = e.detail
                    return self.send(e.status, err)
            self.send(200, {"code": "0", "data": out, "request_id": _rid()})

        def simulate(self, path, raw):
            parts = path.strip("/").split("/")
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = {}
            with m.lock:
                try:
                    if parts[1] == "expire_token":
                        for k in m.access:
                            m.access[k] = m.now() - 1
                        return self.send(200, {"expired": len(m.access)})
                    if parts[1] == "create":
                        o = m.create(body)
                    else:
                        oid = parts[2] if len(parts) > 2 else ""
                        m.move(oid, parts[1], parts[3] if len(parts) > 3 else None)
                        o = m.orders[oid]
                except LazadaError as e:
                    return self.send(e.status, {"error": e.message})
                except (IndexError, KeyError):
                    return self.send(404, {"error": "no such order or simulation"})
                return self.send(200, {"order": copy.deepcopy(o), "items": copy.deepcopy(m.items[o["order_id"]])})

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

    return H


# ---- the relay ------------------------------------------------------------------------------------------------------

def check_api(api: str) -> str:
    u = urllib.parse.urlsplit(api)
    if (u.scheme == "https" and u.hostname in HOSTS) or (u.scheme == "http" and u.hostname in LOCAL):
        return api.rstrip("/")
    raise SystemExit(f"--api must be https://{HOSTS[0]} or http://127.0.0.1:<port> (the mock)")


def check_rangka(rangka: str) -> str:
    u = urllib.parse.urlsplit(rangka or "")
    if (u.scheme == "https" and u.hostname) or (u.scheme == "http" and u.hostname in LOCAL):
        return rangka.rstrip("/")
    raise SystemExit("--rangka must be https://<kernel> or http://127.0.0.1:<port>: RANGKA_TOKEN never goes over plain http to another machine")


class Client:
    """Signs Lazada calls and refreshes the token pair once per run when Lazada says the token is invalid."""

    def __init__(self, api: str, app_key, app_secret: str, access_token: str, refresh_token: str, auth_api: str | None = None,
                 token_file: str | None = None, now=None):
        self.api = check_api(api)
        self.auth_api = check_api(auth_api or api)
        self.app_key, self.app_secret = str(app_key), app_secret
        self.access_token, self.refresh_token = access_token, refresh_token
        self.token_file, self.now = token_file, now or time.time
        self.refreshed, self.calls = False, 0

    def call(self, method: str, api_path: str, query: dict | None = None, form: dict | None = None) -> dict:
        try:
            return self._send(method, api_path, query, form)
        except LazadaError as e:
            if self.refreshed or e.code != "IllegalAccessToken" or not self.refresh_token:
                raise
            self.do_refresh()
            return self._send(method, api_path, query, form)

    def _send(self, method, api_path, query, form, public=False, base=None) -> dict:
        q = {k: str(v) for k, v in (query or {}).items() if v is not None and v != ""}
        q.update(app_key=self.app_key, timestamp=str(int(self.now() * 1000)), sign_method="sha256")
        if not public:
            q["access_token"] = self.access_token
        f = {k: str(v) for k, v in (form or {}).items()}
        q["sign"] = sign(self.app_secret, api_path, {**q, **f})
        data = urllib.parse.urlencode(f).encode() if form is not None else None
        req = urllib.request.Request(f"{base or self.api}/rest{api_path}?{urllib.parse.urlencode(q)}", data=data, method=method,
                                     headers={"Content-Type": "application/x-www-form-urlencoded"} if data else {})
        self.calls += 1
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                doc = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                doc = json.loads(e.read() or b"{}")
            except ValueError:
                doc = {"code": f"http_{e.code}", "message": ""}
        if str(doc.get("code")) != "0":
            err = LazadaError(400, str(doc.get("code")), doc.get("message") or "")
            err.detail = doc.get("detail")
            raise err
        return doc

    def do_refresh(self):
        if not self.token_file:
            raise SystemExit("the access token expired: rerun with --token-file so the refreshed token pair is kept")
        doc = self._send("POST", "/auth/token/refresh", {"refresh_token": self.refresh_token}, None, public=True, base=self.auth_api)
        self.access_token, self.refresh_token = doc["access_token"], doc["refresh_token"]
        self.refreshed = True
        write_tokens(self.token_file, {"access_token": self.access_token, "refresh_token": self.refresh_token,
                                       "expires_at": int(self.now()) + int(doc.get("expires_in") or 0)})


def write_tokens(path: str, doc: dict):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".lazada-tokens-")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(doc, f)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def update_stock(c: Client, item_id, sku_id, quantity: int) -> list:
    """Action update_stock (experimental.actions in connector.rk): the per-SKU failures, [] when Lazada took it."""
    payload = (f"<Request><Product><Skus><Sku><ItemId>{item_id}</ItemId><SkuId>{sku_id}</SkuId>"
               f"<Quantity>{int(quantity)}</Quantity></Sku></Skus></Product></Request>")
    try:
        c.call("POST", "/product/price_quantity/update", None, {"payload": payload})
        return []
    except LazadaError as e:
        return getattr(e, "detail", None) or [{"code": e.code, "message": e.message}]


def collect(c: Client, since_days: float = 2, max_pages: int = 50) -> list[tuple[str, dict]]:
    now = int(c.now())
    after = datetime.fromtimestamp(now - int(since_days * 86400), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    orders, offset = [], 0
    for _ in range(max_pages):
        d = c.call("GET", "/orders/get", {"update_after": after, "sort_by": "updated_at", "sort_direction": "ASC",
                                          "limit": 100, "offset": offset})["data"]
        orders += [o for o in d.get("orders") or [] if o["order_id"] not in {x["order_id"] for x in orders}]
        offset += len(d.get("orders") or [])
        if not d.get("orders") or offset >= int(d.get("countTotal") or 0):
            break
    events = []
    for o in orders:
        items = c.call("GET", "/order/items/get", {"order_id": o["order_id"]})["data"]
        events.append((FLOW_STAGED, order_event(o, project_items(items))))
    today = datetime.fromtimestamp(now, WIB).date()

    def months_back(n):
        y, mth = today.year, today.month - n
        while mth < 1:
            mth, y = mth + 12, y - 1
        day = min(today.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mth - 1])
        return today.replace(year=y, month=mth, day=day).isoformat()
    lines, offset = [], 0
    for _ in range(max_pages):
        d = c.call("GET", "/finance/transaction/details/get", {"start_time": months_back(1), "end_time": today.isoformat(),
                                                                "limit": 500, "offset": offset})["data"]
        lines += d
        offset += len(d)
        if len(d) < 500:
            break
    seen = []
    for ln in lines:
        if ln["order_no"] in seen:
            continue   # the kernel drops the repeats (same emitted values); the relay reads each order once
        seen.append(ln["order_no"])
        s = c.call("GET", "/finance/transaction/details/get", {"trade_order_id": ln["order_no"], "start_time": months_back(3),
                                                                "end_time": today.isoformat(), "limit": 500})
        events.append((FLOW_SETTLED, settled_event(ln, s)))
    return events


def deliver(events, rangka: str, rangka_token: str) -> dict:
    out = {"events": len(events), "delivered": 0, "refused": []}
    for flow, ev in events:
        req = urllib.request.Request(f"{rangka.rstrip('/')}/api/v1/flows/{flow}/run", data=json.dumps({"event": ev}).encode(),
                                     method="POST", headers={"Content-Type": "application/json", "Authorization": f"Bearer {rangka_token}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                out["delivered"] += r.status == 200
        except urllib.error.HTTPError as e:
            out["refused"].append({"flow": flow, "order_id": ev.get("order_id"), "status": e.code, "body": e.read()[:300].decode(errors="replace")})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8951)
    s.add_argument("--fixtures", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures"))
    s.add_argument("--app-key", default="100001")
    s.add_argument("--max-page-size", type=int, default=100)
    p = sub.add_parser("poll")
    p.add_argument("--api", required=True, help="the mock (http://127.0.0.1:<port>) or https://api.lazada.co.id")
    p.add_argument("--auth-api", default=None, help="token host (default: --api for the mock, https://auth.lazada.com live)")
    p.add_argument("--rangka")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--since-days", type=float, default=2)
    p.add_argument("--token-file", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        secret = os.environ.get("LAZADA_MOCK_APP_SECRET", "")
        if not dummy_key(secret):
            ap.error("set LAZADA_MOCK_APP_SECRET to a dummy secret (a part dummy or test, e.g. test-dummy-lazada-secret)")
        mock = Mock(a.fixtures, a.app_key, secret, os.environ.get("LAZADA_MOCK_ACCESS_TOKEN", "dummy-lazada-access"),
                    os.environ.get("LAZADA_MOCK_REFRESH_TOKEN", "dummy-lazada-refresh"), a.max_page_size)
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(mock))
        print(f"lazada mock: http://127.0.0.1:{srv.server_address[1]} (app {a.app_key})", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    api = check_api(a.api)
    auth_api = check_api(a.auth_api) if a.auth_api else (api if urllib.parse.urlsplit(api).hostname in LOCAL else "https://auth.lazada.com")
    if not a.dry_run:
        if not a.rangka:
            ap.error("--rangka is needed unless --dry-run")
        check_rangka(a.rangka)
        if not a.token_file:
            ap.error("--token-file is needed unless --dry-run: Lazada rotates the refresh token")
    env = {k: os.environ.get(k, "") for k in ("LAZADA_APP_KEY", "LAZADA_APP_SECRET", "LAZADA_ACCESS_TOKEN", "LAZADA_REFRESH_TOKEN", "RANGKA_TOKEN")}
    saved = json.load(open(a.token_file)) if a.token_file and os.path.exists(a.token_file) else {}
    access = saved.get("access_token") or env["LAZADA_ACCESS_TOKEN"]
    refresh = saved.get("refresh_token") or env["LAZADA_REFRESH_TOKEN"]
    missing = [k for k in ("LAZADA_APP_KEY", "LAZADA_APP_SECRET") if not env[k]] + ([] if access else ["LAZADA_ACCESS_TOKEN"])
    if not a.dry_run and not env["RANGKA_TOKEN"]:
        missing.append("RANGKA_TOKEN")
    if missing:
        sys.exit("set " + ", ".join(missing))
    c = Client(api, env["LAZADA_APP_KEY"], env["LAZADA_APP_SECRET"], access, refresh, auth_api, a.token_file)
    try:
        events = collect(c, a.since_days)
    except LazadaError as e:
        sys.exit(f"lazada poll: {e.code}: {e.message}")
    if a.dry_run:
        for flow, ev in events:
            print(json.dumps({"flow": flow, "event": ev}, ensure_ascii=False))
        print(json.dumps({"events": len(events), "calls": c.calls, "refreshed": c.refreshed}), file=sys.stderr)
        return 0
    out = deliver(events, a.rangka, env["RANGKA_TOKEN"])
    out.update(calls=c.calls, refreshed=c.refreshed)
    print(json.dumps(out))
    return 0 if not out["refused"] else 1


if __name__ == "__main__":
    sys.exit(main())
