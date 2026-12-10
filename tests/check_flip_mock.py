#!/usr/bin/env python3
"""Check flip/mock/flip_mock.py against connector `flip`'s own manifest, the way the kernel would run it, through a
whole payroll batch: account checks, one transfer per line (built from the action, its input defaults and auth.basic,
and RSA-signed over {request.body} from auth.sign), a retried line that must not pay twice, the DONE and CANCELLED
callbacks received as the trigger declares them (body: form, verify.field token = auth.validation_token, emit read
from data), dedupe of a redelivered callback, and the batch reconciled from the events alone against the deposit.

It also pins the two kernel gaps the manifest works around: a body value that is not a string breaks Flip's signature
(hence amount_text), and a GET of get-disbursement signed the way auth.sign can sign it ({request.body} is empty) is
refused, while the payload Flip wants ({"id":"..."}) passes.

A key pair is made for each run with the openssl command (in a temporary folder, removed afterwards); the secret key
and validation token are dummies. No network beyond 127.0.0.1. Needs PyYAML and the openssl command.

    python3 tests/check_flip_mock.py
"""
import base64
import hmac
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "flip", "mock"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import flip_mock as m  # noqa: E402
from check_fixtures import PATH, MISSING, evaluate, resolve  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "flip", "connector.rk")))
AUTH = SPEC["auth"]
SECRET, TOKEN = "dummy-secret-check", "dummy-validation-token"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        fails.append(name)


def keypair(d):
    priv, pub = os.path.join(d, "flip_test.pem"), os.path.join(d, "flip_test_pub.pem")
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", priv], check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", priv, "-pubout", "-out", pub], check=True, capture_output=True)
    return priv, pub


def rsa_sign(priv, msg: bytes) -> str:
    r = subprocess.run(["openssl", "dgst", "-sha256", "-sign", priv], input=msg, capture_output=True, check=True)
    return base64.b64encode(r.stdout).decode()


def go_json(v) -> bytes:
    """Go's encoding/json: map keys sorted, compact, UTF-8 kept, & < > U+2028 U+2029 escaped."""
    s = json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    for a, b in (("&", "\\u0026"), ("<", "\\u003c"), (">", "\\u003e"), (" ", "\\u2028"), (" ", "\\u2029")):
        s = s.replace(a, b)
    return s.encode()


events, refused, seen = [], [], set()


