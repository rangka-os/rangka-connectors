#!/usr/bin/env python3
"""Check citcall/mock/citcall_mock.py against the connector's own manifest, and the kernel's sms notify step through it
(rangka-connectors#24: "notify channel sms delivers through the mock").

Part 1 (always, no kernel): notify_sms takes exactly the inputs the kernel fills for an sms step (rangka-os contract 0136
section 4: to, text and the message id in the `ref` input) and needs nothing else; every action's request is built from
connector.rk and accepted by the mock; Citcall's refusals (key, number, sender id, balance) come back with `ok` false and
are not retried, 429 is; the delivery report reaches the hook with every field the trigger emits and the message id as
client_id.

Part 2 (with RANGKA_BIN and RANGKA_OS set; skipped otherwise): a real kernel. A throwaway Postgres
(RANGKA_OS/kernel/scripts/pgtemp.sh), a minimal site whose system.rk says `notify: {sms: {call: citcall.notify_sms, ref:
message_ref}}`, and a flow with an sms step. The kernel's connector call reaches citcall.pub over https; HTTPS_PROXY
points it at a local CONNECT proxy that ends TLS with a certificate for citcall.pub signed by a throwaway CA
(SSL_CERT_FILE), and hands the request to the mock. So the request the kernel sends is the one the mock checks:
Apikey header, the number, the sender id from the connector's keys, the text and the kernel's message id. A rerun with
the same step id sends nothing more. Needs openssl.

    python3 tests/check_citcall_mock.py
    RANGKA_BIN=../rangka-os/kernel/rangka RANGKA_OS=../rangka-os python3 tests/check_citcall_mock.py

Needs PyYAML (as tests/check_fixtures.py does); no network beyond 127.0.0.1.
"""
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "citcall", "mock"))
import citcall_mock as m  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "citcall", "connector.rk")))
KEY = "test-dummy-citcall-check"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


def action(name):
    return next(a for a in SPEC["actions"] if a["name"] == name)


def render(name, auth, inp):
    """An action's request as the kernel builds it: {auth.x} and {input.x}; a string that is exactly one placeholder
    keeps its value's type; a placeholder with no value drops the key."""
    act = action(name)
    for f in act.get("input") or []:
        if f.get("required") and f["name"] not in inp and "default" not in f:
            raise KeyError(f["name"])
    vals = {**{f"auth.{k}": v for k, v in auth.items()}, **{f"input.{k}": v for k, v in inp.items()}}

    def sub(v):
        if isinstance(v, str):
            one = re.fullmatch(r"\{([a-z_.]+)\}", v)
            if one:
                return vals.get(one.group(1), KeyError)
            return re.sub(r"\{([a-z_.]+)\}", lambda mm: str(vals[mm.group(1)]), v)
        return v

    req = act["request"]
    body = {k: sub(v) for k, v in req.get("body", {}).items()}
    body = {k: v for k, v in body.items() if v is not KeyError}
    return req["method"], sub(req["url"]), {k: sub(v) for k, v in req["headers"].items()}, body, act


