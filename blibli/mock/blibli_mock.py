#!/usr/bin/env python3
"""A local stand-in for the Blibli Seller API as blibli/connector.rk reads it, and a poll relay that does what the
kernel's poll triggers of connector `blibli` do, for demos and tests without a Blibli store.

    BLIBLI_MOCK_CLIENT_KEY=test-dummy-blibli-key BLIBLI_MOCK_SELLER_KEY=test-dummy-blibli-seller \
        python3 blibli/mock/blibli_mock.py serve --port 8961 [--client-id mta-api-contoh] [--merchant TOC-60001] \
        [--channel-id contoh-app] [--username toko@contoh.test] [--max-page-size 2]

    BLIBLI_CLIENT_ID=mta-api-contoh BLIBLI_CLIENT_KEY=test-dummy-blibli-key BLIBLI_SELLER_KEY=test-dummy-blibli-seller \
    BLIBLI_MERCHANT=TOC-60001 BLIBLI_CHANNEL_ID=contoh-app BLIBLI_USERNAME=toko@contoh.test RANGKA_TOKEN=... \
        python3 blibli/mock/blibli_mock.py poll --api http://127.0.0.1:8961 --rangka http://127.0.0.1:8101 [--dry-run]

Unlike Shopee, TikTok Shop and Lazada, Blibli's calls need no signature (the Seller API's optional Signature Key stays
off), so the kernel can call Blibli itself: the relay is for demos against the mock and for a backlog after an outage
(--since-days), not a stand-in for missing kernel features.

What the mock answers is blibli/connector.rk's reading of the Seller API, which is NOT confirmed against Blibli's own
reference (a Postman workspace given to sellers; connector.rk experimental.to_confirm lists every assumption). When the
reference is read, the connector and this mock change together. Known from integrators and kept here: Basic auth with
the API client id and key, the header Api-Seller-Key, the query parameters requestId, businessPartnerCode, storeId
(10001), channelId, username; epoch milliseconds; paging from 0; errors {errorCode, errorMessage, success: false}; item
statuses FP, PU, BP, CX, D, X, CR, OS; 429 with errorCode LIMIT_EXCEEDED.
- GET  /v2/proxy/mta/api/businesspartner/v1/order/orderList            filterStartDate, filterEndDate (epoch ms, by last
       change), page, size (1-100, capped by --max-page-size): one row per order item
- GET  .../order/orderDetail?orderNo                                     the order with its items (and, as at Blibli, the
       buyer's masked name and address, which the connector's projection drops)
- GET  .../settlement/settlementList, .../settlement/settlementDetail?orderNo
- POST .../product/updateStock  {merchantCode, productRequests: [{gdnSku, stock}]}: absolute; below what open orders hold
       is refused (success false)
- GET  /calls (Authorization and Api-Seller-Key masked), POST /simulate/create {"skus": [...]}, /simulate/pack/<no> (PU),
  /simulate/ship/<no> (CX, airway bill), /simulate/deliver/<no> (D), /simulate/settle/<no> (the settlement record),
  /simulate/cancel/<no> (X on every item, before shipping), /simulate/out_of_stock/<no>/<orderItemNo> (OS on one item),
  /simulate/request_cancel/<no> (CR), /simulate/next {"status": 429}
The catalogue (TH-ORI, TH-PDS; 50 units each) is the one of fixtures/get_order_detail.json; the mock starts with no order.
Dummy keys only, 127.0.0.1 only, keys from the environment (never argv), never printed. Synthetic data only. Stdlib only.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hmac
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOSTS = ("api.blibli.com",)
LOCAL = ("127.0.0.1", "localhost", "::1")
BASE = "/v2/proxy/mta/api/businesspartner/v1"
LIVE = ("FP", "PU", "BP", "CX", "D")
BEFORE_SHIPPING = ("FP", "PU", "BP")
FLOW_STAGED, FLOW_SETTLED = "blibli_order_staged", "blibli_order_settled"
BUYER_FIELDS = ("customerName", "customerEmail", "recipientName", "recipientPhone", "shippingAddress")


def dummy_key(secret: str) -> bool:
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret or "", re.IGNORECASE))


# ---- the emit mappings of blibli/connector.rk -----------------------------------------------------------------------

def project(c: dict) -> dict:
    """Action get_order_detail's output `detail`."""
    keep = ("orderItemNo", "merchantSku", "gdnSku", "productName", "quantity", "productPrice", "finalPrice", "orderItemStatus", "packageId")
    return {"order": {"orderNo": c["orderNo"], "orderDate": c["orderDate"], "paymentDate": c.get("paymentDate"),
                      "updatedDate": c["updatedDate"], "totalOrderAmount": c["totalOrderAmount"]},
            "statuses": [i["orderItemStatus"] for i in c["items"]],
            "lines": [dict({k: i[k] for k in keep}, awbNumber=i.get("awbNumber"), logisticsProvider=i.get("logisticsProvider"))
                      for i in c["items"]]}


