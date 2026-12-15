#!/usr/bin/env python3
"""A local stand-in for Mekari Jurnal's API behind the Mekari gateway (connector `jurnal`), for demos and tests without
a Mekari HMAC credential: it keeps a chart of accounts, contacts, products and journal entries in memory and answers the
journal entry list, the general ledger and the trial balance from them, so an export can be re-imported and its trial
balance compared with Rangka's.

    JURNAL_MOCK_CLIENT_SECRET=test-dummy-jurnal-secret python3 jurnal/mock/jurnal_mock.py serve --port 8941 \
        [--client-id demo-jurnal-client]

Dummy keys only: the secret comes from JURNAL_MOCK_CLIENT_SECRET (not argv, which `ps` shows) and must say it is a dummy
(a part "dummy" or "test" between - _ or .). The mock listens on 127.0.0.1 only and never prints the secret.

Every call under /public/jurnal/api/v1/ is checked as Mekari's HMAC page states it (mekari-engineering/devcenter-kb,
docs/hmac-authentication/index.md), in this order: an Authorization header `hmac username="<id>", algorithm="hmac-sha256",
headers="date request-line", signature="<s>"` (401), the known username (401), a Date header in RFC 7231 form within
300 seconds of the mock's clock (401), s = base64(HMAC-SHA256(secret, "date: <Date>\\n<METHOD> <path?query> HTTP/1.1"))
(401), and on a call with a body a Digest header `SHA-256=<base64(SHA-256(body))>` (401 when missing or wrong; a call
without a body may send the digest of nothing, as the kernel does). Errors use {"error_full_messages": [...]} with 401,
404 or 422.

- GET  /accounts                     the chart of accounts
- POST /accounts                     {account: {name, number, category_name, description}}; number and name unique,
                                     category_name one of CATEGORIES
- POST /customers, /vendors          {customer|vendor: {display_name, custom_id, email, phone, tax_no, billing_address}};
                                     custom_id unique per kind
- POST /products                     {product: {name, product_code, unit_name, sell_price_per_unit, ...}}; code unique
- POST /journal_entries              {journal_entry: {transaction_date dd/mm/yyyy, transaction_no, memo,
                                     transaction_account_lines_attributes: [{account_name, debit, credit, description}]}}:
                                     every account known, whole rupiah (an integer or a string of digits), one side per
                                     line, debit total = credit total, transaction_no unique
- GET  /journal_entries?page&page_size, GET /journal_entries/<id>
- GET  /general_ledger?start_date&end_date[&account_id], GET /trial_balance?start_date&end_date (dd/mm/yyyy): per
       account the balance before start_date (opening_balance), the debit and credit totals inside the period and the
       balance at end_date (ending_balance = opening + debit - credit), money as strings of whole rupiah. Jurnal's own
       report layout was not readable (jurnal/README.md); this is the layout the mock and its users agree on.
- GET  /calls                        every request (Authorization masked), for tests

render() builds an action's request from jurnal/connector.rk the way the kernel does (placeholders, auth.sign with
Mekari's HMAC lines and headers), so a test sends exactly what the kernel would. Synthetic data only. Stdlib only
(PyYAML for render()).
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
import time
import urllib.parse
from datetime import date, datetime
from email.utils import formatdate, parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "/public/jurnal/api/v1"
SKEW = 300
CATEGORIES = ("Kas & Bank", "Akun Piutang", "Persediaan", "Aktiva Lancar Lainnya", "Aktiva Tetap", "Depresiasi & Amortisasi",
              "Aktiva Lainnya", "Akun Hutang", "Kewajiban Lancar Lainnya", "Kewajiban Jangka Panjang", "Ekuitas", "Pendapatan",
              "Harga Pokok Penjualan", "Beban", "Pendapatan Lainnya", "Beban Lainnya")
AUTH_RE = re.compile(r'^hmac username="([^"]*)", algorithm="hmac-sha256", headers="date request-line", signature="([^"]*)"$')


# ---- signing (pure, used by the tests) ------------------------------------------------------------------------------

def signing_string(date_header: str, method: str, target: str) -> str:
    """Mekari's string to sign: the Date line and the request line, joined by a newline."""
    return f"date: {date_header}\n{method} {target} HTTP/1.1"