def call(method, url, headers=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


got = []


class Hook(BaseHTTPRequestHandler):
    """The kernel's /hooks/<org>/citcall/delivery_report: Citcall signs nothing, so it takes the body as it comes."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        got.append(json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0))))
        self.send_response(200)
        self.end_headers()


def emit_value(expr, body):
    """The trigger's emit expressions are field paths or `'k' in body ? k : null` / `... ? 'miscall' : 'sms'`."""
    mm = re.fullmatch(r"'(\w+)' in body \? (\w+) : null", expr)
    if mm:
        return body.get(mm.group(2))
    mm = re.fullmatch(r"'(\w+)' in body \? '(\w+)' : '(\w+)'", expr)
    if mm:
        return mm.group(2) if mm.group(1) in body else mm.group(3)
    if expr == "'false == true'" or expr == "false == true":
        return False
    return body.get(expr, KeyError)


def part1():
    hook = ThreadingHTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=hook.serve_forever, daemon=True).start()
    hook_url = f"http://127.0.0.1:{hook.server_port}/hooks/demo/citcall/delivery_report"
    srv, st = m.make_server(0, KEY, ["contoh"], 2_000, hook_url)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    auth = {"api_key": KEY, "sender_id": "contoh"}

    def send(name, inp, a=None):
        method, url, headers, body, act = render(name, a or auth, inp)
        check(f"{name}: https to a host of connector.rk", url.split("/")[2] in SPEC["hosts"] and url.startswith("https://"), url)
        status, out = call(method, base + "/" + url.split("/", 3)[3], headers, body)
        return status, out, act

    def out_value(expr, out):
        if expr == "rc == 0":
            return out.get("rc") == 0
        return out.get(expr)

    # The kernel's notify.sms contract (0136 section 4): it fills `to` and `text` (the defaults) and the input named by
    # `ref`, and nothing else, so every other required input must have a default or come from the keys.
    na = action("notify_sms")
    names = {f["name"] for f in na["input"]}
    check("notify_sms takes to, text and message_ref", names == {"to", "text", "message_ref"}, names)
    check("notify_sms needs no other input", all(f["name"] in ("to", "text", "message_ref") or "default" in f for f in na["input"] if f.get("required")))
    check("notify_sms sends once per message id", na.get("idempotency") == "input.message_ref", na.get("idempotency"))
    check("notify_sms's sender comes from the keys", na["request"]["body"]["senderid"] == "{auth.sender_id}")
    check("sender_id is a key field that is not secret", any(f["name"] == "sender_id" and not f.get("secret") for f in SPEC["auth"]["fields"]))
    check("the API key is secret and travels only in the header",
          all("api_key" not in json.dumps(a["request"].get("body", {})) and "api_key" not in a["request"]["url"] for a in SPEC["actions"]))

    # What the kernel sends for a step `{notify: phone, channel: sms, template: ...}`: the number as the step resolved it,
    # the rendered text, a 32-hex message id
    ref = secrets.token_hex(16)
    status, out, act = send("notify_sms", {"to": "081234567890", "text": "Halo Dewi Contoh, data kamu diperbarui.", "message_ref": ref})
    check("notify_sms is accepted: rc 0 and a trxid", status == 200 and out.get("rc") == 0 and out.get("trxid"), (status, out))
    for k, expr in act["output"].items():
        v = out_value(expr, out)
        check(f"notify_sms output {k} is in the answer", v is not None, out)
    msg = st.messages[-1]
    check("the mock kept the message: 62 number, sender, text, client_id = message id",
          msg["msisdn"] == "6281234567890" and msg["senderid"] == "contoh" and msg["text"].startswith("Halo Dewi") and msg["client_id"] == ref, msg)
    trx = out["trxid"]

    # Delivery report: to the hook, every field the trigger emits, the message id back as client_ref
    status, res = call("POST", f"{base}/simulate/deliver/{trx}", body={})
    check("the delivery report reaches the hook", res.get("hook_status") == 200 and got and got[-1]["trxid"] == trx, res)
    trig = next(t for t in SPEC["triggers"] if t["name"] == "delivery_report")
    ev = {k: emit_value(v, got[-1]) for k, v in trig["emit"].items()}
    check("delivery_report emits every field from the report", all(v is not KeyError for v in ev.values()), ev)
    check("delivery_report: kind sms, message_ref = trxid, client_ref = the kernel's message id",
          ev["kind"] == "sms" and ev["message_ref"] == trx and ev["client_ref"] == ref and ev["result"] == "1", ev)
    call("POST", f"{base}/simulate/deliver/{trx}?result=0", body={})
    check("a failed report says result 0 and price 0", got[-1]["result"] == "0" and got[-1]["price"] == "0", got[-1])

    # The other actions through the same mock
    status, out, act = send("send_sms", {"to": "+62 812-0000-0012", "sender_id": "contoh", "text": "Kode contoh 123456", "message_ref": "sms-1"})
    check("send_sms is accepted", status == 200 and out.get("rc") == 0 and out.get("client_id") == "sms-1", out)
    status, out, act = send("send_sms_otp", {"to": "6281200000012", "sender_id": "contoh", "text": "Kode Anda 385948", "message_ref": "otp-1"})
    check("send_sms_otp is accepted", status == 200 and out.get("rc") == 0, out)
    status, out, act = send("send_miscall_otp", {"to": "+62812000000011", "retry": "0", "message_ref": "motp-1"})
    check("send_miscall_otp answers the caller number as token", status == 200 and out.get("rc") == 0 and out.get("token", "").startswith("62"), out)
    call("POST", f"{base}/simulate/deliver/{out['trxid']}", body={})
    ev = {k: emit_value(v, got[-1]) for k, v in trig["emit"].items()}
    check("a missed-call report emits kind miscall with its dial status", ev["kind"] == "miscall" and ev["dial_status"] == "ANSWERED", ev)

    # Refusals: HTTP 200 with rc != 0, so `ok` is false and nothing is retried
    retry_on = set((na.get("retry") or {}).get("on") or (na.get("retry") or {}).get(True) or [])
    before = len(st.messages)
    for name, inp, a, rc in (
        ("another key", {"to": "081200000001", "text": "x", "message_ref": "r1"}, {**auth, "api_key": "test-dummy-other"}, 96),
        ("a number that is none", {"to": "0812", "text": "x", "message_ref": "r2"}, None, 42),
        ("a sender id not approved", {"to": "081200000001", "text": "x", "message_ref": "r3"}, {**auth, "sender_id": "promo"}, 44),
        ("an empty text", {"to": "081200000001", "text": "", "message_ref": "r4"}, None, 88),
    ):
        status, out, _ = send("notify_sms", inp, a)
        check(f"{name}: rc {rc}, ok false, not retried", status == 200 and out.get("rc") == rc and status not in retry_on, (status, out))
    status, out = call("POST", f"{base}/v3/sms", {}, {"msisdn": "081200000001", "senderid": "contoh", "text": "x"})
    check("no Authorization: rc 98", out.get("rc") == 98, out)
    call("POST", f"{base}/simulate/balance", body={"balance": 100})
    status, out, _ = send("notify_sms", {"to": "081200000001", "text": "x", "message_ref": "r5"})
    check("insufficient balance: rc 14", out.get("rc") == 14, out)
    check("refusals kept no message", len(st.messages) == before, st.messages[before:])
    call("POST", f"{base}/simulate/balance", body={"balance": 10_000})
    call("POST", f"{base}/simulate/next", body={"status": 429})
    status, out, _ = send("notify_sms", {"to": "081200000001", "text": "x", "message_ref": "r6"})
    check("a rate limit is 429, which notify_sms retries", status == 429 and 429 in retry_on, (status, retry_on))
    status, out, _ = send("notify_sms", {"to": "081200000001", "text": "y" * 200, "message_ref": "r6"})
    check("a 200-character text is 2 parts, 900", out.get("sms_count") == 2 and out.get("price") == "900", out)

    status, out = call("GET", f"{base}/calls")
    check("/calls never shows the key", KEY not in json.dumps(out) and all(c["authorization"] in ("REDACTED", "") for c in out["calls"]))
    try:
        m.make_server(0, "a-real-looking-key")
        check("a key that is not a dummy is refused", False)
    except ValueError:
        check("a key that is not a dummy is refused", True)
    for raw, want in (("081234567890", "6281234567890"), ("+62 812-3456-7890", "6281234567890"), ("(0812) 3456.7890", "6281234567890"),
                      ("620812 3456 7890", "6281234567890"), ("+1 415 555 0100", None), ("0812", None), ("08x2", None)):
        check(f"number {raw!r} reads as {want!r}", m.normalize_msisdn(raw) == want, m.normalize_msisdn(raw))
    srv.shutdown()
    hook.shutdown()