def order_event(row: dict, item: dict) -> dict:
    s = item["statuses"]
    return {"channel": "blibli", "storefront": "BLIBLI", "order_id": row["orderNo"], "status": s,
            "sold": any(x in s for x in LIVE),
            "shipped": not any(x in s for x in BEFORE_SHIPPING) and ("CX" in s or "D" in s),
            "completed": "D" in s and not any(x in s for x in BEFORE_SHIPPING + ("CX", "CR")),
            "cancelled": len(s) > 0 and not any(x in s for x in LIVE + ("CR",)),
            "created_at": item["order"]["orderDate"] // 1000,
            "paid_at": item["order"]["paymentDate"] // 1000 if item["order"]["paymentDate"] is not None else None,
            "updated_at": item["order"]["updatedDate"] // 1000, "currency": "IDR",
            "buyer_total": item["order"]["totalOrderAmount"], "lines": item["lines"]}


def settled_event(record: dict, item: dict) -> dict:
    return {"channel": "blibli", "order_id": record["orderNo"], "currency": "IDR",
            "settled_at": item["settlementDate"] // 1000 if item.get("settlementDate") is not None else None,
            "net": item.get("netAmount"), "adjusted_net": None, "commission_fee": item.get("commissionAmount"),
            "service_fee": None, "transaction_fee": None, "withheld_tax": item.get("pph22Amount"), "income": item}


# ---- the mock -------------------------------------------------------------------------------------------------------

class BlibliError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.status, self.code, self.message = status, code, message