def signature(secret: str, date_header: str, method: str, target: str) -> str:
    return base64.b64encode(hmac.new(secret.encode(), signing_string(date_header, method, target).encode(), hashlib.sha256).digest()).decode()


def digest(body: bytes) -> str:
    return "SHA-256=" + base64.b64encode(hashlib.sha256(body or b"").digest()).decode()


def dummy_key(secret: str) -> bool:
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret or "", re.IGNORECASE))


def rupiah(v) -> int | None:
    """Whole rupiah from an integer or a string of digits; None for anything else (a fraction, a negative, text)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v if v >= 0 else None
    if isinstance(v, str) and re.fullmatch(r"\d{1,15}", v.strip()):
        return int(v.strip())
    return None


def parse_day(s: str) -> date | None:
    try:
        return datetime.strptime(s or "", "%d/%m/%Y").date()
    except ValueError:
        return None


class JurnalError(Exception):
    def __init__(self, status: int, *messages: str):
        super().__init__("; ".join(messages))
        self.status, self.messages = status, list(messages)


# ---- the mock -------------------------------------------------------------------------------------------------------

class Mock:
    def __init__(self, client_id: str, client_secret: str, clock=None):
        self.client_id, self.client_secret = client_id, client_secret
        self.clock = clock or time.time
        self.lock = threading.RLock()
        self.accounts: list[dict] = []
        self.contacts: dict[str, list[dict]] = {"customer": [], "vendor": []}
        self.products: list[dict] = []
        self.entries: list[dict] = []
        self.calls: list[dict] = []
        self.seq = 100

    def next_id(self) -> int:
        self.seq += 1
        return self.seq

    def check_auth(self, method: str, target: str, headers, body: bytes):
        m = AUTH_RE.match(headers.get("Authorization") or "")
        if not m:
            raise JurnalError(401, "HMAC signature cannot be verified: missing or malformed Authorization header")
        user, sig = m.groups()
        if user != self.client_id:
            raise JurnalError(401, "HMAC signature cannot be verified: unknown username")
        dh = headers.get("Date") or ""
        try:
            when = parsedate_to_datetime(dh).timestamp()
        except (TypeError, ValueError, IndexError):
            raise JurnalError(401, "HMAC signature cannot be verified: Date header is not an RFC 7231 date")
        if abs(self.clock() - when) > SKEW:
            raise JurnalError(401, "HMAC signature cannot be verified: Date header is more than 300 seconds off")
        if not hmac.compare_digest(sig, signature(self.client_secret, dh, method, target)):
            raise JurnalError(401, "HMAC signature does not match")
        dg = headers.get("Digest")
        if body:
            if dg != digest(body):
                raise JurnalError(401, "Digest header missing or does not match the body")
        elif dg is not None and dg != digest(b""):
            raise JurnalError(401, "Digest header does not match the empty body")

    # -- writes

    def account_by_name(self, name: str) -> dict | None:
        return next((a for a in self.accounts if a["name"] == name), None)

    def create_account(self, body: dict) -> dict:
        a = body.get("account") if isinstance(body, dict) else None
        if not isinstance(a, dict) or not a.get("name") or not a.get("number"):
            raise JurnalError(422, "account name and number are required")
        if a.get("category_name") not in CATEGORIES:
            raise JurnalError(422, f"category_name {a.get('category_name')!r} is not a Jurnal category")
        if any(x["number"] == a["number"] for x in self.accounts):
            raise JurnalError(422, f"Number {a['number']} has already been taken")
        if self.account_by_name(a["name"]):
            raise JurnalError(422, f"Name {a['name']} has already been taken")
        rec = {"id": self.next_id(), "name": a["name"], "number": a["number"], "category": a["category_name"],
               "description": a.get("description") or "", "balance": "0"}
        self.accounts.append(rec)
        return {"account": rec}

    def create_contact(self, kind: str, body: dict) -> dict:
        c = body.get(kind) if isinstance(body, dict) else None
        if not isinstance(c, dict) or not c.get("display_name"):
            raise JurnalError(422, "display_name is required")
        if c.get("custom_id") and any(x["custom_id"] == c["custom_id"] for x in self.contacts[kind]):
            raise JurnalError(422, f"Custom id {c['custom_id']} has already been taken")
        rec = {"id": self.next_id(), "display_name": c["display_name"], "custom_id": c.get("custom_id") or "",
               "email": c.get("email") or "", "phone": c.get("phone") or "", "tax_no": c.get("tax_no") or "",
               "billing_address": c.get("billing_address") or "", "is_customer": kind == "customer", "is_vendor": kind == "vendor"}
        self.contacts[kind].append(rec)
        return {kind: rec}

    def create_product(self, body: dict) -> dict:
        p = body.get("product") if isinstance(body, dict) else None
        if not isinstance(p, dict) or not p.get("name") or not p.get("product_code"):
            raise JurnalError(422, "product name and product_code are required")
        if any(x["product_code"] == p["product_code"] for x in self.products):
            raise JurnalError(422, f"Product code {p['product_code']} has already been taken")
        price = p.get("sell_price_per_unit")
        if price not in (None, "") and rupiah(price) is None:
            raise JurnalError(422, "sell_price_per_unit must be whole rupiah")
        rec = {"id": self.next_id(), "name": p["name"], "product_code": p["product_code"], "unit_name": p.get("unit_name") or "",
               "sell_price_per_unit": str(rupiah(price) or 0)}
        self.products.append(rec)
        return {"product": rec}

    def create_entry(self, body: dict) -> dict:
        j = body.get("journal_entry") if isinstance(body, dict) else None
        if not isinstance(j, dict):
            raise JurnalError(422, "journal_entry is required")
        day = parse_day(j.get("transaction_date"))
        if not day:
            raise JurnalError(422, "transaction_date must be dd/mm/yyyy")
        no = j.get("transaction_no") or ""
        if not no:
            raise JurnalError(422, "transaction_no is required")
        if any(e["transaction_no"] == no for e in self.entries):
            raise JurnalError(422, f"Transaction no {no} has already been taken")
        lines = j.get("transaction_account_lines_attributes")
        if not isinstance(lines, list) or len(lines) < 2:
            raise JurnalError(422, "a journal entry needs at least two lines")
        out, errs = [], []
        for n, ln in enumerate(lines, 1):
            acc = self.account_by_name((ln or {}).get("account_name") or "")
            d, c = rupiah(ln.get("debit", 0) or 0), rupiah(ln.get("credit", 0) or 0)
            if not acc:
                errs.append(f"line {n}: account {ln.get('account_name')!r} not found")
            elif d is None or c is None:
                errs.append(f"line {n}: debit and credit must be whole rupiah")
            elif (d > 0) == (c > 0):
                errs.append(f"line {n}: exactly one of debit and credit must be above 0")
            else:
                out.append({"account": {"id": acc["id"], "name": acc["name"], "number": acc["number"]}, "debit": d, "credit": c,
                            "description": ln.get("description") or ""})
        if errs:
            raise JurnalError(422, *errs)
        td, tc = sum(x["debit"] for x in out), sum(x["credit"] for x in out)
        if td != tc:
            raise JurnalError(422, f"total debit {td} must equal total credit {tc}")
        rec = {"id": self.next_id(), "transaction_no": no, "transaction_date": day.strftime("%d/%m/%Y"), "memo": j.get("memo") or "",
               "total_debit": td, "total_credit": tc, "transaction_account_lines": out, "_day": day}
        self.entries.append(rec)
        return {"journal_entry": public_entry(rec)}

    # -- reads

    def trial_balance(self, q: dict) -> dict:
        start, end = parse_day(q.get("start_date", "")), parse_day(q.get("end_date", ""))
        if not start or not end or end < start:
            raise JurnalError(422, "start_date and end_date are required (dd/mm/yyyy), start before end")
        rows = []
        for a in self.accounts:
            op = dr = cr = 0
            for e in self.entries:
                if e["_day"] > end:
                    continue
                for ln in e["transaction_account_lines"]:
                    if ln["account"]["id"] != a["id"]:
                        continue
                    if e["_day"] < start:
                        op += ln["debit"] - ln["credit"]
                    else:
                        dr += ln["debit"]
                        cr += ln["credit"]
            if op or dr or cr:
                rows.append({"account_id": a["id"], "account_number": a["number"], "account_name": a["name"],
                             "opening_balance": str(op), "debit": str(dr), "credit": str(cr), "ending_balance": str(op + dr - cr)})
        return {"trial_balance": {"start_date": q["start_date"], "end_date": q["end_date"], "accounts": rows,
                                  "total_debit": str(sum(int(r["debit"]) for r in rows)),
                                  "total_credit": str(sum(int(r["credit"]) for r in rows))}}

    def general_ledger(self, q: dict) -> dict:
        start, end = parse_day(q.get("start_date", "")), parse_day(q.get("end_date", ""))
        if not start or not end or end < start:
            raise JurnalError(422, "start_date and end_date are required (dd/mm/yyyy), start before end")
        only = q.get("account_id")
        out = []
        for a in self.accounts:
            if only and str(a["id"]) != str(only):
                continue
            op, tx = 0, []
            for e in sorted(self.entries, key=lambda e: (e["_day"], e["id"])):
                for ln in e["transaction_account_lines"]:
                    if ln["account"]["id"] != a["id"] or e["_day"] > end:
                        continue
                    if e["_day"] < start:
                        op += ln["debit"] - ln["credit"]
                    else:
                        tx.append({"date": e["transaction_date"], "transaction_no": e["transaction_no"], "debit": str(ln["debit"]),
                                   "credit": str(ln["credit"])})
            if op or tx:
                end_bal = op + sum(int(t["debit"]) - int(t["credit"]) for t in tx)
                out.append({"account_number": a["number"], "account_name": a["name"], "opening_balance": str(op),
                            "transactions": tx, "ending_balance": str(end_bal)})
        return {"general_ledger": {"start_date": q["start_date"], "end_date": q["end_date"], "accounts": out}}

    def list_entries(self, q: dict) -> dict:
        try:
            page, size = max(1, int(q.get("page") or 1)), min(1000, max(1, int(q.get("page_size") or 100)))
        except ValueError:
            raise JurnalError(422, "page and page_size must be numbers")
        rows = [public_entry(e) for e in self.entries]
        pages = max(1, -(-len(rows) // size))
        return {"journal_entries": rows[(page - 1) * size: page * size], "total_count": len(rows), "current_page": page,
                "total_pages": pages}

    def route(self, method: str, path: str, q: dict, body: dict):
        sub = path[len(PREFIX):]
        with self.lock:
            if method == "GET" and sub == "/accounts":
                return {"accounts": list(self.accounts)}
            if method == "POST" and sub == "/accounts":
                return self.create_account(body)
            if method == "POST" and sub in ("/customers", "/vendors"):
                return self.create_contact(sub[1:-1], body)
            if method == "POST" and sub == "/products":
                return self.create_product(body)
            if method == "POST" and sub == "/journal_entries":
                return self.create_entry(body)
            if method == "GET" and sub == "/journal_entries":
                return self.list_entries(q)
            m = re.fullmatch(r"/journal_entries/(\d+)", sub)
            if method == "GET" and m:
                e = next((x for x in self.entries if x["id"] == int(m.group(1))), None)
                if not e:
                    raise JurnalError(404, "journal entry not found")
                return {"journal_entry": public_entry(e)}
            if method == "GET" and sub == "/trial_balance":
                return self.trial_balance(q)
            if method == "GET" and sub == "/general_ledger":
                return self.general_ledger(q)
        raise JurnalError(404, f"no route {method} {sub}")


def public_entry(e: dict) -> dict:
    out = {k: v for k, v in e.items() if not k.startswith("_")}
    out["total_debit"], out["total_credit"] = str(e["total_debit"]), str(e["total_credit"])
    out["transaction_account_lines"] = [dict(ln, debit=str(ln["debit"]), credit=str(ln["credit"])) for ln in e["transaction_account_lines"]]
    return out


def handler(mock: Mock):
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

        def handle_any(self, method: str):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
            with mock.lock:
                mock.calls.append({"method": method, "path": u.path, "query": q, "authorization": "REDACTED" if self.headers.get("Authorization") else "",
                                   "body": raw.decode(errors="replace")[:2000]})
            if method == "GET" and u.path == "/calls":
                return self.send(200, {"calls": mock.calls})
            if not u.path.startswith(PREFIX + "/"):
                return self.send(404, {"error_full_messages": ["not found"]})
            try:
                mock.check_auth(method, self.path, self.headers, raw)
                body = json.loads(raw) if raw else {}
                return self.send(201 if method == "POST" else 200, mock.route(method, u.path, q, body))
            except JurnalError as e:
                return self.send(e.status, {"error_full_messages": e.messages})
            except ValueError:
                return self.send(422, {"error_full_messages": ["body is not JSON"]})

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

    return H


# ---- the kernel's request, from connector.rk ------------------------------------------------------------------------

def render(spec: dict, action: str, inp: dict, client_id: str, client_secret: str, base: str, now: float | None = None):
    """(method, url, headers, body bytes) of `action` as the kernel sends it: {input.x}/{auth.x}/{env.api_host}
    placeholders (a string that is exactly one placeholder keeps its value's type; an empty optional one drops the key or
    query parameter; required inputs must be present, defaults fill the rest), then auth.sign: the Date and Digest
    headers and the composed Authorization over the signed lines. base replaces https://{env.api_host} (the mock)."""
    act = next(a for a in spec["actions"] if a["name"] == action)
    vals = {}
    for f in act.get("input") or []:
        if f["name"] in inp and inp[f["name"]] not in (None, ""):
            vals["input." + f["name"]] = inp[f["name"]]
        elif f.get("required"):
            raise KeyError(f"{action}: input {f['name']} is required")
        elif "default" in f:
            d = str(f["default"])
            vals["input." + f["name"]] = d.strip("'") if d.startswith("'") else d
    vals["auth.client_id"] = client_id
    host = urllib.parse.urlsplit(base).netloc
    vals["env.api_host"] = host
    drop = object()

    def sub(v):
        if isinstance(v, dict):
            return {k: x for k, x in ((k, sub(x)) for k, x in v.items()) if x is not drop}
        if isinstance(v, list):
            return [x for x in (sub(x) for x in v) if x is not drop]
        if isinstance(v, str):
            one = re.fullmatch(r"\{([a-z_]+\.[a-z_]+)\}", v)
            if one:
                return vals.get(one.group(1), drop)
            def one_value(m):
                x = str(vals.get(m.group(1), ""))
                # a value inside a URL path is escaped, the host is not
                return urllib.parse.quote(x, safe="") if v.startswith("https://") and m.group(1).startswith("input.") else x
            return re.sub(r"\{([a-z_]+\.[a-z_]+)\}", one_value, v)
        return v

    req = act["request"]
    url = sub(req["url"]).replace("https://" + host, base.rstrip("/"), 1)
    query = sub(req.get("query") or {})
    query = {k: ("true" if v is True else "false" if v is False else str(v)) for k, v in query.items()}
    if query:
        url += "?" + urllib.parse.urlencode(sorted(query.items()))
    body = b""
    if "body" in req:
        b = sub(req["body"])
        body = json.dumps(b, separators=(",", ":"), ensure_ascii=False).encode()
    headers = {k: str(v) for k, v in (sub(req.get("headers") or {})).items()}
    sign = spec["auth"]["sign"]
    dh = formatdate(now if now is not None else time.time(), usegmt=True)
    target = urllib.parse.urlsplit(url)
    target = target.path + ("?" + target.query if target.query else "")
    line_vals = {"request.date_rfc7231": dh, "request.method": req["method"], "request.target_query": target,
                 "request.http_version": "HTTP/1.1", "request.digest": base64.b64encode(hashlib.sha256(body).digest()).decode(),
                 "auth.client_id": client_id}
    fill = lambda t: re.sub(r"\{([a-z_]+\.[a-z_0-9]+)\}", lambda m: line_vals[m.group(1)], t)  # noqa: E731
    canon = "\n".join(fill(t) for t in sign["lines"])
    sig = base64.b64encode(hmac.new(client_secret.encode(), canon.encode(), hashlib.sha256).digest()).decode()
    for k, t in (sign.get("headers") or {}).items():
        headers[k] = fill(t)
    headers[sign["header"]] = fill(sign["value"].replace("{signature}", sig))
    return req["method"], url, headers, body


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8941)
    s.add_argument("--client-id", default="demo-jurnal-client")
    a = ap.parse_args(argv)
    secret = os.environ.get("JURNAL_MOCK_CLIENT_SECRET", "")
    if not dummy_key(secret):
        ap.error("set JURNAL_MOCK_CLIENT_SECRET to a dummy secret (a part dummy or test, e.g. test-dummy-jurnal-secret)")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(Mock(a.client_id, secret)))
    print(f"jurnal mock: http://127.0.0.1:{srv.server_address[1]} (client {a.client_id})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
