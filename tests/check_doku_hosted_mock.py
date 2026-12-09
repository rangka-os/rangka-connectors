#!/usr/bin/env python3
"""Check doku_hosted/mock/doku_hosted_mock.py against the connector's own manifest: create_payment and get_payment are
built and signed from connector.rk (url, body, defaults, auth.sign) the way the kernel does, DOKU's side accepts them
with the brand's key only (another brand's key, or no Digest line where one belongs, is refused), the outputs are in
the answers, and every entry the host side posts verifies with the manifest's signature rule and carries every field
entry_posted emits, with the contract's signs. Needs PyYAML (as tests/check_fixtures.py does); no network beyond
127.0.0.1.

    python3 tests/check_doku_hosted_mock.py
"""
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "doku_hosted", "mock"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import doku_hosted_mock as m  # noqa: E402
from check_fixtures import PATH, MISSING, evaluate, resolve  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "doku_hosted", "connector.rk")))
DOKU = yaml.safe_load(open(os.path.join(ROOT, "doku", "connector.rk")))
BRAND, KEY = "BRN-0001-CONTOH", "SK-test-dummy-0002"
OTHER_BRAND, OTHER_KEY = "BRN-0002-LAIN", "SK-test-dummy-lain"
HOOK_KEY = "dummy-hook-check"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        fails.append(name)


got, refused = [], []