class Mock:
    def __init__(self, fixtures: str, client_id: str, client_key: str, seller_key: str, merchant: str = "TOC-60001",
                 channel_id: str = "contoh-app", username: str = "toko@contoh.test", max_page_size: int = 100, clock=None):
        if not (dummy_key(client_key) and dummy_key(seller_key)):
            raise ValueError("the mock takes dummy keys only (a part dummy or test)")
        self.client_id, self.client_key, self.seller_key = client_id, client_key, seller_key
        self.merchant, self.channel_id, self.username = merchant, channel_id, username
        self.max_page_size = max(1, int(max_page_size))
        self.clock = clock or time.time
        self.lock = threading.RLock()
        self.calls: list[dict] = []
        self.next_status: list[int] = []
        c = json.load(open(os.path.join(fixtures, "get_order_detail.json")))["content"]
        self.catalogue = {i["merchantSku"]: {"gdnSku": i["gdnSku"], "productName": i["productName"], "productPrice": i["productPrice"]}
                          for i in c["items"]}
        self.stock = {v["gdnSku"]: 50 for v in self.catalogue.values()}
        self.orders: dict[str, dict] = {}
        self.settlements: dict[str, dict] = {}
        self.seq = 0

    def ms(self) -> int:
        return int(self.clock() * 1000)

    def check(self, headers, q: dict):
        if self.next_status:
            st = self.next_status.pop(0)
            raise BlibliError(st, "LIMIT_EXCEEDED" if st == 429 else "SYSTEM_ERROR", "Please wait before calling again" if st == 429 else "Internal error")
        want = "Basic " + base64.b64encode(f"{self.client_id}:{self.client_key}".encode()).decode()
        if not hmac.compare_digest(headers.get("Authorization", ""), want):
            raise BlibliError(401, "ERR-MA401001", "Unauthorized API client")
        if not hmac.compare_digest(headers.get("Api-Seller-Key", ""), self.seller_key):
            raise BlibliError(401, "ERR-MA401002", "Invalid Api-Seller-Key")
        for k in ("requestId", "businessPartnerCode", "storeId", "channelId", "username"):
            if not q.get(k):
                raise BlibliError(400, "ERR-PA400001", f"{k} is required")
        if q["businessPartnerCode"] != self.merchant or q.get("storeCode", self.merchant) != self.merchant:
            raise BlibliError(403, "ERR-MA4033009", "The store is not bound to this API client")
        if q["storeId"] != "10001" or q["channelId"] != self.channel_id or q["username"] != self.username:
            raise BlibliError(400, "ERR-PA400002", "Invalid storeId, channelId or username")

    @staticmethod
    def page(rows, q, cap):
        try:
            page, size = int(q.get("page") or 0), int(q.get("size") or 100)
        except ValueError:
            raise BlibliError(400, "ERR-PA400003", "page and size are numbers")
        if page < 0 or not 1 <= size <= 100:
            raise BlibliError(400, "ERR-PA400003", "page from 0, size 1 to 100")
        size = min(size, cap)
        return rows[page * size:(page + 1) * size], {"pageSize": size, "pageNumber": page, "totalRecords": len(rows)}

    def window(self, q):
        try:
            return int(q["filterStartDate"]), int(q["filterEndDate"])
        except (KeyError, ValueError):
            raise BlibliError(400, "ERR-PA400004", "filterStartDate and filterEndDate (epoch ms) are required")

    def order_list(self, q):
        t0, t1 = self.window(q)
        rows = []
        for o in sorted(self.orders.values(), key=lambda o: (o["updatedDate"], o["orderNo"])):
            if t0 <= o["updatedDate"] <= t1:
                rows += [{"orderNo": o["orderNo"], "orderItemNo": i["orderItemNo"], "packageId": i["packageId"],
                          "orderItemStatus": i["orderItemStatus"], "orderDate": o["orderDate"], "updatedDate": o["updatedDate"],
                          "quantity": i["quantity"], "merchantSku": i["merchantSku"]} for i in o["items"]]
        return self.page(rows, q, self.max_page_size)

    def order_detail(self, q):
        o = self.orders.get(q.get("orderNo") or "")
        if not o:
            raise BlibliError(404, "ERR-PA404001", "Order not found")
        return copy.deepcopy(o)

    def settlement_list(self, q):
        t0, t1 = self.window(q)
        rows = [{k: s[k] for k in ("orderNo", "settlementDate", "settlementNo", "netAmount", "paymentStatus")}
                for s in self.settlements.values() if t0 <= s["settlementDate"] <= t1]
        return self.page(rows, q, self.max_page_size)

    def settlement_detail(self, q):
        s = self.settlements.get(q.get("orderNo") or "")
        if not s:
            raise BlibliError(404, "ERR-PA404002", "Settlement not found")
        return copy.deepcopy(s)

    def held(self, gdn: str) -> int:
        return sum(i["quantity"] for o in self.orders.values() for i in o["items"] if i["gdnSku"] == gdn and i["orderItemStatus"] in BEFORE_SHIPPING)

    def update_stock(self, body: dict):
        reqs = body.get("productRequests") if isinstance(body, dict) else None
        if body.get("merchantCode") != self.merchant or not isinstance(reqs, list) or not reqs:
            raise BlibliError(400, "ERR-PA400005", "merchantCode and productRequests are required")
        wanted = []
        for r in reqs:
            try:
                wanted.append((str(r["gdnSku"]), int(r["stock"])))
            except (KeyError, TypeError, ValueError):
                raise BlibliError(400, "ERR-PA400006", "gdnSku and stock are required")
        for gdn, n in wanted:
            if gdn not in self.stock:
                raise BlibliError(400, "ERR-PA400012", "Product not found")
            if n < 0 or n < self.held(gdn):
                raise BlibliError(400, "ERR-PA400013", "Stock is below the stock of open orders")
        for gdn, n in wanted:
            self.stock[gdn] = n   # absolute, never a delta
        return {"gdnSku": wanted[0][0], "stock": wanted[0][1]}

    # -- simulate
    def touch(self, o):
        o["updatedDate"] = max(self.ms(), o["updatedDate"] + 1)

    def create(self, body):
        skus = body.get("skus") or ["TH-ORI"]
        if any(s not in self.catalogue for s in skus):
            raise BlibliError(400, "ERR-PA400012", "unknown merchant sku")
        self.seq += 1
        now = self.ms()
        no = f"125{now // 1000 % 10**6:06d}{self.seq:02d}"
        counts: dict[str, int] = {}
        for s in skus:
            counts[s] = counts.get(s, 0) + 1
        items = []
        for n, (s, qty) in enumerate(counts.items(), 1):
            c = self.catalogue[s]
            items.append({"orderItemNo": f"{no}{n}", "packageId": f"PKG-{no}", "merchantSku": s, "gdnSku": c["gdnSku"],
                          "productName": c["productName"], "quantity": qty, "productPrice": c["productPrice"],
                          "finalPrice": c["productPrice"], "orderItemStatus": "FP", "logisticsProvider": "Blibli Express",
                          "customerName": "contoh", "recipientName": "contoh", "recipientPhone": "08****0000", "shippingAddress": "contoh"})
        total = sum(i["finalPrice"] * i["quantity"] for i in items) + 12000
        o = {"orderNo": no, "orderDate": now, "paymentDate": now, "updatedDate": now, "totalOrderAmount": total, "shippingCost": 12000,
             "customerName": "contoh", "customerEmail": "contoh@contoh.test", "items": items}
        self.orders[no] = o
        return o

    def move(self, no, what, item_no=None):
        o = self.orders.get(no)
        if not o:
            raise BlibliError(404, "ERR-PA404001", "Order not found")
        live = [i for i in o["items"] if i["orderItemStatus"] not in ("X", "OS")]

        def step(frm, to):
            if not live or any(i["orderItemStatus"] not in frm for i in live):
                raise BlibliError(409, "ERR-PA409001", f"items must be in {', '.join(frm)}")
            for i in live:
                i["orderItemStatus"] = to
        if what == "pack":
            step(("FP",), "PU")
        elif what == "ship":
            step(("PU", "BP"), "CX")
            for i in live:
                i["awbNumber"] = f"BLX{no[-10:]}"
        elif what == "deliver":
            step(("CX",), "D")
        elif what == "settle":
            if any(i["orderItemStatus"] != "D" for i in live):
                raise BlibliError(409, "ERR-PA409002", "only a delivered order is settled")
            goods = sum(i["finalPrice"] * i["quantity"] for i in live)
            comm, pph = goods * 8 // 100, goods * 5 // 1000
            self.settlements[no] = {"orderNo": no, "settlementDate": self.ms(), "settlementNo": f"STL-{no}", "orderAmount": goods,
                                    "commissionAmount": comm, "pph22Amount": pph, "shippingSubsidy": 0, "netAmount": goods - comm - pph,
                                    "paymentStatus": "PAID",
                                    "items": [{"orderItemNo": i["orderItemNo"], "merchantSku": i["merchantSku"],
                                               "amount": i["finalPrice"] * i["quantity"], "commissionAmount": i["finalPrice"] * i["quantity"] * 8 // 100}
                                              for i in live]}
            return
        elif what == "cancel":
            step(BEFORE_SHIPPING + ("CR",), "X")
        elif what == "request_cancel":
            step(BEFORE_SHIPPING, "CR")
        elif what == "out_of_stock":
            i = next((x for x in live if x["orderItemNo"] == item_no), None)
            if not i or i["orderItemStatus"] not in BEFORE_SHIPPING:
                raise BlibliError(409, "ERR-PA409003", "no such item, or it left the seller")
            i["orderItemStatus"] = "OS"
        else:
            raise BlibliError(404, "ERR-PA404003", "no such simulation")
        self.touch(o)


def envelope(rid, content, page=None):
    d = {"requestId": rid, "errorCode": None, "errorMessage": None, "success": True, "content": content}
    if page is not None:
        d["pageMetaData"] = page
    return d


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
            if u.path == "/calls" and method == "GET":
                with m.lock:
                    return self.send(200, {"calls": list(m.calls)})
            if u.path.startswith("/simulate/") and method == "POST":
                return self.simulate(u.path, raw)
            rid = q.get("requestId", "")
            with m.lock:
                m.calls.append({"method": method, "path": u.path, "query": q,
                                "authorization": "REDACTED" if self.headers.get("Authorization") else "",
                                "api_seller_key": "REDACTED" if self.headers.get("Api-Seller-Key") else ""})
                try:
                    if not u.path.startswith(BASE + "/"):
                        raise BlibliError(404, "ERR-PA404000", "Not found")
                    m.check(self.headers, q)
                    p = u.path[len(BASE):]
                    page = None
                    if p == "/order/orderList" and method == "GET":
                        content, page = m.order_list(q)
                    elif p == "/order/orderDetail" and method == "GET":
                        content = m.order_detail(q)
                    elif p == "/settlement/settlementList" and method == "GET":
                        content, page = m.settlement_list(q)
                    elif p == "/settlement/settlementDetail" and method == "GET":
                        content = m.settlement_detail(q)
                    elif p == "/product/updateStock" and method == "POST":
                        try:
                            body = json.loads(raw or b"{}")
                        except ValueError:
                            raise BlibliError(400, "ERR-PA400000", "Body is not JSON")
                        content = m.update_stock(body)
                    else:
                        raise BlibliError(404, "ERR-PA404000", "Not found")
                except BlibliError as e:
                    # a refusal of a stock update answers 200 with success false, as Blibli's envelope does
                    st = 200 if e.status == 400 and u.path.endswith("/product/updateStock") else e.status
                    return self.send(st, {"requestId": rid, "errorCode": e.code, "errorMessage": e.message, "success": False, "content": None})
            self.send(200, envelope(rid, content, page))

        def simulate(self, path, raw):
            parts = path.strip("/").split("/")
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = {}
            with m.lock:
                try:
                    if parts[1] == "next":
                        m.next_status.append(int(body.get("status") or 429))
                        return self.send(200, {"queued": True})
                    if parts[1] == "create":
                        o = m.create(body)
                    else:
                        m.move(parts[2], parts[1], parts[3] if len(parts) > 3 else None)
                        o = m.orders[parts[2]]
                except BlibliError as e:
                    return self.send(e.status, {"error": e.message})
                except IndexError:
                    return self.send(404, {"error": "no such simulation"})
                return self.send(200, {"order": copy.deepcopy(o)})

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
    raise SystemExit("--rangka must be https://<kernel> or http://127.0.0.1:<port>")


class Client:
    def __init__(self, api, client_id, client_key, seller_key, merchant, channel_id, username, now=None):
        self.api = check_api(api)
        self.auth = "Basic " + base64.b64encode(f"{client_id}:{client_key}".encode()).decode()
        self.seller_key, self.merchant, self.channel_id, self.username = seller_key, merchant, channel_id, username
        self.now = now or time.time
        self.calls, self.seq = 0, 0

    def call(self, method, path, query=None, body=None):
        self.seq += 1
        q = {"requestId": f"rk-{int(self.now())}-{self.seq}", "businessPartnerCode": self.merchant, "storeCode": self.merchant,
             "storeId": "10001", "channelId": self.channel_id, "username": self.username, **{k: str(v) for k, v in (query or {}).items()}}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"{self.api}{BASE}{path}?{urllib.parse.urlencode(q)}", data=data, method=method,
                                     headers={"Authorization": self.auth, "Api-Seller-Key": self.seller_key, "Accept": "application/json",
                                              **({"Content-Type": "application/json"} if data else {})})
        self.calls += 1
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                doc = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                doc = json.loads(e.read() or b"{}")
            except ValueError:
                doc = {"success": False, "errorCode": f"http_{e.code}", "errorMessage": ""}
        return doc