# ---- part 2: the kernel's sms step through the mock --------------------------------------------------------------

SITE_FILES = {
    "apps/uji/app.rk": """name: uji
version: 1.0.0
title: {id: Uji SMS}
label: {id: Uji SMS}
summary: {id: Notifikasi SMS lewat Citcall tiruan.}
rangka: '>=0.5'
modules: {kontak: ^1.0}
menu:
  - group: {id: Kontak}
    items: [kontak]
home: {model: kontak, view: list}
""",
    "modules/kontak/module.rk": """name: kontak
version: 1.0.0
title: {id: Kontak}
summary: {id: Kontak yang dikirimi SMS.}
requires: {rangka: '>=0.5'}
""",
    "modules/kontak/models/kontak.rk": """name: kontak
label: {id: Kontak}
naming: KTK-{####}
title_field: nama
fields:
  - {name: nama, type: data, label: {id: Nama}, required: true, in_list: true}
  - {name: phone, type: phone, label: {id: Telepon}, in_list: true}
  - {name: kota, type: data, label: {id: Kota}}
""",
    "modules/kontak/flows/sms_halo.rk": """name: sms_halo
on: kontak.updated
steps:
  - {notify: phone, channel: sms, template: 'Halo {event.nama}, data kamu diperbarui.', id: "'halo-' + event.name"}
""",
    "site/config.rk": """locale: id-ID
currency: IDR
timezone: Asia/Jakarta
apps: [uji]
plan: dasar
""",
    "site/features.rk": """plans:
  - name: dasar
    label: {id: Dasar}
    apps: [uji]
    capabilities: [queue, scheduler, api]
""",
    "site/system.rk": """db: {driver: postgres, url: '${DATABASE_URL}', pool: 4, isolation: shared}
cache: {driver: memory, max_mb: 16}
queue: {driver: postgres, workers: 2, retries: 3, dead_letter_after: 24h}
scheduler: {driver: internal, timezone: Asia/Jakarta}
realtime: {driver: postgres, transports: [sse]}
files: {driver: local, path: ./data/files, max_upload_mb: 5}
search: {driver: postgres, vectors: false}
notify:
  email: {driver: log, from: Uji <uji@contoh.test>}
  sms: {call: citcall.notify_sms, ref: message_ref}
secrets: {driver: env}
connector_auth:
  citcall: {api_key: '${CITCALL_API_KEY}', sender_id: contoh}
audit: {enabled: true, retention_days: 30}
observability: {log_level: info, metrics: false}
""",
}


