#!/usr/bin/env python3
"""Check jurnal/mock/jurnal_mock.py against the connector's own manifest: Mekari's HMAC (the string to sign, the
Authorization layout, the Date window, the body Digest), every write built from jurnal/connector.rk by render() and
accepted, the refusals a bookkeeper would hit (unknown account, unbalanced entry, fraction of a rupiah, a number taken
twice), and a small month exported and read back: the trial balance from get_trial_balance equals the one worked out
here line by line, opening balance included. Needs PyYAML (as tests/check_fixtures.py does); no network beyond
127.0.0.1.

    python3 tests/check_jurnal_mock.py
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from email.utils import formatdate
from http.server import ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "jurnal", "mock"))
import jurnal_mock as m  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "jurnal", "connector.rk")))
CID, SECRET = "demo-jurnal-check", "test-dummy-jurnal-check"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def send(method, url, headers, body):
    req = urllib.request.Request(url, data=body or None, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    # 1. Mekari's formula, from its HMAC page: base64(HMAC-SHA256(secret, "date: <Date>\n<METHOD> <target> HTTP/1.1"))
    dh = "Tue, 24 Aug 2021 02:18:19 GMT"
    want = base64.b64encode(hmac.new(b"s-test", b"date: Tue, 24 Aug 2021 02:18:19 GMT\nPOST /foo/bar?hello=world HTTP/1.1", hashlib.sha256).digest()).decode()
    check("signature = base64 HMAC-SHA256 over the date line and the request line", m.signature("s-test", dh, "POST", "/foo/bar?hello=world") == want)
    check("Digest of Mekari's example body is Mekari's example value",
          m.digest(b'{"hello": "world"}') == "SHA-256=X48E9qOokqqrvdts8nOJRJN3OWDUoyWxBf7kbu9DBPE=", m.digest(b'{"hello": "world"}'))
    sign = SPEC["auth"]["sign"]
    check("the manifest signs the same lines", sign["lines"] == ["date: {request.date_rfc7231}", "{request.method} {request.target_query} {request.http_version}"], sign["lines"])
    check("the manifest's Authorization is Mekari's layout",
          sign["value"] == 'hmac username="{auth.client_id}", algorithm="hmac-sha256", headers="date request-line", signature="{signature}"')
    check("the manifest sends Date and Digest", sign["headers"] == {"Date": "{request.date_rfc7231}", "Digest": "SHA-256={request.digest}"})
    check("hosts are Mekari's gateway, production and sandbox", SPEC["hosts"] == ["api.mekari.com", "sandbox-api.mekari.com"])
    for a in SPEC["actions"]:
        check(f"{a['name']}: https to the gateway's Jurnal path", a["request"]["url"].startswith("https://{env.api_host}/public/jurnal/api/v1/"))
        if a["request"]["method"] == "POST":
            check(f"{a['name']}: a write has an idempotency key", bool(a.get("idempotency")))

    clock = Clock(1_795_000_000)
    mock = m.Mock(CID, SECRET, clock=clock)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), m.handler(mock))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def call(action, inp, secret=SECRET, cid=CID, now=None, tamper=None):
        method, url, headers, body = m.render(SPEC, action, inp, cid, secret, base, now=clock.t if now is None else now)
        if tamper:
            headers, body = tamper(headers, body)
        return send(method, url, headers, body)

    # 2. auth refusals
    st, out = call("list_accounts", {})
    check("a signed call answers", st == 200 and out == {"accounts": []}, (st, out))
    st, out = call("list_accounts", {}, secret="test-dummy-other")
    check("a wrong secret is 401", st == 401 and "does not match" in out["error_full_messages"][0], (st, out))
    st, out = call("list_accounts", {}, cid="demo-someone-else")
    check("an unknown username is 401", st == 401, (st, out))
    st, out = call("list_accounts", {}, now=clock.t - 301)
    check("a Date 301 seconds old is 401", st == 401 and "300 seconds" in out["error_full_messages"][0], (st, out))
    st, out = call("create_account", {"number": "1-1100", "name": "1-1100 Kas", "category_name": "Kas & Bank"},
                   tamper=lambda h, b: (h, b.replace(b"Kas", b"Kaz")))
    check("a body changed after signing fails the Digest", st == 401 and "Digest" in out["error_full_messages"][0], (st, out))
    st, out = call("create_account", {"number": "1-1100", "name": "1-1100 Kas", "category_name": "Kas & Bank"},
                   tamper=lambda h, b: ({k: v for k, v in h.items() if k != "Digest"}, b))
    check("a body without a Digest is 401", st == 401, (st, out))
    st, out = send("GET", base + "/public/jurnal/api/v1/accounts", {}, b"")
    check("no Authorization is 401", st == 401, (st, out))

    # 3. chart of accounts, contacts, products
    chart = [("1-1100", "1-1100 Kas", "Kas & Bank"), ("1-1300", "1-1300 Piutang usaha", "Akun Piutang"),
             ("2-1200", "2-1200 PPN keluaran", "Kewajiban Lancar Lainnya"), ("3-1900", "3-1900 Ekuitas saldo awal", "Ekuitas"),
             ("4-1100", "4-1100 Pendapatan usaha", "Pendapatan"), ("6-1400", "6-1400 Beban sewa", "Beban")]
    for no, name, cat in chart:
        st, out = call("create_account", {"number": no, "name": name, "category_name": cat})
        check(f"create_account {no}", st == 201 and out["account"]["number"] == no, (st, out))
    check("create_account outputs are in the answer", out["account"]["id"] and out["account"]["name"] == chart[-1][1])
    st, out = call("create_account", {"number": "1-1100", "name": "Kas lagi", "category_name": "Kas & Bank"})
    check("an account number taken twice is 422", st == 422, (st, out))
    st, out = call("create_account", {"number": "9-9999", "name": "Lain", "category_name": "Bukan kategori"})
    check("a category Jurnal does not have is 422", st == 422, (st, out))
    st, out = call("create_customer", {"display_name": "Warung Contoh", "custom_id": "CUST-0001", "phone": "081200000001"})
    check("create_customer", st == 201 and out["customer"]["custom_id"] == "CUST-0001" and out["customer"]["is_customer"], (st, out))
    st, out = call("create_vendor", {"display_name": "PT Pemasok Contoh", "custom_id": "SUP-0001"})
    check("create_vendor", st == 201 and out["vendor"]["is_vendor"], (st, out))
    st, out = call("create_product", {"name": "Beras Contoh 5 kg", "product_code": "BRG-0001", "sell_price": 75000, "unit_name": "Karung"})
    check("create_product with a whole-rupiah price", st == 201 and out["product"]["sell_price_per_unit"] == "75000", (st, out))
    st, out = call("create_product", {"name": "Beras lagi", "product_code": "BRG-0001"})
    check("a product code taken twice is 422", st == 422, (st, out))

    # 4. journal entries
    def entry(no, day, lines, memo=""):
        return call("create_journal_entry", {"number": no, "date": day, "memo": memo,
                                             "lines": [{"account_name": a, "debit": d, "credit": c, "description": memo} for a, d, c in lines]})

    opening = [("1-1100 Kas", 5_000_000, 0), ("3-1900 Ekuitas saldo awal", 0, 5_000_000)]
    st, out = entry("RK-2026-10-SALDO", "31/10/2026", opening, "Saldo awal")
    check("the opening entry before the month is accepted", st == 201 and out["journal_entry"]["total_debit"] == "5000000", (st, out))
    month = [("RK-1", "03/11/2026", [("1-1300 Piutang usaha", 1_110_000, 0), ("4-1100 Pendapatan usaha", 0, 1_000_000), ("2-1200 PPN keluaran", 0, 110_000)]),
             ("RK-2", "10/11/2026", [("1-1100 Kas", 1_110_000, 0), ("1-1300 Piutang usaha", 0, 1_110_000)]),
             ("RK-3", "25/11/2026", [("6-1400 Beban sewa", "2500000", 0), ("1-1100 Kas", 0, "2500000")]),
             ("RK-3R", "25/11/2026", [("1-1100 Kas", 400_000, 0), ("6-1400 Beban sewa", 0, 400_000)])]
    for no, day, lines in month:
        st, out = entry(no, day, lines)
        check(f"entry {no} is accepted (numbers or strings of digits)", st == 201 and out["journal_entry"]["transaction_no"] == no, (st, out))
    st, out = entry("RK-4", "01/12/2026", [("1-1100 Kas", 1, 0), ("4-1100 Pendapatan usaha", 0, 1)])
    check("an entry after the month is accepted", st == 201)
    for name, args in {"an unbalanced entry": ("RK-X1", "05/11/2026", [("1-1100 Kas", 100, 0), ("4-1100 Pendapatan usaha", 0, 99)]),
                       "an unknown account": ("RK-X2", "05/11/2026", [("1-1999 Tidak ada", 100, 0), ("4-1100 Pendapatan usaha", 0, 100)]),
                       "a fraction of a rupiah": ("RK-X3", "05/11/2026", [("1-1100 Kas", "100.5", 0), ("4-1100 Pendapatan usaha", 0, "100.5")]),
                       "both sides on one line": ("RK-X4", "05/11/2026", [("1-1100 Kas", 100, 100), ("4-1100 Pendapatan usaha", 0, 0)]),
                       "a date not dd/mm/yyyy": ("RK-X5", "2026-11-05", [("1-1100 Kas", 100, 0), ("4-1100 Pendapatan usaha", 0, 100)]),
                       "a number taken twice": ("RK-1", "05/11/2026", [("1-1100 Kas", 100, 0), ("4-1100 Pendapatan usaha", 0, 100)])}.items():
        st, out = entry(*args)
        check(f"{name} is 422", st == 422 and out.get("error_full_messages"), (st, out))
    st, out = call("list_journal_entries", {"page": 1, "page_size": 2})
    check("list_journal_entries pages", st == 200 and len(out["journal_entries"]) == 2 and out["total_count"] == 6 and out["total_pages"] == 3, (st, out))
    first = out["journal_entries"][0]["id"]
    st, out = call("get_journal_entry", {"id": first})
    check("get_journal_entry reads one back", st == 200 and out["journal_entry"]["transaction_no"] == "RK-2026-10-SALDO", (st, out))

    # 5. the month's trial balance, worked out here
    exp = {}
    for no, day, lines in [("S", "31/10/2026", opening)] + month:
        for a, d, c in lines:
            r = exp.setdefault(a, [0, 0, 0])
            if day.endswith("10/2026"):
                r[0] += int(d) - int(c)
            else:
                r[1] += int(d)
                r[2] += int(c)
    st, out = call("get_trial_balance", {"start_date": "01/11/2026", "end_date": "30/11/2026"})
    tb = out.get("trial_balance") or {}
    got = {r["account_name"]: [int(r["opening_balance"]), int(r["debit"]), int(r["credit"])] for r in tb.get("accounts", [])}
    check("trial balance of November equals the lines: opening, debit, credit per account", st == 200 and got == exp, (got, exp))
    check("ending = opening + debit - credit on every row",
          all(int(r["ending_balance"]) == int(r["opening_balance"]) + int(r["debit"]) - int(r["credit"]) for r in tb.get("accounts", [])))
    check("total debit = total credit", tb.get("total_debit") == tb.get("total_credit") == str(sum(v[1] for v in exp.values())), tb)
    st, out = call("get_general_ledger", {"start_date": "01/11/2026", "end_date": "30/11/2026"})
    kas = next((a for a in out["general_ledger"]["accounts"] if a["account_number"] == "1-1100"), {})
    check("general ledger of Kas: opening 5.000.000, three lines, ending 4.010.000",
          kas.get("opening_balance") == "5000000" and len(kas.get("transactions", [])) == 3 and kas.get("ending_balance") == "4010000", kas)
    st, out = call("get_trial_balance", {"start_date": "30/11/2026", "end_date": "01/11/2026"})
    check("a period that ends before it starts is 422", st == 422, (st, out))

    # 6. /calls never shows the Authorization; dummy keys only
    st, out = send("GET", base + "/calls", {}, b"")
    check("/calls masks Authorization", SECRET not in json.dumps(out) and all(c["authorization"] in ("", "REDACTED") for c in out["calls"]))
    check("a secret that does not say it is a dummy is refused", not m.dummy_key("s3cr3t-real") and m.dummy_key(SECRET))
    check("formatdate gives an RFC 7231 Date", formatdate(0, usegmt=True) == "Thu, 01 Jan 1970 00:00:00 GMT")
    srv.shutdown()
    print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
