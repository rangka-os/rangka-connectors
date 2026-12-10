#!/usr/bin/env python3
"""Check bca/mock/bca_mock.py against connector `bca`'s own manifest, the way the kernel would run it: the B2B token
request is built and RSA-signed from auth.token_* (contract 0084), every statement and balance call is built from the
action and HMAC-SHA512-signed from auth.sign (contracts 0077, 0085, 0087), the poll trigger's input, cursor, for_each
and emit are evaluated as written (with tests/check_fixtures.py's evaluator), and emitted events are deduplicated the
way the kernel does (the same emitted event starts nothing twice). The mock checks every signature with the rules
from BCA's page, so a manifest that signs the wrong bytes fails here.

A key pair is made for each run with the openssl command (in a temporary folder, removed afterwards); the client
secret is a dummy. No network beyond 127.0.0.1. Needs PyYAML and the openssl command.

    python3 tests/check_bca_mock.py
"""
import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bca", "mock"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import bca_mock as m  # noqa: E402
from check_fixtures import PATH, MISSING, evaluate, resolve  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "bca", "connector.rk")))
AUTH = SPEC["auth"]
WIB = timezone(timedelta(hours=7))
SECRET = "dummy-client-secret-check"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        fails.append(name)


def retry_on(action):
    """retry.on of an action (YAML 1.1 reads the bare key on as true)."""
    r = action.get("retry") or {}
    return r.get("on", r.get(True, []))


def keypair(d, name):
    priv, pub = os.path.join(d, name + ".pem"), os.path.join(d, name + "_pub.pem")
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", priv],
                   check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", priv, "-pubout", "-out", pub], check=True, capture_output=True)
    return priv, pub


def rsa_sign(priv, msg: bytes) -> str:
    r = subprocess.run(["openssl", "dgst", "-sha256", "-sign", priv], input=msg, capture_output=True, check=True)
    return base64.b64encode(r.stdout).decode()


def go_json(v) -> bytes:
    """The body as the kernel sends it: Go's encoding/json (map keys sorted, compact, & < > U+2028 U+2029 escaped)."""
    s = json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    for a, b in (("&", "\\u0026"), ("<", "\\u003c"), (">", "\\u003e"), (" ", "\\u2028"), (" ", "\\u2029")):
        s = s.replace(a, b)
    return s.encode()


