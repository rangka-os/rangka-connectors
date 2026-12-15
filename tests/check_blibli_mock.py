#!/usr/bin/env python3
"""Check blibli/mock/blibli_mock.py against blibli/connector.rk: every action's request is built from the manifest (url,
query, the Api-Seller-Key header and Basic auth from auth.basic) and accepted by the mock; the refusals the integrators
describe (wrong client, wrong seller key, a store not bound to the client, a missing parameter, 429 LIMIT_EXCEEDED,
which the manifest retries); item statuses against the flag rule of connector.rk (out of stock on one item, a
cancellation the seller has not answered, a full cancellation); a refused stock push is success false and comes back in
failures; and the relay posts each event once. The shared lifecycle is in tests/check_marketplace_mocks.py.
Stdlib and PyYAML only, no network beyond 127.0.0.1.

    python3 tests/check_blibli_mock.py
"""
import base64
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

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blibli", "mock"))
import blibli_mock as m  # noqa: E402

FIX = os.path.join(ROOT, "blibli", "fixtures")
SPEC = yaml.safe_load(open(os.path.join(ROOT, "blibli", "connector.rk")))
CID, CK, SK = "mta-api-contoh", "test-dummy-blibli-check", "test-dummy-blibli-seller-check"
AUTH = {"client_id": CID, "client_key": CK, "api_seller_key": SK, "business_partner_code": "TOC-60001", "channel_id": "contoh-app",
        "username": "toko@contoh.test"}
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


def serve(h):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def render(name, auth, inp):
    """The request the kernel builds: {auth.x} and {input.x}; auth.basic gives the Authorization header."""
    act = next(a for a in SPEC["actions"] if a["name"] == name)
    vals = {**{f"auth.{k}": v for k, v in auth.items()}, **{f"input.{k}": v for k, v in inp.items()}}

    def sub(v):
        if isinstance(v, str):
            one = re.fullmatch(r"\{([a-z_.]+)\}", v)
            if one:
                return vals[one.group(1)]
            return re.sub(r"\{([a-z_.]+)\}", lambda mm: str(vals[mm.group(1)]), v)
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        if isinstance(v, list):
            return [sub(x) for x in v]
        return v

    req = act["request"]
    b = SPEC["auth"]["basic"]
    headers = {k: sub(v) for k, v in req.get("headers", {}).items()}
    headers["Authorization"] = "Basic " + base64.b64encode(f"{sub(b['username'])}:{sub(b['password'])}".encode()).decode()
    q = {k: sub(v) for k, v in req.get("query", {}).items()}
    body = sub(req["body"]) if "body" in req else None
    return req["method"], sub(req["url"]), q, headers, body, act


def send(base, name, inp, auth=None):
    method, url, q, headers, body, act = render(name, auth or AUTH, inp)
    check(f"{name}: https to a host of connector.rk", url.startswith("https://") and url.split("/")[2] in SPEC["hosts"], url)
    path = "/" + url.split("/", 3)[3]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{base}{path}?{urllib.parse.urlencode(q)}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read()), act
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), act