def certs(d):
    """A throwaway CA and a certificate for the connector's hosts signed by it (openssl)."""
    def run(*a):
        subprocess.run(["openssl", *a], cwd=d, check=True, capture_output=True)
    run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "1", "-subj", "/CN=rangka test CA")
    run("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", "/CN=citcall.pub")
    with open(os.path.join(d, "ext.cnf"), "w") as f:
        f.write("subjectAltName=" + ",".join("DNS:" + h for h in SPEC["hosts"]) + "\n")
    run("x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "1", "-extfile", "ext.cnf")
    return os.path.join(d, "ca.pem"), os.path.join(d, "leaf.pem"), os.path.join(d, "leaf.key")


def proxy(mock_srv, leaf, key, tunnels):
    """An HTTPS proxy for the connector's hosts only: CONNECT, end TLS with the test certificate, hand the request to the
    mock's own handler."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(leaf, key)
    mock_handler = mock_srv.RequestHandlerClass

    class P(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_CONNECT(self):
            host = self.path.rsplit(":", 1)[0]
            tunnels.append(self.path)
            if host not in SPEC["hosts"]:
                self.send_error(403)
                return
            self.send_response(200, "Connection established")
            self.end_headers()
            self.wfile.flush()
            try:
                tls = ctx.wrap_socket(self.connection, server_side=True)
                mock_handler(tls, self.client_address, mock_srv)
            except (ssl.SSLError, OSError):
                pass
            self.close_connection = True

    srv = ThreadingHTTPServer(("127.0.0.1", 0), P)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def api(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw or b"null")
        except ValueError:
            return e.code, raw.decode(errors="replace")


def part2():
    binary, os_dir = os.environ.get("RANGKA_BIN"), os.environ.get("RANGKA_OS")
    if not binary or not os_dir:
        print("skip  part 2 (the kernel's sms step through the mock): set RANGKA_BIN and RANGKA_OS")
        return
    if not shutil.which("openssl"):
        check("openssl is installed (part 2 makes a test certificate)", False)
        return
    tmp = tempfile.mkdtemp(prefix="citcall-e2e-")
    env = dict(os.environ, PGTEMP_STATE=os.path.join(tmp, "pgtemp.state"))
    proc, log = None, open(os.path.join(tmp, "serve.log"), "w+")
    pgtemp = os.path.join(os_dir, "kernel", "scripts", "pgtemp.sh")
    try:
        for rel, txt in SITE_FILES.items():
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(txt)
        ca, leaf, key = certs(tmp)
        mock_srv, st = m.make_server(0, KEY, ["contoh"])
        threading.Thread(target=mock_srv.serve_forever, daemon=True).start()
        tunnels = []
        prx = proxy(mock_srv, leaf, key, tunnels)
        r = subprocess.run(["bash", pgtemp, "start"], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            check("pgtemp starts", False, r.stderr)
            return
        db = r.stdout.strip().split("\n")[-1]
        args = ["--apps", os.path.join(tmp, "apps"), "--site", os.path.join(tmp, "site"), "--connectors", ROOT, "--db", db]
        r = subprocess.run([binary, "validate", "--apps", os.path.join(tmp, "apps"), "--site", os.path.join(tmp, "site"), "--connectors", ROOT],
                           capture_output=True, text=True, env=env)
        check("the site with notify.sms.call citcall.notify_sms validates", r.returncode == 0, r.stdout + r.stderr)
        r = subprocess.run([binary, "migrate"] + args, capture_output=True, text=True, env=env)
        check("rangka migrate", r.returncode == 0, r.stdout + r.stderr)
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        kenv = dict(env, HTTPS_PROXY=f"http://127.0.0.1:{prx.server_port}", https_proxy=f"http://127.0.0.1:{prx.server_port}",
                    NO_PROXY="", no_proxy="", SSL_CERT_FILE=ca, CITCALL_API_KEY=KEY, RANGKA_FILES_DIR=os.path.join(tmp, "files"))
        proc = subprocess.Popen([binary, "serve"] + args + ["--dev-open", "--addr", f"127.0.0.1:{port}"],
                                stdout=log, stderr=subprocess.STDOUT, env=kenv)
        for _ in range(150):
            if proc.poll() is not None:
                break
            try:
                urllib.request.urlopen(base + "/api/v1/system/status", timeout=1).read()
                break
            except Exception:
                time.sleep(0.2)
        status, sysst = api(base, "GET", "/api/v1/system/status")
        sms = (((sysst or {}).get("capabilities") or {}).get("notify") or {}).get("sms") if isinstance(sysst, dict) else None
        check("the kernel says sms goes through citcall.notify_sms",
              isinstance(sms, dict) and sms.get("driver") == "connector" and sms.get("call") == "citcall.notify_sms", (status, sms))
        status, rec = api(base, "POST", "/api/v1/r/kontak", {"nama": "Dewi Contoh", "phone": "0812-3456-7890"})
        name = (rec or {}).get("name") or ((rec or {}).get("record") or {}).get("name") if isinstance(rec, dict) else None
        check("a contact is created", status in (200, 201) and name, (status, rec))
        status, _ = api(base, "PATCH", f"/api/v1/r/kontak/{name}", {"kota": "Bandung"})
        check("the contact is updated (the flow's sms step runs)", status == 200, status)
        end = time.time() + 20
        while time.time() < end and not st.messages:
            time.sleep(0.2)
        check("the kernel's call went through the proxy to citcall.pub only", tunnels and all(t.startswith("citcall.pub:") for t in tunnels), tunnels)
        msg = st.messages[0] if st.messages else {}
        check("the mock received the kernel's SMS: number, sender id from the keys, rendered text",
              msg.get("msisdn") == "6281234567890" and msg.get("senderid") == "contoh" and msg.get("text") == "Halo Dewi Contoh, data kamu diperbarui.",
              msg)
        check("the message id is the kernel's: 32 hex characters as client_id", bool(re.fullmatch(r"[0-9a-f]{32}", msg.get("client_id") or "")), msg)
        call_auth = [c for c in st.calls if c["path"] == "/v3/sms"]
        check("the kernel sent Authorization (Apikey, accepted)", call_auth and call_auth[0]["authorization"] == "REDACTED", call_auth)
        status, jobs = api(base, "GET", "/api/v1/system/jobs?kind=call&limit=50")
        rows = (jobs or {}).get("data", []) if isinstance(jobs, dict) else []
        check("one call job, completed without error",
              len(rows) == 1 and (rows[0].get("state") or rows[0].get("status")) == "completed" and not rows[0].get("error"),
              [{k: r.get(k) for k in ("state", "status", "error", "attempt")} for r in rows])
        # the same step id again: the kernel's message id is the same, so nothing more is queued or sent
        api(base, "PATCH", f"/api/v1/r/kontak/{name}", {"kota": "Bogor"})
        time.sleep(1.5)
        check("a rerun with the same step id sends nothing more", len(st.messages) == 1, st.messages)
        prx.shutdown()
        mock_srv.shutdown()
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
        subprocess.run(["bash", pgtemp, "stop"], env=env, capture_output=True)
        if fails:
            log.seek(0)
            print("--- serve.log (tail)\n" + "".join(log.readlines()[-30:]))
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    part1()
    part2()
    print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