class PollError(Exception):
    pass


def ok(doc):
    if not doc.get("success"):
        raise PollError(f"{doc.get('errorCode')}: {doc.get('errorMessage')}")
    return doc


def update_stock(c: Client, gdn_sku: str, quantity: int, revision: str) -> list:
    """Action update_stock: [] when Blibli took it, else the error as a one-entry list (output failures)."""
    c.seq += 1
    doc = c.call("POST", "/product/updateStock", {"requestId": revision},
                 {"merchantCode": c.merchant, "productRequests": [{"gdnSku": gdn_sku, "stock": int(quantity)}]})
    return [] if doc.get("success") else [{"code": doc.get("errorCode"), "message": doc.get("errorMessage")}]


def collect(c: Client, since_days: float = 2, settled_days: float = 31, max_pages: int = 50):
    now_ms = int(c.now() * 1000)
    events, seen = [], []
    for page in range(max_pages):
        d = ok(c.call("GET", "/order/orderList", {"filterStartDate": now_ms - int(since_days * 86400000), "filterEndDate": now_ms,
                                                   "page": page, "size": 100}))
        for row in d.get("content") or []:
            if row["orderNo"] in seen:
                continue   # one row per order item: the kernel's each key reads an order once
            seen.append(row["orderNo"])
            det = ok(c.call("GET", "/order/orderDetail", {"orderNo": row["orderNo"]}))["content"]
            events.append((FLOW_STAGED, order_event(row, project(det))))
        meta = d.get("pageMetaData") or {}
        if (page + 1) * int(meta.get("pageSize") or 100) >= int(meta.get("totalRecords") or 0):
            break
    for page in range(max_pages):
        d = ok(c.call("GET", "/settlement/settlementList", {"filterStartDate": now_ms - int(settled_days * 86400000),
                                                             "filterEndDate": now_ms, "page": page, "size": 100}))
        for rec in d.get("content") or []:
            s = ok(c.call("GET", "/settlement/settlementDetail", {"orderNo": rec["orderNo"]}))["content"]
            events.append((FLOW_SETTLED, settled_event(rec, s)))
        meta = d.get("pageMetaData") or {}
        if (page + 1) * int(meta.get("pageSize") or 100) >= int(meta.get("totalRecords") or 0):
            break
    return events