def sim(base, what, body=None):
    req = urllib.request.Request(f"{base}/simulate/{what}", data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


mock = m.Mock(FIX, CID, CK, SK, max_page_size=100)
srv, base = serve(m.handler(mock))
now_ms = int(time.time() * 1000)
win = {"request_id": "rk-check-1", "from_ms": str(now_ms - 172800000), "to_ms": str(now_ms + 60000), "page": 0}

# The manifest itself
check("auth.basic is the client id and key", SPEC["auth"]["basic"] == {"username": "{auth.client_id}", "password": "{auth.client_key}"})
check("the seller key travels only in the Api-Seller-Key header", all(a["request"].get("headers", {}).get("Api-Seller-Key") == "{auth.api_seller_key}"
                                                                       and "api_seller_key" not in json.dumps(a["request"].get("query", {})) for a in SPEC["actions"]))
check("every action sends storeId 10001", all(a["request"]["query"]["storeId"] == "10001" for a in SPEC["actions"]))
check("nothing under experimental is needed to call Blibli", "sign" not in SPEC.get("experimental", {}) and "actions" not in SPEC.get("experimental", {}))

# Orders: requests built from the manifest
_, o = sim(base, "create", {"skus": ["TH-ORI", "TH-PDS", "TH-PDS"]})
no = o["order"]["orderNo"]
st, out, act = send(base, "list_orders", win)
check("list_orders is accepted: one row per order item", st == 200 and out["success"] and len(out["content"]) == 2 and out["pageMetaData"]["totalRecords"] == 2, out)
check("list_orders output paths are in the answer", "content" in out and "totalRecords" in out["pageMetaData"] and "success" in out)
st, out, act = send(base, "get_order_detail", {"order_no": no, "request_id": "rk-check-2"})
check("get_order_detail is accepted: the order and its items", st == 200 and out["content"]["orderNo"] == no and len(out["content"]["items"]) == 2, out)
for f in ("orderNo", "orderDate", "paymentDate", "updatedDate", "totalOrderAmount"):
    check(f"get_order_detail answers {f}", f in out["content"])
for f in ("orderItemNo", "merchantSku", "gdnSku", "productName", "quantity", "productPrice", "finalPrice", "orderItemStatus", "packageId"):
    check(f"each item answers {f}", all(f in i for i in out["content"]["items"]))
proj = m.project(out["content"])
check("the projection keeps no buyer field", not ({"customerName", "customerEmail", "recipientName", "recipientPhone", "shippingAddress"} & set(json.dumps(proj).replace('"', " ").split())), proj)

c = m.Client(base, CID, CK, SK, "TOC-60001", "contoh-app", "toko@contoh.test")


def ev(order_no):
    evs = [e for f, e in m.collect(c, 2) if f == m.FLOW_STAGED and e["order_id"] == order_no]
    return evs[0] if evs else None


e = ev(no)
check("a new Blibli order (paid, FP) is sold", e["sold"] and not e["shipped"] and e["status"] == ["FP", "FP"], e)
_, o2 = sim(base, "create", {"skus": ["TH-ORI", "TH-PDS"]})
no2 = o2["order"]["orderNo"]
sim(base, f"out_of_stock/{no2}/{o2['order']['items'][1]['orderItemNo']}")
e2 = ev(no2)
check("one item out of stock: the order goes on, that line is OS", e2["sold"] and not e2["cancelled"] and [li["orderItemStatus"] for li in e2["lines"]] == ["FP", "OS"], e2)
_, o3 = sim(base, "create", {"skus": ["TH-ORI"]})
sim(base, f"request_cancel/{o3['order']['orderNo']}")
e3 = ev(o3["order"]["orderNo"])
check("the customer asked to cancel (CR): no flag", not any(e3[f] for f in ("sold", "shipped", "completed", "cancelled")), e3)
sim(base, f"cancel/{o3['order']['orderNo']}")
e3 = ev(o3["order"]["orderNo"])
check("then cancelled (X): cancelled", e3["cancelled"] and not e3["sold"], e3)
emit = set(next(t for t in SPEC["triggers"] if t["name"] == "order_changed")["emit"])
check("events have exactly the emit keys of order_changed", set(e) == emit, set(e) ^ emit)

# Tracking, settlement
sim(base, f"pack/{no}")
sim(base, f"ship/{no}")
st, out, act = send(base, "get_tracking", {"order_no": no, "request_id": "rk-check-3"})
check("get_tracking reads the airway bill", out["content"]["items"][0]["awbNumber"].startswith("BLX"), out)
sim(base, f"deliver/{no}")
sim(base, f"settle/{no}")
st, out, act = send(base, "list_settlements", dict(win, request_id="rk-check-4"))
check("list_settlements is accepted", st == 200 and [r["orderNo"] for r in out["content"]] == [no], out)
st, out, act = send(base, "get_settlement", {"order_no": no, "request_id": "rk-check-5"})
rec = out["content"]
check("get_settlement: net = goods - commission - PPh 22", rec["netAmount"] == rec["orderAmount"] - rec["commissionAmount"] - rec["pph22Amount"]
      and rec["orderAmount"] == 47000, rec)
s = [x for f, x in m.collect(c, 2) if f == m.FLOW_SETTLED]
check("order_settled: net, commission and withheld tax from the record, the rest null",
      len(s) == 1 and s[0]["net"] == rec["netAmount"] and s[0]["commission_fee"] == 3760 and s[0]["withheld_tax"] == 235
      and s[0]["adjusted_net"] is None and s[0]["service_fee"] is None, s)

# Stock: absolute; refused as success false, which the manifest's failures reads
gdn = mock.catalogue["TH-PDS"]["gdnSku"]
st, out, act = send(base, "update_stock", {"gdn_sku": gdn, "quantity": 12, "revision": "1797300000001"})
check("update_stock built from the manifest sets 12", st == 200 and out["success"] and mock.stock[gdn] == 12, out)
check("update_stock's idempotency holds gdn_sku, quantity and revision", act["idempotency"] == "input.gdn_sku + ':' + string(input.quantity) + ':' + input.revision")
gdn = mock.catalogue["TH-ORI"]["gdnSku"]   # one unit held by the order whose other item is out of stock
held = mock.held(gdn)
st, out, act = send(base, "update_stock", {"gdn_sku": gdn, "quantity": held - 1, "revision": "1797300000002"})
check("a quantity below the units open orders hold: success false with errorCode", held == 1 and st == 200 and out["success"] is False and out["errorCode"], (held, out))
check("update_stock() of the relay returns that as failures", m.update_stock(c, gdn, held - 1, "1797300000003")[0]["code"] == out["errorCode"])

# Refusals
for name, auth, status, code in (("a wrong client key", dict(AUTH, client_key="test-dummy-other"), 401, "ERR-MA401001"),
                                 ("a wrong seller key", dict(AUTH, api_seller_key="test-dummy-other"), 401, "ERR-MA401002"),
                                 ("a store not bound to the client", dict(AUTH, business_partner_code="TOC-99999"), 403, "ERR-MA4033009")):
    st, out, _ = send(base, "list_orders", win, auth)
    check(f"{name}: {status} {code}, success false", st == status and out["errorCode"] == code and out["success"] is False, (st, out))
st, out, _ = send(base, "list_orders", dict(win, request_id=""))
check("no requestId: 400", st == 400 and out["success"] is False, out)
sim(base, "next", {"status": 429})
st, out, act = send(base, "list_orders", win)
retry_on = set(act["retry"].get("on") or act["retry"].get(True) or [])
check("429 LIMIT_EXCEEDED, which the manifest retries", st == 429 and out["errorCode"] == "LIMIT_EXCEEDED" and 429 in retry_on, (st, out))

# The relay posts each event once, with the Rangka token
got = []


class K(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        got.append((self.path, self.headers.get("Authorization")))
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")


ksrv, kbase = serve(K)
evs = m.collect(c, 2)
out = m.deliver(evs, kbase, "rk-token-check")
check("every event is posted once to its flow with the Rangka token", out["delivered"] == len(evs) == len(got) == 4
      and all(a == "Bearer rk-token-check" for _, a in got), (out, got))
check("/calls masks the keys", CK not in json.dumps(mock.calls) and SK not in json.dumps(mock.calls))
try:
    m.Mock(FIX, CID, "a-real-key", SK)
    check("a key that is not a dummy is refused", False)
except ValueError:
    check("a key that is not a dummy is refused", True)
srv.shutdown()
ksrv.shutdown()
print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