class Kernel:
    """What the kernel does for this connector, read from the manifest; base replaces https://{auth.api_host}."""

    def __init__(self, base, values, private_key):
        self.base, self.auth, self.private_key = base, dict(values), private_key
        self.seen, self.cursor, self.last_ms = set(), None, 0

    def now(self):
        return datetime.now(timezone.utc)

    def fill(self, tpl, req):
        def one(mm):
            scope, name = mm.group(1), mm.group(2)
            v = (self.auth if scope == "auth" else req).get(name)
            if v is None:
                raise KeyError(f"{scope}.{name} has no value")
            return str(v)
        return re.sub(r"\{(auth|request)\.([A-Za-z0-9_-]+)\}", one, tpl)

    def url(self, tpl):
        assert tpl.startswith("https://{auth.api_host}/"), tpl
        return self.base + tpl[len("https://{auth.api_host}"):]

    def post(self, url, headers, body):
        req = urllib.request.Request(url, data=body, method="POST", headers=dict(headers, **{"Content-Type": "application/json", "Accept": "application/json"}))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def stamp(self, spec):
        """One instant per call: {request.timestamp} in timestamp_offset, {request.epoch_ms} (distinct per call)."""
        now = self.now()
        ms = max(int(now.timestamp() * 1000), self.last_ms + 1)
        self.last_ms = ms
        off = spec.get("timestamp_offset")
        assert off == "+07:00", off
        return {"timestamp": now.astimezone(WIB).strftime("%Y-%m-%dT%H:%M:%S") + off, "epoch_ms": str(ms),
                "epoch": str(ms // 1000)}

    def token(self, private_key=None):
        """auth.grant client_credentials, client_auth none, token_body json, token_params, token_sign, token_response."""
        assert AUTH["type"] == "oauth2" and AUTH["grant"] == "client_credentials" and AUTH["client_auth"] == "none"
        assert AUTH["token_body"] == "json"
        params = {"grant_type": "client_credentials"}
        for k, v in (AUTH.get("token_params") or {}).items():
            if v is None:
                params.pop(k, None)
            else:
                params[k] = self.fill(str(v), {})
        body = go_json(params)
        ts = AUTH["token_sign"]
        assert ts["alg"] == "rsa-sha256" and ts["encoding"] == "base64" and ts["key"] == "private_key"
        req = self.stamp(ts)
        req.update(method="POST", target="/openapi/v1.0/access-token/b2b")
        headers = {k: self.fill(v, req) for k, v in ts["headers"].items()}
        msg = "\n".join(self.fill(x, req) for x in ts["lines"]).encode()
        headers[ts["header"]] = rsa_sign(private_key or self.private_key, msg)
        status, ans = self.post(self.url(AUTH["token_url"]), headers, body)
        if status == 200:
            tr = AUTH["token_response"]
            self.auth["access_token"] = resolve(ans, tr["access_token"])
            self.auth["expires_in"] = int(resolve(ans, tr["expires_in"]))
        return status, ans

    def render(self, action, inp, tamper=False, external_id=None):
        a = next(x for x in SPEC["actions"] if x["name"] == action)
        def tpl(v):
            if isinstance(v, dict):
                return {k: tpl(x) for k, x in v.items()}
            mm = re.fullmatch(r"\{(input|auth)\.([a-z_]+)\}", v)
            if mm:
                return (inp if mm.group(1) == "input" else self.auth)[mm.group(2)]
            return re.sub(r"\{(input|auth)\.([a-z_]+)\}", lambda g: str((inp if g.group(1) == "input" else self.auth)[g.group(2)]), v)
        body = go_json(tpl(a["request"]["body"]))
        url = self.url(a["request"]["url"])
        s = AUTH["sign"]
        assert s["alg"] == "hmac-sha512" and s["encoding"] == "base64" and s["key"] == "client_secret"
        req = self.stamp(s)
        path = url.split("127.0.0.1", 1)[1].split("/", 1)[1]
        req.update(method=a["request"]["method"], target="/" + path, target_query="/" + path,
                   digest_hex=hashlib.sha256(body).hexdigest())
        headers = {k: self.fill(v, req) for k, v in s["headers"].items()}
        if external_id:
            headers["X-EXTERNAL-ID"] = external_id
        line = "\n".join(self.fill(x, req) for x in s["lines"])
        headers[s["header"]] = base64.b64encode(hmac.new(self.auth["client_secret"].encode(), line.encode(), hashlib.sha512).digest()).decode()
        headers["Authorization"] = "Bearer " + self.auth["access_token"]  # oauth2: the kernel's own header
        if tamper:
            body = body.replace(b'"accountNo"', b'"accountNo" ')
        return a, url, headers, body

    def call(self, action, inp, **kw):
        a, url, headers, body = self.render(action, inp, **kw)
        status, ans = self.post(url, headers, body)
        if status != 200:
            return status, ans, headers
        out = {}
        for k, src in (a.get("output") or {}).items():
            src = str(src)
            try:
                v = resolve(ans if src.split(".")[0] in ans else {"response": ans}, src) if PATH.match(src) else evaluate(src, ans)
            except (KeyError, ValueError, TypeError, IndexError):
                v = None
            out[k] = None if v is MISSING else v
        return status, out, headers

    def poll(self):
        """One run of trigger statement_line: input (CEL over cursor), the action, cursor, for_each, emit, dedupe."""
        t = SPEC["triggers"][0]
        assert t["via"] == "poll" and t["action"] == "bank_statement" and t["for_each"] == "detailData[]"
        inp = {k: evaluate(v, {"cursor": self.cursor}) for k, v in t["input"].items()}
        status, out, _ = self.call(t["action"], inp)
        if status != 200:
            return status, inp, []
        fresh = []
        for it in out["detailData"]:
            doc = dict(out, item=it)
            ev = {k: evaluate(str(v), doc) if not PATH.match(str(v)) else resolve(doc, str(v)) for k, v in t["emit"].items()}
            key = json.dumps(ev, sort_keys=True)
            if key not in self.seen:
                self.seen.add(key)
                fresh.append(ev)
        self.cursor = evaluate(t["cursor"], out)
        return status, inp, fresh


def main():
    with tempfile.TemporaryDirectory() as d:
        priv, pub = keypair(d, "bca_test")
        other, _ = keypair(d, "other_test")
        bank = m.Bank("dummy-client", SECRET, pub, "KBCADUMMY1", "95051", "1234567890")
        now = datetime.now(WIB)
        day = lambda n: (now - timedelta(days=n)).replace(hour=10, minute=0, second=0, microsecond=0)
        today = min(now - timedelta(minutes=5), now.replace(hour=0, minute=0, second=1, microsecond=0) + timedelta(hours=1))
        bank.add("DEBIT", 50000000, "TRSF E-BANKING DB TOPUP FLIP GAJI DES", day(1))
        bank.add("DEBIT", 6500, "BIAYA ADM", day(1).replace(hour=14))
        bank.add("DEBIT", 6500, "BIAYA ADM", day(1).replace(hour=14))
        bank.add("CREDIT", "2500000.00", "TRSF E-BANKING CR INV-2026-00031 CV MAJU & SONS <PT>", today)
        bank.add("CREDIT", "12500.50", "BUNGA", today)
        bank.add("CREDIT", 990000, "TRSF E-BANKING CR LAMA", day(3))
        srv = m.serve(bank)
        base = f"http://127.0.0.1:{srv.server_port}"
        k = Kernel(base, {"client_id": "dummy-client", "client_secret": SECRET, "partner_id": "KBCADUMMY1",
                          "channel_id": "95051", "account_no": "1234567890"}, priv)

        status, ans = k.token(private_key=other)
        check("token signed with another key is refused", status == 401, (status, ans))
        status, ans = k.token()
        check("B2B token from the manifest's token_sign is accepted", status == 200, (status, ans))
        check("token_response reads accessToken and the string expiresIn", k.auth.get("access_token") and k.auth.get("expires_in") == 900)
        body = json.loads(bank.calls[-1]["body"])
        check("token body is exactly {\"grantType\":\"client_credentials\"}", bank.calls[-1]["body"] == '{"grantType":"client_credentials"}', body)

        status, inp, events = k.poll()
        check("statement call signed from auth.sign is accepted", status == 200, (status, inp))
        check("poll window starts at 00:00 WIB yesterday", inp["from"] == day(1).strftime("%Y-%m-%dT00:00:00+07:00"), inp)
        check("poll window ends now in WIB", inp["to"].endswith("+07:00") and inp["to"][:10] == now.strftime("%Y-%m-%d"), inp)
        check("cursor is today's date in WIB", k.cursor == now.strftime("%Y-%m-%d"), k.cursor)
        hdr = {k.upper(): v for k, v in bank.calls[-1]["headers"].items()}
        check("X-EXTERNAL-ID numeric, X-TIMESTAMP +07:00, partner and channel sent",
              re.fullmatch(r"[0-9]{13}", hdr.get("X-EXTERNAL-ID", "")) and hdr.get("X-TIMESTAMP", "").endswith("+07:00")
              and hdr.get("X-PARTNER-ID") == "KBCADUMMY1" and hdr.get("CHANNEL-ID") == "95051", hdr)
        check("five lines in the window, four events: the twin fees are one", len(events) == 4, [e["description"] for e in events])
        by = {e["description"]: e for e in events}
        fee = by.get("BIAYA ADM", {})
        check("twin fee line: occurrences 2, debit 6500", fee.get("occurrences") == 2 and fee.get("debit") == 6500 and fee.get("credit") == 0, fee)
        cr = by.get("TRSF E-BANKING CR INV-2026-00031 CV MAJU & SONS <PT>", {})
        check("credit line: whole rupiah, account from partnerReferenceNo, date in WIB",
              cr.get("credit") == 2500000 and cr.get("amount") == 2500000 and cr.get("account") == "1234567890" and cr.get("date") == today.strftime("%Y-%m-%d"), cr)
        check("a fraction of a rupiah is null, never rounded", by.get("BUNGA", {}).get("amount") is None and by.get("BUNGA", {}).get("credit") is None, by.get("BUNGA"))
        check("the line three days back is outside the default window", "TRSF E-BANKING CR LAMA" not in by)
        check("every event has every emitted field", all(set(e) == set(SPEC["triggers"][0]["emit"]) for e in events))

        time.sleep(0.01)
        status, _, events = k.poll()
        check("a second poll with nothing new starts nothing (dedupe)", status == 200 and events == [], events)

        bank.add("DEBIT", 6500, "BIAYA ADM", day(1).replace(hour=14))
        status, _, events = k.poll()
        check("a third equal line arrives as one new event with occurrences 3",
              len(events) == 1 and events[0]["description"] == "BIAYA ADM" and events[0]["occurrences"] == 3, events)

        k.cursor = (now - timedelta(days=3)).strftime("%Y-%m-%d")
        status, inp, events = k.poll()
        check("after an outage the window starts at the last poll's day", inp["from"].startswith((now - timedelta(days=3)).strftime("%Y-%m-%d")), inp)
        check("the missed line comes in", [e["description"] for e in events] == ["TRSF E-BANKING CR LAMA"], events)
        k.cursor = (now - timedelta(days=40)).strftime("%Y-%m-%d")
        _, inp, _ = k.poll()
        check("catch-up never reaches past 7 days", inp["from"].startswith((now - timedelta(days=7)).strftime("%Y-%m-%d")), inp)

        inp = {"from": day(1).strftime("%Y-%m-%dT00:00:00+07:00"), "to": now.strftime("%Y-%m-%dT%H:%M:%S+07:00"), "reference": "1"}
        status, ans, _ = k.call("bank_statement", inp, tamper=True)
        check("a body changed after signing is refused", status == 401, (status, ans))
        status, _, hdr = k.call("bank_statement", inp, external_id="1796900000001")
        status, ans, _ = k.call("bank_statement", inp, external_id="1796900000001")
        check("a repeated X-EXTERNAL-ID is 409 (the action does not retry 409)", status == 409 and 409 not in retry_on(SPEC["actions"][0]), (status, ans))
        inp["from"] = (now - timedelta(days=32)).strftime("%Y-%m-%dT00:00:00+07:00")
        status, ans, _ = k.call("bank_statement", inp)
        check("a window past 31 days is refused", status == 400, (status, ans))

        status, out, _ = k.call("balance_inquiry", {"reference": "REC-1"})
        want = int(bank.balance_at(datetime.now(WIB)))
        check("balance_inquiry: available_balance null for a fraction, raw text kept",
              status == 200 and out["available_balance"] is None and out["available_balance_raw"] == f"{bank.balance_at(datetime.now(WIB)):.2f}", out)
        bank.add("DEBIT", "0.50", "PEMBULATAN")
        status, out, _ = k.call("balance_inquiry", {"reference": "REC-2"})
        check("balance_inquiry: whole rupiah balance", status == 200 and out["available_balance"] == want, (out, want))

        k.auth["access_token"] = "not-a-token"
        status, ans, _ = k.call("balance_inquiry", {"reference": "REC-3"})
        check("an unknown or expired token is 401 (the kernel then obtains a new one, 0084 §4)", status == 401, (status, ans))
        srv.shutdown()
    print(f"bca mock: {len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
