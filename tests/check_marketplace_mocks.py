#!/usr/bin/env python3
"""The shared marketplace test suite (marketplace/README.md): every marketplace connector and its mock go through the
same checks, so a new marketplace is done when it passes them. Today: shopee, tiktok_shop, lazada, blibli.

For each marketplace, from its own connector.rk and fixtures, and through its own mock and poll relay (in this process,
127.0.0.1 only, dummy keys only):

1. The spec: triggers order_changed and order_settled emit exactly the fields of "Events" (no more, no fewer); the
   actions of "Actions every marketplace connector has" exist (update_stock may sit under experimental.actions while the
   kernel cannot sign the vendor's requests); update_stock takes a required revision that is in its idempotency key and
   outputs failures; fixtures/expect.json pins every flag for at least one sold, one cancelled and one in-between order.
2. One order's life, the same steps everywhere: created (a marketplace that lists unpaid orders shows no flag), paid
   (sold), shipped (sold and shipped), delivered and paid out (completed, and an order_settled event for it). A second
   order is cancelled before shipping (cancelled, not sold). Every event has exactly the emit keys of connector.rk, the
   connector's channel, currency IDR, times in Unix seconds, and no buyer data; its lines give the SKUs and quantities
   ordered through the "Lines per marketplace" fields; it goes to flow <channel>_order_staged or _order_settled.
3. The same poll twice gives the same events (the kernel drops an event whose values did not change).
4. update_stock sets an absolute quantity (7, then 3, reads 7 then 3), and an unknown product comes back in failures.

    python3 tests/check_marketplace_mocks.py [shopee tiktok_shop lazada blibli]

Needs PyYAML (as tests/check_fixtures.py does).
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("shopee", "tiktok_shop", "lazada", "blibli"):
    sys.path.insert(0, os.path.join(ROOT, d, "mock"))

ORDER_FIELDS = {"channel", "storefront", "order_id", "status", "sold", "shipped", "completed", "cancelled", "created_at", "paid_at",
                "updated_at", "currency", "buyer_total", "lines"}
SETTLED_FIELDS = {"channel", "order_id", "currency", "settled_at", "net", "adjusted_net", "commission_fee", "service_fee",
                  "transaction_fee", "withheld_tax", "income"}
FLAGS = ("sold", "shipped", "completed", "cancelled")
BUYER = {"recipient_address", "buyer_username", "buyer_user_id", "buyer_nickname", "buyer_email", "buyer_message", "user_id",
         "customer_first_name", "customer_last_name", "address_shipping", "address_billing", "buyer_id", "customerName",
         "customerEmail", "recipientName", "recipientPhone", "shippingAddress", "phone", "full_address"}
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


def serve(h):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def post(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body or {}).encode(), method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from keys(v)


# ---- one adapter per marketplace: how its mock is driven, and its column of "Lines per marketplace" -----------------
# Each gives: start(), create({sku: qty}) -> order id, step(order, what) for pay / ship / deliver / payout / cancel,
# poll() -> [(flow, event)], push(sku, qty, revision) -> failures, stock(sku) -> int, line_sku(line), line_qty(line),
# skus (two SKUs of its catalogue), lists_unpaid (whether an order is listed before it is paid).

class Shopee:
    name, lists_unpaid, skus = "shopee", True, ("TH-ORI", "TH-PDS")
    KEY, PID, SHOP, AT, RT = "test-dummy-shopee-suite", 2009001, 880001, "dummy-access-suite", "dummy-refresh-suite"

    def start(self):
        import shopee_mock as m
        self.m = m
        self.mock = m.Mock(os.path.join(ROOT, "shopee", "fixtures"), self.PID, self.KEY, self.SHOP, self.AT, self.RT)
        self.srv, self.base = serve(m.handler(self.mock))
        self.client = m.Client(self.base, self.PID, self.KEY, self.SHOP, self.AT, self.RT)
        self.ids = {}
        for (item, model), c in self.mock.catalogue.items():
            self.ids[c["model_sku"] or c["item_sku"]] = (item, model)

    def create(self, lines):
        st, out = post(f"{self.base}/simulate/create", {"lines": [{"item_id": self.ids[s][0], "model_id": self.ids[s][1], "qty": q}
                                                                  for s, q in lines.items()]})
        return out["order_sn"]

    def step(self, oid, what):
        if what == "deliver":
            return 200   # Shopee's buyer confirms receipt and the order completes in one step (payout)
        st, out = post(f"{self.base}/simulate/{ {'payout': 'complete'}.get(what, what) }/{oid}")
        return st

    def poll(self):
        # Shopee's update_time only goes up, by one second when two steps fall in the same second; the poll's window ends
        # at now, so wait until the newest change is not in the future
        newest = max(o["update_time"] for o in self.mock.orders.values())
        while time.time() < newest + 1:
            time.sleep(0.1)
        return self.m.collect(self.client, since_days=2)

    def push(self, sku, qty, revision):
        item, model = self.ids.get(sku, (9999999, 0))
        try:
            r = self.client.call("POST", "/api/v2/product/update_stock", body={"item_id": item, "stock_list": [
                {"model_id": model, "seller_stock": [{"stock": qty}]}]})["response"]
            return r.get("failure_list") or []
        except self.m.ShopeeError as e:
            return [{"error": e.error, "message": e.message}]

    def stock(self, sku):
        return self.mock.stock[self.ids[sku]]["stock"]

    @staticmethod
    def line_sku(li):
        return li.get("model_sku") or li.get("item_sku")

    @staticmethod
    def line_qty(li):
        return li["model_quantity_purchased"]


class TikTokShop:
    name, lists_unpaid, skus = "tiktok_shop", True, ("TH-ORI", "TH-PDS")
    SECRET, APP, AT, RT = "tts-test-dummy-suite", "demo-app-key", "demo-tts-access-suite", "demo-tts-refresh-suite"

    def start(self):
        import tiktok_shop_mock as m
        self.m = m
        self.st = m.State(os.path.join(ROOT, "tiktok_shop", "fixtures"), self.APP, self.SECRET, self.AT, self.RT)
        self.srv, self.base = serve(m.handler(self.st))
        self.client = m.Client(self.base, self.base, {"app_key": self.APP, "app_secret": self.SECRET, "shop_cipher": self.st.shop["cipher"],
                                                      "access_token": self.AT, "refresh_token": self.RT})
        self.ids = {s["seller_sku"]: (p["id"], s["id"]) for p in self.st.products.values() for s in p["skus"]}

    def create(self, lines):
        skus = [s for s, q in lines.items() for _ in range(q)]   # one line per unit
        st, out = post(f"{self.base}/simulate/create", {"commerce_platform": "TIKTOK_SHOP", "skus": skus})
        return out["order"]["id"]

    def step(self, oid, what):
        st, out = post(f"{self.base}/simulate/{ {'payout': 'complete'}.get(what, what) }/{oid}")
        return st

    def poll(self):
        return self.m.collect(self.client, 2, 7, 50)

    def push(self, sku, qty, revision):
        pid, sid = self.ids.get(sku, ("1729999999999999999", "1"))
        try:
            data = self.client.call("POST", f"/product/202309/products/{pid}/inventory/update",
                                    body={"skus": [{"id": sid, "inventory": [{"quantity": qty}]}]})
            return data.get("errors") or []
        except self.m.TikTokError as e:
            return [{"code": e.code, "message": str(e)}]

    def stock(self, sku):
        pid, sid = self.ids[sku]
        s = next(x for x in self.st.products[pid]["skus"] if x["id"] == sid)
        return s["inventory"][0]["quantity"]

    @staticmethod
    def line_sku(li):
        return li["seller_sku"]

    @staticmethod
    def line_qty(li):
        return 1


class Lazada:
    name, lists_unpaid, skus = "lazada", True, ("TH-ORI", "TH-PDS")
    SECRET, APP, AT, RT = "test-dummy-lazada-suite", "100001", "dummy-lazada-access-suite", "dummy-lazada-refresh-suite"

    def start(self):
        import lazada_mock as m
        self.m = m
        self.mock = m.Mock(os.path.join(ROOT, "lazada", "fixtures"), self.APP, self.SECRET, self.AT, self.RT)
        self.srv, self.base = serve(m.handler(self.mock))
        self.client = m.Client(self.base, self.APP, self.SECRET, self.AT, self.RT)

    def create(self, lines):
        st, out = post(f"{self.base}/simulate/create", {"skus": [s for s, q in lines.items() for _ in range(q)]})
        return out["order"]["order_id"]

    def step(self, oid, what):
        if what == "ship":
            post(f"{self.base}/simulate/pack/{oid}")
        st, out = post(f"{self.base}/simulate/{ {'payout': 'release'}.get(what, what) }/{oid}")
        return st

    def poll(self):
        return self.m.collect(self.client, 2)

    def push(self, sku, qty, revision):
        c = self.mock.catalogue.get(sku, {"product_id": "1", "sku_id": "1"})
        return self.m.update_stock(self.client, c["product_id"], c["sku_id"], qty)

    def stock(self, sku):
        c = self.mock.catalogue[sku]
        return self.mock.stock[(c["product_id"], c["sku_id"])]

    @staticmethod
    def line_sku(li):
        return li["sku"]

    @staticmethod
    def line_qty(li):
        return 1


class Blibli:
    name, lists_unpaid, skus = "blibli", False, ("TH-ORI", "TH-PDS")
    CK, SK, CID = "test-dummy-blibli-suite", "test-dummy-blibli-seller-suite", "mta-api-contoh"

    def start(self):
        import blibli_mock as m
        self.m = m
        self.mock = m.Mock(os.path.join(ROOT, "blibli", "fixtures"), self.CID, self.CK, self.SK)
        self.srv, self.base = serve(m.handler(self.mock))
        self.client = m.Client(self.base, self.CID, self.CK, self.SK, self.mock.merchant, self.mock.channel_id, self.mock.username)

    def create(self, lines):
        st, out = post(f"{self.base}/simulate/create", {"skus": [s for s, q in lines.items() for _ in range(q)]})
        return out["order"]["orderNo"]

    def step(self, oid, what):
        if what == "pay":
            return 200   # Blibli lists an order to the seller only once it is paid (FP)
        if what == "ship":
            post(f"{self.base}/simulate/pack/{oid}")
        st, out = post(f"{self.base}/simulate/{ {'payout': 'settle'}.get(what, what) }/{oid}")
        return st

    def poll(self):
        return self.m.collect(self.client, 2)

    def push(self, sku, qty, revision):
        gdn = self.mock.catalogue.get(sku, {"gdnSku": "TOC-00000-00000-00000"})["gdnSku"]
        return self.m.update_stock(self.client, gdn, qty, revision)

    def stock(self, sku):
        return self.mock.stock[self.mock.catalogue[sku]["gdnSku"]]

    @staticmethod
    def line_sku(li):
        return li["merchantSku"]

    @staticmethod
    def line_qty(li):
        return li["quantity"]


ADAPTERS = {a.name: a for a in (Shopee, TikTokShop, Lazada, Blibli)}


# ---- the suite ------------------------------------------------------------------------------------------------------

def spec_checks(name):
    spec = yaml.safe_load(open(os.path.join(ROOT, name, "connector.rk")))
    trig = {t["name"]: t for t in spec.get("triggers") or []}
    for t, fields in (("order_changed", ORDER_FIELDS), ("order_settled", SETTLED_FIELDS)):
        got = set((trig.get(t) or {}).get("emit") or {})
        check(f"{name}: {t} emits exactly the contract's fields", got == fields, {"missing": fields - got, "extra": got - fields})
    acts = {a["name"]: a for a in spec.get("actions") or []}
    exp = {a["name"]: a for a in (spec.get("experimental") or {}).get("actions") or [] if isinstance(a, dict)}
    for a in ("get_tracking",):
        check(f"{name}: action {a}", a in acts)
    check(f"{name}: order reads (list_orders or get_order_detail)", "list_orders" in acts or "get_order_detail" in acts)
    check(f"{name}: settlement reads (list_settlements or get_settlement)", "list_settlements" in acts or "get_settlement" in acts)
    us = acts.get("update_stock") or exp.get("update_stock")
    check(f"{name}: update_stock (in actions, or experimental.actions until the kernel signs)", us is not None)
    if us:
        rev = next((f for f in us.get("input") or [] if f["name"] == "revision"), None)
        check(f"{name}: update_stock takes a required revision", bool(rev and rev.get("required")), rev)
        check(f"{name}: update_stock's idempotency key holds the revision", "input.revision" in str(us.get("idempotency")), us.get("idempotency"))
        check(f"{name}: update_stock outputs failures", "failures" in (us.get("output") or {}), us.get("output"))
    expect = json.load(open(os.path.join(ROOT, name, "fixtures", "expect.json")))
    pinned = [v for k, v in expect.items() if k.startswith("order_changed") and all(f in v for f in FLAGS)]
    check(f"{name}: expect.json pins every flag of a sold order", any(v["sold"] and not v["cancelled"] for v in pinned))
    check(f"{name}: expect.json pins every flag of a cancelled order", any(v["cancelled"] and not v["sold"] for v in pinned))
    check(f"{name}: expect.json pins every flag of an in-between order", any(not any(v[f] for f in FLAGS) for v in pinned))
    return spec, trig


def run(name):
    print(f"\n== {name}")
    spec, trig = spec_checks(name)
    emit_changed = set(trig["order_changed"]["emit"])
    emit_settled = set(trig["order_settled"]["emit"])
    null_settled = {k for k, v in trig["order_settled"]["emit"].items() if str(v).strip() == "null"}
    a = ADAPTERS[name]()
    a.start()
    now = int(time.time())
    seen = []

    def events_of(oid):
        evs = a.poll()
        seen.extend(evs)
        return ([e for f, e in evs if f == f"{name}_order_staged" and e["order_id"] == oid],
                [e for f, e in evs if f == f"{name}_order_settled" and e["order_id"] == oid])

    def flags(e):
        return {f: e[f] for f in FLAGS}

    sku_a, sku_b = a.skus
    oid = a.create({sku_a: 1, sku_b: 2})
    ch, _ = events_of(oid)
    if a.lists_unpaid:
        check(f"{name}: a new unpaid order shows no flag", len(ch) == 1 and not any(flags(ch[0]).values()), ch and flags(ch[0]))
        a.step(oid, "pay")
        ch, _ = events_of(oid)
    else:
        a.step(oid, "pay")
    check(f"{name}: a paid order is sold, nothing else", len(ch) == 1 and flags(ch[0]) == {"sold": True, "shipped": False, "completed": False, "cancelled": False},
          ch and flags(ch[0]))
    paid = ch[0] if ch else {}
    got = {}
    for li in paid.get("lines") or []:
        got[a.line_sku(li)] = got.get(a.line_sku(li), 0) + a.line_qty(li)
    check(f"{name}: the lines give the SKUs and quantities ordered", got == {sku_a: 1, sku_b: 2}, got)
    check(f"{name}: paid_at is set and in Unix seconds", isinstance(paid.get("paid_at"), int) and abs(paid["paid_at"] - now) < 86400, paid.get("paid_at"))
    a.step(oid, "ship")
    ch, _ = events_of(oid)
    check(f"{name}: a shipped order is sold and shipped", len(ch) == 1 and flags(ch[0]) == {"sold": True, "shipped": True, "completed": False, "cancelled": False},
          ch and flags(ch[0]))
    a.step(oid, "deliver")
    a.step(oid, "payout")
    ch, st = events_of(oid)
    check(f"{name}: a delivered and paid-out order is completed", len(ch) == 1 and flags(ch[0]) == {"sold": True, "shipped": True, "completed": True, "cancelled": False},
          ch and flags(ch[0]))
    check(f"{name}: its order_settled event comes", len(st) >= 1, st)
    for e in st:
        check(f"{name}: order_settled has exactly the emit keys of connector.rk", set(e) == emit_settled == SETTLED_FIELDS, set(e) ^ SETTLED_FIELDS)
        check(f"{name}: order_settled is in IDR for the order", e["currency"] == "IDR" and e["order_id"] == oid and e["channel"] == name, e)
        check(f"{name}: the fields connector.rk emits as null are null", all(e[k] is None for k in null_settled), {k: e[k] for k in null_settled})
        money = [e[k] for k in ("net", "commission_fee", "withheld_tax") if e[k] is not None]
        check(f"{name}: named money is a number or decimal text", all(isinstance(v, (int, float)) or (isinstance(v, str) and v.lstrip("-").replace(".", "", 1).isdigit()) for v in money), money)
        check(f"{name}: settled_at is null or Unix seconds", e["settled_at"] is None or (isinstance(e["settled_at"], int) and abs(e["settled_at"] - now) < 86400 * 2), e["settled_at"])
        check(f"{name}: income is the vendor's own record", e["income"] not in (None, {}, []), e["income"])

    oid2 = a.create({sku_a: 1})
    a.step(oid2, "pay")
    a.step(oid2, "cancel")
    ch2, st2 = events_of(oid2)
    check(f"{name}: an order cancelled before shipping is cancelled, not sold",
          len(ch2) == 1 and flags(ch2[0]) == {"sold": False, "shipped": False, "completed": False, "cancelled": True}, ch2 and flags(ch2[0]))
    check(f"{name}: a cancelled order has no settlement", not st2, st2)

    for flow, e in seen:
        if flow.endswith("_order_staged"):
            check(f"{name}: order_changed {e['order_id']} has exactly the emit keys of connector.rk", set(e) == emit_changed == ORDER_FIELDS, set(e) ^ ORDER_FIELDS)
            check(f"{name}: order_changed {e['order_id']}: channel, IDR, Unix seconds",
                  e["channel"] == name and e["currency"] == "IDR" and isinstance(e["created_at"], int) and isinstance(e["updated_at"], int)
                  and e["created_at"] <= e["updated_at"] and abs(e["updated_at"] - now) < 86400 * 2, e)
        else:
            check(f"{name}: settled events go to {name}_order_settled", flow == f"{name}_order_settled", flow)
    check(f"{name}: no event carries buyer data", not (set(k for _, e in seen for k in keys(e)) & BUYER),
          set(k for _, e in seen for k in keys(e)) & BUYER)

    mine = lambda evs: sorted(json.dumps(e, sort_keys=True) for _, e in evs if e["order_id"] in (oid, oid2))  # noqa: E731
    first, second = mine(a.poll()), mine(a.poll())
    check(f"{name}: the same poll twice gives the same events", first == second and len(first) >= 3, (len(first), len(second)))

    rev = str(int(time.time() * 1000))
    f1 = a.push(sku_a, 7, rev)
    s1 = a.stock(sku_a)
    f2 = a.push(sku_a, 3, str(int(rev) + 1))
    s2 = a.stock(sku_a)
    check(f"{name}: update_stock sets an absolute quantity (7, then 3)", f1 == [] and f2 == [] and (s1, s2) == (7, 3), (f1, f2, s1, s2))
    bad = a.push("NO-SUCH-SKU", 5, str(int(rev) + 2))
    check(f"{name}: an unknown product comes back in failures", isinstance(bad, list) and len(bad) >= 1, bad)
    a.srv.shutdown()


def main():
    names = sys.argv[1:] or list(ADAPTERS)
    for n in names:
        if n not in ADAPTERS:
            sys.exit(f"unknown marketplace {n}: {', '.join(ADAPTERS)}")
        run(n)
    print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