class Hook(BaseHTTPRequestHandler):
    """The kernel's /hooks/<org>/flip/disbursement_done, from the trigger: form body, verify.field, emit, dedupe."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        t = SPEC["triggers"][0]
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        assert t["body"] == "form"
        form = {}
        for k, v in urllib.parse.parse_qsl(raw.decode(), keep_blank_values=True):
            form[k] = v if k not in form else (form[k] if isinstance(form[k], list) else [form[k]]) + [v]
        field, equals = t["verify"]["field"], t["verify"]["equals"]
        assert equals == "validation_token"
        got = form.get(field)
        ok = isinstance(got, str) and hmac.compare_digest(got.encode(), TOKEN.encode())
        if not ok:
            refused.append(form)
            self.send_response(401)
            self.end_headers()
            return
        ev = {}
        for k, src in t["emit"].items():
            try:
                ev[k] = resolve(form, src) if PATH.match(str(src)) else evaluate(str(src), form)
            except (KeyError, ValueError, TypeError, IndexError):
                ev[k] = None  # the kernel emits null for an expression that fails
        key = json.dumps(ev, sort_keys=True)
        if key not in seen:
            seen.add(key)
            events.append(ev)
        self.send_response(200)
        self.end_headers()


class Kernel:
    def __init__(self, base, priv):
        self.base, self.priv = base, priv
        self.auth = {"secret_key": SECRET, "validation_token": TOKEN}
        env = next(e for e in SPEC["environments"] if e.get("test"))
        assert env["values"]["api_base"] == "https://api-sandbox.flip.id/api"
        self.api_base = base + "/api"

    def render(self, action, inp, raw_body=None):
        a = next(x for x in SPEC["actions"] if x["name"] == action)
        inp = dict(inp)
        for f in a.get("input", []):  # input defaults: CEL over input, in order (the kernel's Render)
            if f["name"] not in inp and "default" in f:
                inp[f["name"]] = evaluate(f["default"], {"input": inp})
            elif f["name"] not in inp and f.get("required"):
                raise ValueError(f"input {f['name']} is required")
        def tpl(v):
            mm = re.fullmatch(r"\{input\.([a-z_]+)\}", v)
            if mm:
                return inp.get(mm.group(1))
            return re.sub(r"\{input\.([a-z_]+)\}", lambda g: str(inp[g.group(1)]), v)
        req = a["request"]
        url = req["url"].replace("{env.api_base}", self.api_base)
        headers = {k: tpl(v) for k, v in (req.get("headers") or {}).items()}
        body = b""
        if "body" in req:
            vals = {k: tpl(v) for k, v in req["body"].items()}
            body = raw_body if raw_body is not None else go_json({k: v for k, v in vals.items() if v is not None})
        b = AUTH["basic"]
        user = b["username"].replace("{auth.secret_key}", self.auth["secret_key"])
        headers["Authorization"] = "Basic " + base64.b64encode(f"{user}:{b['password']}".encode()).decode()
        if a.get("sign") is not False:
            s = AUTH["sign"]
            assert s["alg"] == "rsa-sha256" and s["encoding"] == "base64" and s["lines"] == ["{request.body}"]
            headers[s["header"]] = rsa_sign(self.priv, body)
        return a, req["method"], url, headers, body

    def send(self, method, url, headers, body):
        if body:
            headers = dict(headers, **{"Content-Type": "application/json"})
        r = urllib.request.Request(url, data=body or None, method=method, headers=dict(headers, Accept="application/json"))
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def call(self, action, inp, raw_body=None):
        a, method, url, headers, body = self.render(action, inp, raw_body)
        status, ans = self.send(method, url, headers, body)
        if status != 200:
            return status, ans
        out = {}
        for k, src in (a.get("output") or {}).items():
            src = str(src)
            try:
                v = resolve(ans if src.split(".")[0] in ans else {"response": ans}, src) if PATH.match(src) else evaluate(src, ans)
            except (KeyError, ValueError, TypeError, IndexError):
                v = None
            out[k] = None if v is MISSING else v
        return status, out


def post(url):
    with urllib.request.urlopen(urllib.request.Request(url, data=b"", method="POST"), timeout=10) as r:
        return json.loads(r.read())


def main():
    with tempfile.TemporaryDirectory() as d:
        priv, pub = keypair(d)
        hook = ThreadingHTTPServer(("127.0.0.1", 0), Hook)
        threading.Thread(target=hook.serve_forever, daemon=True).start()
        flip = m.Flip(SECRET, TOKEN, pub, f"http://127.0.0.1:{hook.server_port}/hooks/org/flip/disbursement_done", 100_000_000)
        srv = m.serve(flip)
        base = f"http://127.0.0.1:{srv.server_port}"
        k = Kernel(base, priv)

        status, out = k.call("get_balance", {})
        check("get_balance (sign: false) answers the deposit", status == 200 and out["balance"] == 100_000_000, (status, out))
        status, out = k.call("bank_account_inquiry", {"account_number": "570000002233333", "bank_code": "bri"})
        check("a blacklisted account is not payable", status == 200 and out["payable"] is False and out["status"] == "BLACK_LISTED", out)
        status, out = k.call("bank_account_inquiry", {"account_number": "570000002233334", "bank_code": "bri"})
        check("a suspected account is still payable", out.get("payable") is True, out)

        batch = "PAY-2026-00012"
        lines = [("bca", "5465327020", 5_250_000), ("bni", "6700012345", 4_800_000), ("bri", "570000002233331", 3_100_000)]
        refs = []
        for n, (bank, acc, amount) in enumerate(lines, 1):
            status, inq = k.call("bank_account_inquiry", {"account_number": acc, "bank_code": bank, "inquiry_key": f"INQ-{batch}-{n}"})
            check(f"line {n}: account checked before approval", status == 200 and inq["payable"] is True and inq["account_holder"], inq)
            status, out = k.call("create_disbursement", {"payout_ref": f"{batch}-{n}", "account_number": acc, "bank_code": bank,
                                                         "amount": amount, "remark": "GAJI DES & THR"})
            check(f"line {n}: signed transfer accepted, PENDING, keyed by the line", status == 200 and out["status"] == "PENDING"
                  and out["external_id"] == f"{batch}-{n}" and out["amount"] == amount and out["fee"] == 2500, (status, out))
            refs.append(str(flip.by_key[f"{batch}-{n}"]))
        sent = json.loads(flip.calls[-1]["body"])
        check("every body value is a string (amount from amount_text)", all(isinstance(v, str) for v in sent.values()) and sent["amount"] == "3100000", sent)
        check("& in the remark goes out as \\u0026 and still verifies", "\\u0026" in flip.calls[-1]["body"])
        status, out = k.call("create_disbursement", {"payout_ref": f"{batch}-1", "account_number": "5465327020", "bank_code": "bca",
                                                     "amount": 5_250_000, "remark": "GAJI DES & THR"})
        check("a retried line answers the first transfer and pays once", status == 200 and str(flip.by_key[f"{batch}-1"]) == refs[0]
              and flip.balance == 100_000_000 - sum(x[2] for x in lines) - 3 * 2500, (status, flip.balance))
        num_body = go_json({"account_number": "6700012345", "amount": 10000, "bank_code": "bni"})
        status, _ = k.call("create_disbursement", {"payout_ref": "X-NUM-1", "account_number": "6700012345", "bank_code": "bni", "amount": 10000}, raw_body=num_body)
        check("an amount sent as a JSON number fails Flip's signature (why amount_text exists)", status == 403, status)

        r = k.send("GET", base + f"/api/v3/get-disbursement?id={refs[0]}",
                   {"Authorization": "Basic " + base64.b64encode(f"{SECRET}:".encode()).decode(), "X-Signature": rsa_sign(priv, b"")}, b"")
        check("get-disbursement signed over {request.body} (empty for a GET) is refused", r[0] == 403, r)
        r = k.send("GET", base + f"/api/v3/get-disbursement?id={refs[0]}",
                   {"Authorization": "Basic " + base64.b64encode(f"{SECRET}:".encode()).decode(),
                    "X-Signature": rsa_sign(priv, json.dumps({"id": refs[0]}, separators=(",", ":")).encode())}, b"")
        check("get-disbursement signed over the query as JSON passes (the missing placeholder)", r[0] == 200, r)

        post(base + f"/simulate/done/{refs[0]}")
        post(base + f"/simulate/done/{refs[1]}")
        post(base + f"/simulate/cancel/{refs[2]}?reason=INACTIVE_ACCOUNT")
        check("three callbacks, three events", len(events) == 3, events)
        check("every event has every emitted field", all(set(e) == set(SPEC["triggers"][0]["emit"]) for e in events))
        by = {e["external_id"]: e for e in events}
        e1, e3 = by.get(f"{batch}-1", {}), by.get(f"{batch}-3", {})
        check("DONE: paid_out, id as text, amount and fee whole rupiah, receipt with / unescaped",
              e1.get("paid_out") is True and e1.get("failed") is False and e1.get("payout_ref") == refs[0]
              and e1.get("amount") == 5_250_000 and e1.get("fee") == 2500 and str(e1.get("receipt", "")).startswith("https://flip-receipt.example/"), e1)
        check("CANCELLED: failed with its reason, never paid_out", e3.get("failed") is True and e3.get("paid_out") is False and e3.get("reason") == "INACTIVE_ACCOUNT", e3)
        check("every line names its batch", {e["batch_ref"] for e in events} == {batch}, [e["batch_ref"] for e in events])

        post(base + "/simulate/redeliver")
        check("a redelivered callback starts nothing (dedupe)", len(events) == 3, len(events))
        post(base + "/simulate/redeliver?token=dummy-wrong-token")
        check("a callback with another token is refused", len(refused) == 1 and flip.callbacks[-1]["answer"] == 401, flip.callbacks[-1])

        # a cancelled line frees its key (Flip's idempotent-request page): the owner fixes the account and the same
        # line goes out again as a new transfer
        status, out = k.call("create_disbursement", {"payout_ref": f"{batch}-3", "account_number": "1360006473001", "bank_code": "mandiri", "amount": 3_100_000})
        new3 = str(flip.by_key.get(f"{batch}-3"))
        check("a cancelled line's key makes a new transfer", status == 200 and out["status"] == "PENDING" and new3 != refs[2], (status, out, new3))
        post(base + f"/simulate/done/{new3}")
        check("the resent line's DONE is a new event", len(events) == 4 and events[-1]["paid_out"] is True and events[-1]["payout_ref"] == new3, events[-1:])

        # the batch closes from the events alone: every line resolved, paid and failed totals, against the deposit
        # each line's state is its latest event (a line paid after a cancel is paid)
        mine = [e for e in events if e["batch_ref"] == batch]
        state = {}
        for e in mine:
            state[e["external_id"]] = e
        paid = sum(e["amount"] for e in state.values() if e["paid_out"])
        fees = sum(e["fee"] for e in state.values() if e["paid_out"])
        status, out = k.call("get_balance", {})
        check("batch reconciled: every line paid, deposit = start - paid - fees",
              set(state) == {f"{batch}-{n}" for n in (1, 2, 3)} and all(e["paid_out"] for e in state.values())
              and paid == 13_150_000 and fees == 7500 and out["balance"] == 100_000_000 - paid - fees, (state, paid, fees, out))
        srv.shutdown()
        hook.shutdown()
    print(f"flip mock: {len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