def verify(headers, raw):
    """The kernel's check, read from the manifest: header, prefix, alg and key field of verify.signature (hex)."""
    sig = SPEC["triggers"][0]["verify"]["signature"]
    assert sig["alg"] == "hmac-sha256" and sig["key"] == "auth.webhook_key" and "encoding" not in sig
    want = sig.get("prefix", "") + hmac.new(HOOK_KEY.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(headers.get(sig["header"], ""), want)


class Hook(BaseHTTPRequestHandler):
    """The receiver (a kernel's /hooks/<org>/doku_hosted/entry_posted): accepts only a rightly signed entry."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        ok = self.path.endswith("/entry_posted") and verify(self.headers, raw)
        (got.append(json.loads(raw)) if ok else refused.append(raw))
        self.send_response(200 if ok else 401)
        self.end_headers()


def path_escape(s):
    """Go's url.PathEscape, which the kernel applies to a placeholder in a URL path."""
    return urllib.parse.quote(str(s), safe="$&+,;=:@!'()*~")


def default(src):
    """The input defaults this manifest uses: a quoted text or a whole number (the kernel evaluates them as CEL)."""
    if re.fullmatch(r"'[^']*'", src):
        return src[1:-1]
    return int(src)


def render(action, auth, inp):
    """Build an action's request from the manifest the way the kernel's render does: input defaults; {auth.x} and
    {input.x}; a string that is exactly one placeholder keeps its value's type; a placeholder with no value drops the
    key (or list item); a placeholder in the URL is path-escaped."""
    act = next(a for a in SPEC["actions"] if a["name"] == action)
    inp = dict(inp)
    for f in act["input"]:
        if f["name"] not in inp:
            if "default" in f:
                inp[f["name"]] = default(f["default"])
            elif f.get("required"):
                raise KeyError(f["name"])
    vals = {**{f"auth.{k}": v for k, v in auth.items()}, **{f"input.{k}": v for k, v in inp.items()}}
    MISSING = object()

    def sub(v, in_url=False):
        if isinstance(v, dict):
            out = {k: sub(x) for k, x in v.items()}
            return {k: x for k, x in out.items() if x is not MISSING}
        if isinstance(v, list):
            return [x for x in (sub(y) for y in v) if x is not MISSING]
        if not isinstance(v, str):
            return v
        one = re.fullmatch(r"\{([a-z_.]+)\}", v)
        if one and not in_url:
            return vals.get(one.group(1), MISSING)
        names = re.findall(r"\{([a-z_.]+)\}", v)
        if any(n not in vals for n in names):
            return MISSING
        return re.sub(r"\{([a-z_.]+)\}", lambda mm: path_escape(vals[mm.group(1)]) if in_url and mm.group(1).startswith("input.") else str(vals[mm.group(1)]), v)

    req = act["request"]
    body = sub(req["body"]) if "body" in req else None
    return req["method"], sub(req["url"], in_url=True), body, act, inp


def sign(auth, method, url, body_bytes):
    """auth.sign from the manifest: headers and lines filled, the Digest line left out without a body."""
    s = SPEC["auth"]["sign"]
    rid, ts = str(uuid.uuid4()), "2026-12-08T03:00:00Z"
    target = urllib.parse.urlsplit(url).path or "/"
    vals = {"request.id": rid, "request.timestamp": ts, "request.target": target,
            "request.digest": base64.b64encode(hashlib.sha256(body_bytes or b"").digest()).decode(),
            **{f"auth.{k}": v for k, v in auth.items()}}
    lines = [ln for ln in s["lines"] if body_bytes or "{request.digest}" not in ln]
    msg = "\n".join(re.sub(r"\{([a-z_.]+)\}", lambda mm: vals[mm.group(1)], ln) for ln in lines)
    mac = hmac.new(auth[s["key"]].encode(), msg.encode(), hashlib.sha256).digest()
    headers = {k: re.sub(r"\{([a-z_.]+)\}", lambda mm: vals[mm.group(1)], v) for k, v in s["headers"].items()}
    headers[s["header"]] = s["prefix"] + base64.b64encode(mac).decode()
    return headers, rid, ts, target


def call(method, url, headers=None, body=None):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def output(act, answer):
    """output: each mapping over the answer's top-level fields (response is the whole answer unless the answer has its
    own response field), a field path or an expression; a missing field or a failed expression is null, as the
    kernel maps it."""
    out = {}
    for k, src in act["output"].items():
        src = str(src)
        try:
            v = resolve(answer if src.split(".")[0] in answer else {"response": answer}, src) if PATH.match(src) else evaluate(src, answer)
        except (KeyError, ValueError, TypeError, IndexError):
            v = None
        out[k] = None if v is MISSING else v
    return out


def main():
    hook = ThreadingHTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=hook.serve_forever, daemon=True).start()
    srv, state = m.make_server(0, {BRAND: KEY, OTHER_BRAND: OTHER_KEY}, HOOK_KEY,
                               f"http://127.0.0.1:{hook.server_port}/hooks/demo/doku_hosted/entry_posted")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{srv.server_port}"
    base = f"http://{host}"
    auth = {"brand_id": BRAND, "shared_key": KEY, "webhook_key": HOOK_KEY, "api_host": host}
    other = {**auth, "brand_id": OTHER_BRAND, "shared_key": OTHER_KEY}

    def act(name, inp, a=None, drop_digest=False):
        a = a or auth
        method, url, body, spec, full = render(name, a, inp)
        raw = json.dumps(body).encode() if body is not None else None
        headers, *_ = sign(a, method, url, None if drop_digest else raw)
        # the manifest says https; the mock is plain http on loopback
        status, out = call(method, url.replace("https://", "http://"), headers, raw)
        return status, out, spec, full, headers

    # The manifest itself.
    fields = {f["name"]: f for f in SPEC["auth"]["fields"]}
    check("the connector is provided by the host and touches money", SPEC.get("experimental", {}).get("provided_by") == "host" and SPEC.get("money") is True)
    check("auth fields are brand_id, shared_key, webhook_key, api_host", list(fields) == ["brand_id", "shared_key", "webhook_key", "api_host"], list(fields))
    check("shared_key and webhook_key are secret, nothing else", {n for n, f in fields.items() if f.get("secret")} == {"shared_key", "webhook_key"})
    check("no auth field has a default or is generated", all("default" not in f and not f.get("generate") for f in fields.values()))
    check("hosts are DOKU's only", SPEC["hosts"] == ["api-sandbox.doku.com", "api.doku.com"], SPEC["hosts"])
    check("signed like doku: same lines, alg, encoding, prefix, with brand_id and shared_key",
          SPEC["auth"]["sign"] == {**DOKU["auth"]["sign"], "key": "shared_key",
                                   "headers": {**DOKU["auth"]["sign"]["headers"], "Client-Id": "{auth.brand_id}"},
                                   "lines": [ln.replace("auth.client_id", "auth.brand_id") for ln in DOKU["auth"]["sign"]["lines"]]})
    names = [a["name"] for a in SPEC["actions"]]
    check("phase 1 actions only: create_payment and get_payment (no payout, refund, statement or balance)", names == ["create_payment", "get_payment"], names)
    text = json.dumps(SPEC["actions"])
    check("no destination or bank account field anywhere in the actions", not re.search(r"destination|account_number|bank_account|beneficiary", text))
    for a in SPEC["actions"]:
        u = a["request"]["url"]
        check(f"{a['name']}: https to {{auth.api_host}}, DOKU's path, no secret in url or body",
              u.startswith("https://{auth.api_host}/") and "shared_key" not in u + json.dumps(a["request"].get("body", {})) and "webhook_key" not in text)
    cp = next(a for a in SPEC["actions"] if a["name"] == "create_payment")
    check("create_payment is idempotent on external_id, amount and attempt, like doku.create_checkout",
          cp["idempotency"] == next(a for a in DOKU["actions"] if a["name"] == "create_checkout")["idempotency"], cp["idempotency"])
    trig = SPEC["triggers"][0]
    check("one trigger, entry_posted, with exactly the contract's fields",
          [t["name"] for t in SPEC["triggers"]] == ["entry_posted"] and list(trig["emit"]) ==
          ["entry_key", "kind", "amount", "gateway_ref", "external_id", "method", "occurred_at", "payout_ref", "note"], trig["emit"])

    # create_payment from the manifest, QRIS by default.
    status, out, spec, full, hdr = act("create_payment", {"external_id": "INV/TC/26/0031", "amount": 150000, "return_url": "https://kopi.contoh/selesai"})
    res = output(spec, out)
    check("create_payment answers a payment page", status == 200 and res["payment_url"] and res["external_id"] == "INV/TC/26/0031", (status, out))
    exp = out["response"]["payment"]["expired_date"]
    check("expires_at is DOKU's expired_date (yyyyMMddHHmmss, UTC+7) as RFC 3339 with +07:00",
          res["expires_at"] == f"{exp[:4]}-{exp[4:6]}-{exp[6:8]}T{exp[8:10]}:{exp[10:12]}:{exp[12:]}+07:00", (exp, res["expires_at"]))
    sent = json.loads(state.calls[-1]["body"])
    check("defaults: QRIS, 15 minutes, attempt 1", sent["payment"] == {"payment_due_date": 15, "payment_method_types": ["QRIS"]} and full["attempt"] == 1, sent)
    check("the body carries the invoice, the amount as a number, IDR and the return url",
          sent["order"] == {"amount": 150000, "invoice_number": "INV/TC/26/0031", "currency": "IDR", "callback_url": "https://kopi.contoh/selesai"}, sent)
    check("the Signature never reaches /calls", all(c["headers"].get("Signature") in (None, "REDACTED") for c in state.calls))
    gateway_ref = "INV/TC/26/0031"  # QRIS: no original_request_id, so the invoice number
    tok = out["response"]["payment"]["token_id"]
    status, out, *_ = act("create_payment", {"external_id": "INV/TC/26/0032", "amount": 20000})
    check("without return_url the key is left out", status == 200 and "callback_url" not in json.loads(state.calls[-1]["body"])["order"], state.calls[-1]["body"])

    # The brand's key only.
    status, out, *_ = act("create_payment", {"external_id": "INV/TC/26/0031", "amount": 150000}, a={**auth, "shared_key": OTHER_KEY})
    check("Checkout refuses this brand signed with another brand's key (401 invalid_signature)", status == 401 and out["error"]["code"] == "invalid_signature", (status, out))
    status, out, *_ = act("create_payment", {"external_id": "INV/TC/26/0031", "amount": 150000}, drop_digest=True)
    check("Checkout refuses a POST signed without its Digest line", status == 401, (status, out))

    # get_payment: GET, no Digest line, the invoice path-escaped.
    method, url, body, _, _ = render("get_payment", auth, {"external_id": "INV/TC/26/0031"})
    check("get_payment is a GET without a body, the invoice escaped in the path",
          method == "GET" and body is None and url.endswith("/orders/v1/status/INV%2FTC%2F26%2F0031"), (method, url, body))
    status, out, spec, _, _ = act("get_payment", {"external_id": "INV/TC/26/0031"})
    res = output(spec, out)
    check("get_payment of a fresh page: PENDING with ORDER_GENERATED is pending, not paid and not an error",
          status == 200 and res == {"status": "PENDING", "order_status": "ORDER_GENERATED", "paid": False, "state": "pending",
                                    "paid_amount": 150000, "gateway_ref": gateway_ref, "channel": ""}, (status, out, res))
    check("its Request-Target is the escaped path", state.calls[-1]["path"] == "/orders/v1/status/INV%2FTC%2F26%2F0031", state.calls[-1])
    status, out, *_ = act("get_payment", {"external_id": "INV/TC/26/0031"}, a=other)
    check("another brand cannot read this brand's payment (404)", status == 404, (status, out))
    status, out, *_ = act("get_payment", {"external_id": "INV/TC/26/9999"})
    check("an unknown invoice is 404", status == 404, (status, out))

    # The host side: a payment posts one capture, signed.
    status, out = call("POST", f"{base}/simulate/pay/{tok}")
    check("a payment posts a capture the receiver verifies", status == 200 and out["hook_status"] == 200 and len(got) == 1, (status, out))
    e = got[-1] if got else {}
    check("capture: + amount, gateway_ref = invoice (QRIS has no request id), external_id = invoice, method qris",
          e.get("kind") == "capture" and e.get("amount") == 150000 and e.get("gateway_ref") == gateway_ref
          and e.get("external_id") == "INV/TC/26/0031" and e.get("method") == "qris", e)
    check("entry_key is doku:<invoice_number>:capture", e.get("entry_key") == "doku:INV/TC/26/0031:capture", e)
    check("occurred_at carries an offset", bool(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+07:00", e.get("occurred_at", ""))), e)
    status, out, spec, _, _ = act("get_payment", {"external_id": "INV/TC/26/0031"})
    res = output(spec, out)
    check("get_payment after a QRIS payment: SUCCESS, paid, channel QRIS_DOKU, amount from \"150000.00\", gateway_ref the invoice",
          res == {"status": "SUCCESS", "order_status": "ORDER_GENERATED", "paid": True, "state": "paid", "paid_amount": 150000,
                  "gateway_ref": gateway_ref, "channel": "QRIS_DOKU"}, (out, res))
    status, out = call("POST", f"{base}/simulate/pay/{tok}")
    check("the same payment twice posts nothing more (409)", status == 409 and len(got) == 1, (status, out))

    # A refund: negative, the invoice as gateway_ref, keyed on its Back Office refund id.
    status, out = call("POST", f"{base}/simulate/refund/{tok}?amount=50000")
    r = got[-1]
    check("a refund posts a refund entry, amount negative, gateway_ref and document the invoice",
          out.get("hook_status") == 200 and r["kind"] == "refund" and r["amount"] == -50000 and r["gateway_ref"] == "INV/TC/26/0031"
          and r["external_id"] == "INV/TC/26/0031", r)
    check("refund entry_key is doku:<invoice_number>:refund:<BO id>", r["entry_key"] == f"doku:INV/TC/26/0031:refund:{out.get('refund_id')}"
          and out.get("refund_id", "").startswith("BO-"), (r, out))
    status, out, spec, _, _ = act("get_payment", {"external_id": "INV/TC/26/0031"})
    res = output(spec, out)
    check("get_payment after a partial refund: PARTIAL_REFUNDED, refunded, not paid", res["status"] == "PARTIAL_REFUNDED"
          and res["state"] == "refunded" and res["paid"] is False, res)
    status, out = call("POST", f"{base}/simulate/refund/{tok}?amount=100001")
    check("a refund above what is left is refused", status == 400, (status, out))
    status, out = call("POST", f"{base}/simulate/refund/{tok}")
    r2 = got[-1]
    check("a second partial refund has its own BO id and entry_key", r2["amount"] == -100000 and r2["entry_key"] != r["entry_key"]
          and r2["entry_key"].startswith("doku:INV/TC/26/0031:refund:BO-"), r2)

    # A VA payment of the other brand.
    status, out, _, _, vhdr = act("create_payment", {"external_id": "INV/TC/26/0042", "amount": 2750000, "method": "VIRTUAL_ACCOUNT_BCA"}, a=other)
    check("the other brand's own key works for its own brand", status == 200, (status, out))
    call("POST", f"{base}/simulate/pay/{out['response']['payment']['token_id']}")
    check("a VA payment is method va, gateway_ref its original_request_id", got[-1]["method"] == "va" and got[-1]["amount"] == 2750000
          and got[-1]["gateway_ref"] == vhdr["Request-Id"] and got[-1]["entry_key"] == "doku:INV/TC/26/0042:capture", got[-1])

    # Later kinds, through /simulate/entry: the signs are the contract's.
    status, out = call("POST", f"{base}/simulate/entry", body={"kind": "payout", "amount": -1000000, "payout_ref": "BCA ****1234"})
    check("a payout entry carries the bank name and last 4 only", status == 200 and got[-1]["kind"] == "payout" and got[-1]["payout_ref"] == "BCA ****1234", got[-1])
    for kind, amount in (("fee", 700), ("capture", -1), ("payout", 5), ("bonus", 1)):
        status, out = call("POST", f"{base}/simulate/entry", body={"kind": kind, "amount": amount})
        check(f"{kind} {amount:+d} is refused (wrong sign or kind)", status == 400, (status, out))

    # Every entry: every emitted field, and nothing beyond them.
    for i, ev in enumerate(got):
        check(f"entry {i} ({ev['kind']}) has exactly the emitted fields", set(ev) == set(trig["emit"].values()), sorted(ev))
    check("every amount is a whole number", all(isinstance(ev["amount"], int) for ev in got))

    # Redelivery: the same bytes, the same entry_key; another key is refused.
    n, last = len(got), got[-1]
    status, out = call("POST", f"{base}/simulate/redeliver")
    check("a redelivered entry is the same entry (same entry_key)", out.get("hook_status") == 200 and got[-1] == last and len(got) == n + 1, out)
    status, out = call("POST", f"{base}/simulate/redeliver?key=dummy-other-hook")
    check("an entry signed with another key is refused by the receiver", out.get("hook_status") == 401 and len(refused) == 1 and len(got) == n + 1, (out, len(refused)))

    # The signature this mock checks is DOKU's: the vectors rangka-os checks the kernel against.
    body = b'{"order":{"amount":20000,"invoice_number":"STRK-DGO-2611-00001"},"payment":{"payment_due_date":60,"payment_method_types":["QRIS"]}}'
    rid, ts = "11111111-2222-4333-8444-555555555555", "2026-11-11T05:00:00Z"
    check("POST signature = kernel vector", m.sign_lines(KEY, BRAND, rid, ts, "/checkout/v1/payment", body) == "HMACSHA256=MENE8l4bupOlVvSWhuq+8lgjIRUobBxpRfz+HUTimJQ=")
    check("GET signature (no Digest) = kernel vector", m.sign_lines(KEY, BRAND, rid, ts, "/orders/v1/status/INV-1", None) == "HMACSHA256=HtKPD0WkvZGTQX6XWFOnqcFPclr+UTDw6CTrqAdaHVQ=")

    # Dummy keys only.
    for brands, hk in (({BRAND: "SK-backoffice-key"}, HOOK_KEY), ({BRAND: KEY}, "s3cr3tkey")):
        try:
            m.make_server(0, brands, hk, None)
            check("a key that is not a dummy is refused", False, (brands, hk))
        except ValueError:
            check("a key that is not a dummy is refused", True)

    srv.shutdown()
    hook.shutdown()
    print(f"\ndoku_hosted mock: {len(fails)} failed" if fails else "\ndoku_hosted mock: all checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