def deliver(events, rangka, rangka_token):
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
    s.add_argument("--port", type=int, default=8961)
    s.add_argument("--fixtures", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures"))
    s.add_argument("--client-id", default="mta-api-contoh")
    s.add_argument("--merchant", default="TOC-60001")
    s.add_argument("--channel-id", default="contoh-app")
    s.add_argument("--username", default="toko@contoh.test")
    s.add_argument("--max-page-size", type=int, default=100)
    p = sub.add_parser("poll")
    p.add_argument("--api", required=True)
    p.add_argument("--rangka")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--since-days", type=float, default=2)
    p.add_argument("--settled-days", type=float, default=31)
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        ck, sk = os.environ.get("BLIBLI_MOCK_CLIENT_KEY", ""), os.environ.get("BLIBLI_MOCK_SELLER_KEY", "")
        if not (dummy_key(ck) and dummy_key(sk)):
            ap.error("set BLIBLI_MOCK_CLIENT_KEY and BLIBLI_MOCK_SELLER_KEY to dummy keys (a part dummy or test)")
        mock = Mock(a.fixtures, a.client_id, ck, sk, a.merchant, a.channel_id, a.username, a.max_page_size)
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(mock))
        print(f"blibli mock: http://127.0.0.1:{srv.server_address[1]} (store {a.merchant})", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    api = check_api(a.api)
    if not a.dry_run:
        if not a.rangka:
            ap.error("--rangka is needed unless --dry-run")
        check_rangka(a.rangka)
    env = {k: os.environ.get(k, "") for k in ("BLIBLI_CLIENT_ID", "BLIBLI_CLIENT_KEY", "BLIBLI_SELLER_KEY", "BLIBLI_MERCHANT",
                                              "BLIBLI_CHANNEL_ID", "BLIBLI_USERNAME", "RANGKA_TOKEN")}
    missing = [k for k, v in env.items() if not v and (k != "RANGKA_TOKEN" or not a.dry_run)]
    if missing:
        sys.exit("set " + ", ".join(missing))
    c = Client(api, env["BLIBLI_CLIENT_ID"], env["BLIBLI_CLIENT_KEY"], env["BLIBLI_SELLER_KEY"], env["BLIBLI_MERCHANT"],
               env["BLIBLI_CHANNEL_ID"], env["BLIBLI_USERNAME"])
    try:
        events = collect(c, a.since_days, a.settled_days)
    except PollError as e:
        sys.exit(f"blibli poll: {e}")
    if a.dry_run:
        for flow, ev in events:
            print(json.dumps({"flow": flow, "event": ev}, ensure_ascii=False))
        print(json.dumps({"events": len(events), "calls": c.calls}), file=sys.stderr)
        return 0
    out = deliver(events, a.rangka, env["RANGKA_TOKEN"])
    out.update(calls=c.calls)
    print(json.dumps(out))
    return 0 if not out["refused"] else 1


if __name__ == "__main__":
    sys.exit(main())
