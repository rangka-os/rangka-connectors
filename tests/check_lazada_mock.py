#!/usr/bin/env python3
"""Check lazada/mock/lazada_mock.py: Lazada's base string and sign, every call refused the way Lazada refuses it (wrong
sign, stale timestamp, unknown app key, missing or expired token), the token refresh and its rotation, order paging, no
buyer data in an event, the item statuses of a simulated order against the flag rule of marketplace/README.md
(including a partly cancelled order and cash on delivery), fee lines that settle only when paid, the stock push (an
absolute number, refused below what open orders hold), and the relay: events with exactly the emit keys of
lazada/connector.rk, posted once each to the tenant's flows with the Rangka token. The shared lifecycle is in
tests/check_marketplace_mocks.py. Stdlib and PyYAML only, no network beyond 127.0.0.1.

    python3 tests/check_lazada_mock.py
"""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lazada", "mock"))
import lazada_mock as m  # noqa: E402

FIX = os.path.join(ROOT, "lazada", "fixtures")
SPEC = yaml.safe_load(open(os.path.join(ROOT, "lazada", "connector.rk")))
APP, KEY, AT, RT = "100001", "test-dummy-lazada-check", "dummy-access-check", "dummy-refresh-check"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


def serve(h):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def get(base, path, q):
    try:
        with urllib.request.urlopen(f"{base}{path}?{urllib.parse.urlencode(q)}", timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def sim(base, what, body=None):
    req = urllib.request.Request(f"{base}/simulate/{what}", data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


# 1. Lazada's signing guide (docId=108068): path + sorted name+value pairs, UPPER-CASE hex HMAC-SHA256
params = {"app_key": "123456", "access_token": "test", "timestamp": "1517820392000", "sign_method": "sha256", "order_id": "1234"}
check("base string = path + sorted name+value", m.base_string("/order/get", params) ==
      "/order/getaccess_tokentestapp_key123456order_id1234sign_methodsha256timestamp1517820392000")
want = hmac.new(b"k-test", m.base_string("/order/get", params).encode(), hashlib.sha256).hexdigest().upper()
check("sign = UPPER-CASE hex HMAC-SHA256(app secret, base string)", m.sign("k-test", "/order/get", params) == want and want.isupper())
check("sign ignores a sign parameter", m.sign("k-test", "/order/get", dict(params, sign="X")) == want)

clock = Clock(1797300000)   # 2026-12-14 WIB
mock = m.Mock(FIX, APP, KEY, AT, RT, max_page_size=2, clock=clock)
srv, base = serve(m.handler(mock))


def signed(path, extra, token=AT, ts=None, secret=KEY, app=APP):
    q = dict(extra, app_key=app, timestamp=str((clock.t if ts is None else ts) * 1000), sign_method="sha256")
    if token is not None:
        q["access_token"] = token
    q["sign"] = m.sign(secret, path, q)
    return q


win = {"update_after": "2026-12-12T00:00:00Z"}
st, out = get(base, "/rest/orders/get", signed("/orders/get", win))
check("a signed call answers code 0", st == 200 and out["code"] == "0" and out["data"]["orders"] == [], out)
for name, q, code in (("wrong sign", dict(signed("/orders/get", win), sign="0" * 64), "IncompleteSignature"),
                      ("stale timestamp", signed("/orders/get", win, ts=clock.t - 7201), "InvalidTimestamp"),
                      ("unknown app key", signed("/orders/get", win, app="999"), "InvalidParameter"),
                      ("no access token", signed("/orders/get", win, token=None), "IllegalAccessToken"),
                      ("unknown access token", signed("/orders/get", win, token="nope"), "IllegalAccessToken")):
    st, out = get(base, "/rest/orders/get", q)
    check(f"{name}: {code}", st == 400 and out.get("code") == code and out.get("request_id"), out)
st, out = get(base, "/rest/orders/get", signed("/orders/get", {}))
check("orders without update_after: MissingParameter", out.get("code") == "MissingParameter", out)

# 2. orders: flags, paging, no buyer data
c = m.Client(base, APP, KEY, AT, RT, now=clock)
_, o1 = sim(base, "create", {"skus": ["TH-ORI", "TH-PDS"]})
oid = o1["order"]["order_id"]
check("a new order is unpaid, one item per unit", o1["order"]["statuses"] == ["unpaid"] and len(o1["items"]) == 2, o1)
_, cod = sim(base, "create", {"skus": ["TH-ORI"], "cod": True})
check("a COD order is pending without payment_time", cod["order"]["statuses"] == ["pending"] and "payment_time" not in cod["items"][0], cod)
clock.t += 60
sim(base, f"pay/{oid}")
clock.t += 60


def ev(order_id):
    evs = [e for f, e in m.collect(c, 2) if f == m.FLOW_STAGED and e["order_id"] == order_id]
    return evs[0] if evs else None


e = ev(oid)
check("paid: sold with paid_at in seconds", e and e["sold"] and not e["shipped"] and e["paid_at"] == clock.t - 60, e)
ecod = ev(cod["order"]["order_id"])
check("COD: sold before payment, paid_at null", ecod and ecod["sold"] and ecod["paid_at"] is None, ecod)
emit = set(next(t for t in SPEC["triggers"] if t["name"] == "order_changed")["emit"])
check("events have exactly the emit keys of order_changed", set(e) == emit, set(e) ^ emit)
check("no buyer field in an event", not ({"customer_first_name", "address_shipping", "address_billing", "buyer_id"} & set(json.dumps(e).replace('"', " ").split())), e)
_, o3 = sim(base, "create", {"skus": ["TH-ORI", "TH-PDS"]})
sim(base, f"pay/{o3['order']['order_id']}")
sim(base, f"cancel_item/{o3['order']['order_id']}/{o3['items'][1]['order_item_id']}")
e3 = ev(o3["order"]["order_id"])
check("one item cancelled: the order goes on (sold), its line says canceled",
      e3 and e3["sold"] and not e3["cancelled"] and sorted(e3["status"]) == ["canceled", "pending"]
      and [li["status"] for li in e3["lines"]] == ["pending", "canceled"], e3)
calls = len(mock.calls)
m.collect(c, 2)
pages = [x for x in mock.calls[calls:] if x["path"] == "/rest/orders/get"]
check("the relay follows every page (3 orders, pages of 2)", len(pages) == 2, pages)
sim(base, f"pack/{oid}")
sim(base, f"ship/{oid}")
e = ev(oid)
check("shipping: sold and shipped", e["sold"] and e["shipped"] and not e["completed"], e)
st, out = get(base, "/rest/order/items/get", signed("/order/items/get", {"order_id": oid}))
check("the tracking code is on the items", out["data"][0]["tracking_code"].startswith("LXID"), out)
st, _ = sim(base, f"cancel/{oid}")
check("a shipped order cannot be cancelled", st == 409)

# 3. stock: absolute, refused below what open orders hold
cat = mock.catalogue["TH-PDS"]
check("a push of 9 is taken", m.update_stock(c, cat["product_id"], cat["sku_id"], 9) == [] and mock.stock[(cat["product_id"], cat["sku_id"])] == 9)
_, o4 = sim(base, "create", {"skus": ["TH-PDS", "TH-PDS"]})
sim(base, f"pay/{o4['order']['order_id']}")
held = mock.held(cat["product_id"], cat["sku_id"])
bad = m.update_stock(c, cat["product_id"], cat["sku_id"], held - 1)
check("a push below the units open orders hold is refused per SKU", held == 2 and bad and bad[0]["field"] == "Quantity", (held, bad))
push = [x for x in mock.calls if x["path"].endswith("price_quantity/update")][-1]
check("the stock payload is the form field of connector.rk", "<Quantity>" in push["form"]["payload"]
      and next(a for a in SPEC["experimental"]["actions"] if a["name"] == "update_stock")["request"]["form"]["payload"].startswith("<Request>"), push)

# 4. fee lines: they appear on delivery, unpaid, and are paid on release
sim(base, f"deliver/{oid}")
e = ev(oid)
check("delivered: completed", e["completed"], e)
lines = [s for f, s in m.collect(c, 2) if f == m.FLOW_SETTLED and s["order_id"] == oid]
check("one settled event per order, null named fees, income = every fee line",
      len(lines) == 1 and lines[0]["net"] is None and len(lines[0]["income"]) == 6, lines)
check("before release every line is paid_status No", all(x["paid_status"] == "No" for x in lines[0]["income"]))
sim(base, f"release/{oid}")
lines = [s for f, s in m.collect(c, 2) if f == m.FLOW_SETTLED and s["order_id"] == oid]
payout = sum(float(x["amount"]) for x in lines[0]["income"])
check("after release every line is Yes and the lines sum to the payout", all(x["paid_status"] == "Yes" for x in lines[0]["income"]) and payout == 31000 - 2480 - 620, payout)
emit_s = set(next(t for t in SPEC["triggers"] if t["name"] == "order_settled")["emit"])
check("settled events have exactly the emit keys of order_settled", set(lines[0]) == emit_s, set(lines[0]) ^ emit_s)

# 5. token refresh: rotation; the old refresh token stops working
tf = os.path.join(tempfile.mkdtemp(), "tokens.json")
sim(base, "expire_token")
c2 = m.Client(base, APP, KEY, AT, RT, token_file=tf, now=clock)
evs = m.collect(c2, 2)
check("an expired token is refreshed once and the poll goes on", c2.refreshed and evs, c2.refreshed)
saved = json.load(open(tf))
check("the new pair is written with mode 0600", oct(os.stat(tf).st_mode & 0o777) == "0o600" and saved["refresh_token"] != RT)
st, out = get(base, "/rest/auth/token/refresh", signed("/auth/token/refresh", {"refresh_token": RT}, token=None))
check("the old refresh token is refused", out.get("code") == "IllegalRefreshToken", out)
c3 = m.Client(base, APP, KEY, "expired", RT, now=clock)
try:
    m.collect(c3, 2)
    check("without --token-file an expired token stops the run", False)
except SystemExit:
    check("without --token-file an expired token stops the run", True)

# 6. delivery: one POST per event to the flows, with the Rangka token
got = []


class K(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        got.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")


ksrv, kbase = serve(K)
c4 = m.Client(base, APP, KEY, saved["access_token"], saved["refresh_token"], now=clock)
evs = m.collect(c4, 2)
out = m.deliver(evs, kbase, "rk-token-check")
check("every event is posted once to its flow with the Rangka token", out["delivered"] == len(evs) == len(got)
      and all(p in ("/api/v1/flows/lazada_order_staged/run", "/api/v1/flows/lazada_order_settled/run") and a == "Bearer rk-token-check" for p, a, _ in got), out)

# 7. the guards
for bad_api in ("http://example.com", "https://evil.example"):
    try:
        m.check_api(bad_api)
        check(f"--api {bad_api} is refused", False)
    except SystemExit:
        check(f"--api {bad_api} is refused", True)
try:
    m.Mock(FIX, APP, "a-real-looking-secret", AT, RT)
    check("a secret that is not a dummy is refused", False)
except ValueError:
    check("a secret that is not a dummy is refused", True)
check("/calls masks tokens and sign", AT not in json.dumps(mock.calls) and all(x["query"].get("sign") in ("***", None) for x in mock.calls))
srv.shutdown()
ksrv.shutdown()
print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
