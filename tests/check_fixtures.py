#!/usr/bin/env python3
"""Check a connector's spec against its synthetic fixtures (no network, no account).

    python3 tests/check_fixtures.py [connector ...]     # default: every <name>/fixtures/ in this repo

Needs PyYAML (pip install pyyaml), as the rangka-os validator does.

For a connector with a fixtures/ folder:
- a trigger with confirm: has `confirmed` in each fixture, holding exactly the confirm action's outputs;
- every trigger has at least one fixture (<trigger>.json or <trigger>_<case>.json), every action with an output one
  (<action>.json, the answer of the API; more answers as <action>_<case>.json);
- every emit / output that is a field path resolves in each of its fixtures (null is allowed: the field is there);
- an emit that is an expression (comparisons, ||, &&, a ? b : c, arithmetic, int/double/string, text methods, list
  indexes) is evaluated on the fixture, with the kernel's semantics for the functions it uses;
- fixtures/expect.json pins values per fixture ({"<file>": {"<emit>": value}}); a field pinned to null may be absent;
- every {input.x}, {auth.x} and settings.x the spec reads is declared (in requests and in a mail connector's mail:);
- a mail: fetch answer (rangka-os contract 0068) has messages and a cursor, each message every field its trigger emits.
This keeps a spec honest about the payloads it was written from, before the kernel sends a real request.
"""
import glob
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = re.compile(r"^(?!(?:true|false|null)$)[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)*$")
MISSING = object()


def resolve(doc, path):
    cur = doc
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return MISSING
        cur = cur[part]
    return cur


TOKEN = re.compile(r"\s*(?:(?P<str>'[^']*')|(?P<num>\d+(?:\.\d+)?)|(?P<op>==|!=|>=|<=|\|\||&&|[!?:()\[\]{},.<>+\-*/%])|(?P<id>[A-Za-z_][A-Za-z0-9_]*))")


def arith(op, l, r):
    """+ - * / % as the kernel computes them: texts concatenate, two whole numbers stay whole (/ and % truncate toward
    zero, as Go), anything else is a double."""
    if op == "+" and isinstance(l, str) and isinstance(r, str):
        return l + r
    if any(isinstance(x, (bool, str)) or x is None for x in (l, r)):
        raise ValueError(f"no such overload: {l!r} {op} {r!r}")
    if isinstance(l, int) and isinstance(r, int):
        if op in ("/", "%") and r == 0:
            raise ValueError("division by zero")
        q = abs(l) // abs(r) * (1 if (l >= 0) == (r >= 0) else -1)
        return {"+": l + r, "-": l - r, "*": l * r, "/": q, "%": l - r * q}[op]
    l, r = float(l), float(r)
    return {"+": l + r, "-": l - r, "*": l * r, "/": l / r, "%": __import__("math").fmod(l, r)}[op]


def convert(fn, v):
    """int(), double() and string() as the kernel's CEL converts (kernel/internal/cel/eval.go); an error is a
    ValueError, which the kernel turns into a null emit."""
    if fn == "int":
        if isinstance(v, bool):
            return int(v)
        if isinstance(v, int):
            return v
        if isinstance(v, float):
            return int(v)
        if isinstance(v, str) and re.fullmatch(r"[+-]?[0-9]+", v):
            return int(v)
        raise ValueError(f"cannot convert {v!r} to int")
    if fn == "double":
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
        if isinstance(v, str):
            try:
                return float(v)
            except ValueError:
                pass
        raise ValueError(f"cannot convert {v!r} to double")
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, (int, str)):
        return str(v)
    raise ValueError(f"cannot convert {v!r} to string")


TEXT_METHODS = ("endsWith", "startsWith", "contains", "matches", "replace", "split", "substring", "trim", "indexOf",
                "lastIndexOf", "lowerAscii", "upperAscii")


def text_method(name, s, a):
    """The kernel's text methods (CEL strings extension names, contract 0087 §1); a receiver that is not text is an
    error, as in the kernel."""
    if not isinstance(s, str):
        raise ValueError(f"{name}() on {s!r}")
    if name == "split":
        if len(a) > 1:
            n = a[1]
            return [] if n == 0 else (s.split(a[0]) if n < 0 else s.split(a[0], n - 1))
        return list(s) if a[0] == "" else s.split(a[0])
    if name == "substring":
        end = a[1] if len(a) > 1 else len(s)
        if a[0] < 0 or end > len(s) or a[0] > end:
            raise ValueError(f"substring({a}) out of range of {s!r}")
        return s[a[0]:end]
    return {"endsWith": lambda: s.endswith(a[0]), "startsWith": lambda: s.startswith(a[0]),
            "contains": lambda: a[0] in s, "matches": lambda: re.search(a[0], s) is not None,
            "replace": lambda: s.replace(a[0], a[1]), "trim": lambda: s.strip(), "indexOf": lambda: s.find(a[0]),
            "lastIndexOf": lambda: s.rfind(a[0]), "lowerAscii": lambda: s.lower(), "upperAscii": lambda: s.upper()}[name]()


def kernel_fn(fn, a):
    """sha256 (null for null or ''), now (RFC 3339 UTC), epoch (RFC 3339 or a date to Unix seconds) and timestamp
    (Unix seconds to RFC 3339 UTC), as kernel/internal/cel computes them."""
    import datetime
    import hashlib
    if fn == "sha256":
        return None if a[0] in (None, "") else hashlib.sha256(str(a[0]).encode()).hexdigest()
    if fn == "now":
        return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    if fn == "epoch":
        v = a[0]
        if v in (None, ""):
            return None
        t = datetime.datetime.fromisoformat(v.replace("Z", "+00:00")) if "T" in v else datetime.datetime.fromisoformat(v + "T00:00:00+00:00")
        return int(t.timestamp())
    v = a[0]
    return None if v in (None, "") else datetime.datetime.fromtimestamp(int(float(v)), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def evaluate(expr, doc):
    """A CEL subset, enough for emit and output: field paths (body and response are the payload itself), 'strings',
    numbers, true/false/null, == != > < >= <=, !, || and && (short-circuit), a ? b : c, 'key' in path, x in [list],
    list[i], size(x), + on texts, + - * / % on numbers (whole numbers divide toward zero, as Go), int(x), double(x) and
    string(x) as the kernel converts (int('20000.00') is an error, double('20000.00') is 20000.0, string(20000.0) is
    '20000', string(null) is ''), the text methods endsWith, startsWith, contains, matches, replace, split, substring,
    trim, indexOf, lastIndexOf, lowerAscii and upperAscii (rangka-os contract 0087 §1), the list macros filter, exists
    and all, list.map(x, expr), the answer metadata `http`, map literals {'k': expr}, and the functions sha256 (lower-case hex), now, epoch and timestamp (Unix seconds and RFC 3339 UTC, as
    the kernel's CEL). A quoted text takes CEL's backslash escapes (a backslash before any character keeps that character).

    `http` (rangka-os contract 0087 §2) is the answer's metadata, read from the fixture's own `http` key
    ({"status": 200, "headers": {"x-wp-totalpages": "3"}, "links": {"next": "https://..."}}: header names in lower case),
    never from the answer's fields. A fixture that needs it is an envelope {"response": <the answer>, "http": {...}}: the
    kernel binds `response` to the body alone, and a bare list cannot carry a key.

    A path that is not in the fixture fails only if it is evaluated, as in CEL."""
    toks, pos = [], 0
    while pos < len(expr):
        m = TOKEN.match(expr, pos)
        if not m or m.end() == pos:
            if expr[pos:].strip() == "":
                break
            raise ValueError(f"outside the checked subset: {expr}")
        pos = m.end()
        toks.append((m.lastgroup, m.group(m.lastgroup)))
    toks.append(("end", ""))
    i = 0
    scope = []  # macro variables (filter, exists, all, map), innermost last

    def unquote(v):
        return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), v)

    def peek():
        return toks[i][1] if toks[i][0] in ("op", "id") else None

    def take(want=None):
        nonlocal i
        kind, val = toks[i]
        if want is not None and (kind not in ("op", "id") or val != want):
            raise ValueError(f"outside the checked subset: {expr}")
        i += 1
        return kind, val

    # every node is a thunk, so that only the evaluated branch reads the fixture
    def ternary():
        c = or_()
        if peek() == "?":
            take()
            a = ternary()
            take(":")
            b = ternary()
            return lambda: a() if c() else b()
        return c

    def or_():
        left = and_()
        while peek() == "||":
            take()
            l, r = left, and_()
            left = (lambda l, r: lambda: bool(l()) or bool(r()))(l, r)
        return left

    def and_():
        left = not_()
        while peek() == "&&":
            take()
            l, r = left, not_()
            left = (lambda l, r: lambda: bool(l()) and bool(r()))(l, r)
        return left

    def not_():
        if peek() == "!":
            take()
            x = not_()
            return lambda: not x()
        return cmp_()

    def cmp_():
        left = add()
        op = peek()
        if op in ("==", "!=", ">", "<", ">=", "<=", "in"):
            take()
            right = add()
            return {"==": lambda: left() == right(), "!=": lambda: left() != right(), ">": lambda: left() > right(),
                    "<": lambda: left() < right(), ">=": lambda: left() >= right(), "<=": lambda: left() <= right(),
                    "in": lambda: left() in right()}[op]
        return left

    def add():
        left = mul()
        while peek() in ("+", "-"):
            op = take()[1]
            l, r = left, mul()
            left = (lambda l, r, op: lambda: arith(op, l(), r()))(l, r, op)
        return left

    def mul():
        left = postfix()
        while peek() in ("*", "/", "%"):
            op = take()[1]
            l, r = left, postfix()
            left = (lambda l, r, op: lambda: arith(op, l(), r()))(l, r, op)
        return left

    def args():
        out = []
        take("(")
        while peek() != ")":
            out.append(ternary())
            if peek() == ",":
                take()
        take(")")
        return out

    def postfix():
        kind, val = take()
        if kind == "str":
            node = (lambda v: lambda: v)(unquote(val[1:-1]))
        elif kind == "num":
            node = (lambda v: lambda: v)(float(val) if "." in val else int(val))
        elif kind == "op" and val == "(":
            node = ternary()
            take(")")
        elif kind == "op" and val == "[":
            items = []
            while peek() != "]":
                items.append(ternary())
                if peek() == ",":
                    take()
            take("]")
            node = lambda: [x() for x in items]
        elif kind == "op" and val == "{":
            pairs = []
            while peek() != "}":
                k = ternary()
                take(":")
                pairs.append((k, ternary()))
                if peek() == ",":
                    take()
            take("}")
            node = lambda: {k(): v() for k, v in pairs}
        elif kind == "id" and val in ("true", "false", "null"):
            node = (lambda v: lambda: v)({"true": True, "false": False, "null": None}[val])
        elif kind == "id" and val == "size" and peek() == "(":
            a = args()
            node = lambda: len(a[0]())
        elif kind == "id" and val in ("int", "double", "string") and peek() == "(":
            a = args()
            node = (lambda fn, a: lambda: convert(fn, a[0]()))(val, a)
        elif kind == "id" and val in ("sha256", "now", "epoch", "timestamp") and peek() == "(":
            a = args()
            node = (lambda fn, a: lambda: kernel_fn(fn, [x() for x in a]))(val, a)
        elif kind == "id":
            def root(name=val):
                for frame in reversed(scope):
                    if name in frame:
                        return frame[name]
                if name == "http":
                    if not isinstance(doc, dict) or not isinstance(doc.get("http"), dict):
                        raise KeyError("http (the fixture has no `http` key)")
                    return doc["http"]
                # the kernel binds body (a trigger) or response (an action) to the whole payload, then each top-level
                # field by its name, so a payload's own `response` field wins (DOKU Checkout answers {response: ...})
                if name in ("body", "response") and name not in doc:
                    return doc
                if name not in doc:
                    raise KeyError(name)
                return doc[name]
            node = root
        else:
            raise ValueError(f"outside the checked subset: {expr}")
        while True:
            if peek() == ".":
                take()
                _, name = take()
                if peek() == "(" and name in ("filter", "exists", "all", "map"):
                    take("(")
                    _, var = take()
                    take(",")
                    pred, recv = ternary(), node
                    take(")")
                    node = (lambda recv, name, var, pred: lambda: macro(name, var, pred, recv()))(recv, name, var, pred)
                elif peek() == "(":
                    a, recv = args(), node
                    if name not in TEXT_METHODS:
                        raise ValueError(f"outside the checked subset: {expr}")
                    node = (lambda recv, name, a: lambda: text_method(name, recv(), [x() for x in a]))(recv, name, a)
                else:
                    def field(recv=node, name=name):
                        v = recv()
                        if not isinstance(v, dict) or name not in v:
                            raise KeyError(name)
                        return v[name]
                    node = field
            elif peek() == "[":
                take()
                idx, recv = ternary(), node
                take("]")
                node = (lambda recv, idx: lambda: recv()[idx()])(recv, idx)
            else:
                return node

    def macro(name, var, pred, items):
        if not isinstance(items, list):
            raise ValueError(f"{name}() needs a list")
        out = []
        for x in items:
            scope.append({var: x})
            try:
                out.append((x, pred() if name == "map" else bool(pred())))
            finally:
                scope.pop()
        if name == "map":
            return [v for _, v in out]
        if name == "filter":
            return [x for x, ok in out if ok]
        return any(ok for _, ok in out) if name == "exists" else all(ok for _, ok in out)

    tree = ternary()
    if toks[i][0] != "end":
        raise ValueError(f"outside the checked subset: {expr}")
    return tree()


def check(name):
    errs, n = [], 0
    spec = yaml.safe_load(open(os.path.join(ROOT, name, "connector.rk")))
    fx = os.path.join(ROOT, name, "fixtures")
    expect = json.load(open(os.path.join(fx, "expect.json"))) if os.path.exists(os.path.join(fx, "expect.json")) else {}
    # every expect.json key must name a fixture file, or its values are never compared
    for k in expect:
        if not os.path.exists(os.path.join(fx, k)):
            errs.append(f"expect.json: {k} names no fixture file (keys are file names, e.g. {k}.json)")
    auth = {f["name"] for f in (spec.get("auth") or {}).get("fields", [])}
    settings = {f["name"] for f in spec.get("settings", [])}

    def mapping(kind, unit, emits, files):
        nonlocal n
        if not files:
            errs.append(f"{kind} {unit}: no fixture")
        for f in files:
            doc = json.load(open(f))
            base = os.path.basename(f)
            if isinstance(doc, dict) and "http" in doc:
                # the answer's metadata (contract 0087 §2): a 2xx status, lower-case header names with text values, Link rels
                h = doc["http"]
                bad = (not isinstance(h, dict) or not isinstance(h.get("status"), int) or not 200 <= h["status"] < 300
                       or not isinstance(h.get("headers", {}), dict) or any(k != k.lower() or not isinstance(v, str) for k, v in h.get("headers", {}).items())
                       or not isinstance(h.get("links", {}), dict) or "set-cookie" in h.get("headers", {}))
                n += 1
                if bad:
                    errs.append(f"{base}: `http` needs status (2xx), headers (lower-case names, text values, no set-cookie) and links (rel to URL)")
            got = {}
            for key, val in emits.items():
                n += 1
                val = str(val)
                try:
                    got[key] = resolve(doc, val) if PATH.match(val) else evaluate(val, doc)
                except KeyError as e:
                    # a field the payload leaves out: the kernel emits null, allowed where expect.json pins null
                    if key in expect.get(base, {}) and expect[base][key] is None:
                        got[key] = None
                        continue
                    errs.append(f"{base}: {key} = {val}: no such field {e}")
                    continue
                except (ValueError, TypeError, IndexError) as e:
                    errs.append(f"{base}: {key} = {val}: {e}")
                    continue
                if got[key] is MISSING:
                    # a field a payload may leave out is pinned to null in expect.json (the kernel emits null)
                    if key in expect.get(base, {}) and expect[base][key] is None:
                        got[key] = None
                    else:
                        errs.append(f"{base}: {key} = {val}: no such field")
            for key, want in expect.get(base, {}).items():
                n += 1
                if key not in got:
                    errs.append(f"{base}: expect.json names {key}, which {unit} does not emit")
                elif got[key] != want:
                    errs.append(f"{base}: {key} = {got[key]!r}, want {want!r}")

    outputs = {a["name"]: set((a.get("output") or {}).keys()) for a in spec.get("actions", [])}
    units = [u["name"] for u in spec.get("triggers", []) + spec.get("actions", [])]

    def owner(f):
        """The trigger or action a fixture belongs to: the longest name it is (<name>.json) or starts (<name>_<case>)."""
        stem = os.path.basename(f)[:-len(".json")]
        hits = [u for u in units if stem == u or stem.startswith(u + "_")]
        return max(hits, key=len) if hits else None
    for t in spec.get("triggers", []):
        files = sorted(glob.glob(os.path.join(fx, t["name"] + ".json")) + glob.glob(os.path.join(fx, t["name"] + "_*.json")))
        # a trigger with confirm: (rangka-os contract 0002): its fixture is the body plus `confirmed`, the confirm
        # action's mapped output as the kernel hands it to emit; it holds that action's outputs, no other key
        cf = (t.get("confirm") or {}).get("action")
        if cf:
            if cf not in outputs:
                errs.append(f"trigger {t['name']}: confirm action {cf} is not declared")
            for f in files:
                n += 1
                got = json.load(open(f)).get("confirmed")
                if not isinstance(got, dict):
                    errs.append(f"{os.path.basename(f)}: a confirmed trigger's fixture needs `confirmed` ({cf}'s output)")
                elif set(got) != outputs.get(cf, set()):
                    errs.append(f"{os.path.basename(f)}: confirmed keys {sorted(got)} are not {cf}'s outputs {sorted(outputs.get(cf, set()))}")
        mapping("trigger", t["name"], t.get("emit", {}), files)
    for a in spec.get("actions", []):
        inputs = {i["name"] for i in a.get("input", [])}
        text = json.dumps(a.get("request", {})) + " " + json.dumps(a.get("idempotency", "")) + " " + json.dumps([i.get("default", "") for i in a.get("input", [])])
        for kind, names, declared in (("input", re.findall(r"input\.([a-z_][a-z0-9_]*)", text), inputs),
                                      ("auth", re.findall(r"auth\.([a-z_][a-z0-9_]*)", text), auth),
                                      ("settings", re.findall(r"settings\.([a-z_][a-z0-9_]*)", text), settings)):
            for x in sorted(set(names) - declared):
                errs.append(f"action {a['name']}: {kind}.{x} is not declared")
        if a.get("output"):
            mapping("action", a["name"], a["output"], [f for f in sorted(glob.glob(os.path.join(fx, a["name"] + ".json")) + glob.glob(os.path.join(fx, a["name"] + "_*.json")))
                                                       if owner(f) == a["name"]])
    # a mail connector (rangka-os contract 0068): the mail: block reads declared auth fields only, and the answer of a
    # mail: fetch action (<action>.json) holds messages and a cursor, each message with every field the poll trigger
    # that sends it emits from item
    for x in sorted(set(re.findall(r"auth\.([a-z_][a-z0-9_]*)", json.dumps(spec.get("mail") or {}))) - auth):
        errs.append(f"mail: auth.{x} is not declared")
    for a in spec.get("actions", []):
        if a.get("mail") != "fetch":
            continue
        for f in sorted(glob.glob(os.path.join(fx, a["name"] + ".json"))):
            doc = json.load(open(f))
            n += 1
            if not isinstance(doc.get("messages"), list) or not isinstance(doc.get("cursor"), str):
                errs.append(f"{os.path.basename(f)}: a fetch answer has messages (a list) and cursor (a text)")
                continue
            for t in spec.get("triggers", []):
                if t.get("action") != a["name"]:
                    continue
                for i, m in enumerate(doc["messages"]):
                    for key, val in (t.get("emit") or {}).items():
                        n += 1
                        if PATH.match(str(val)) and str(val).startswith("item.") and resolve({"item": m}, str(val)) is MISSING:
                            errs.append(f"{os.path.basename(f)}: messages[{i}] has no {str(val)[5:]} (emit {key})")
    for t in spec.get("triggers", []):
        for k, v in (t.get("verify") or {}).items():
            for x in re.findall(r"auth\.([a-z_][a-z0-9_]*)", str(v)):
                if x not in auth:
                    errs.append(f"trigger {t['name']}: verify reads auth.{x}, not declared")
    return n, errs


def main():
    names = sys.argv[1:] or sorted(os.path.basename(os.path.dirname(d)) for d in glob.glob(os.path.join(ROOT, "*", "fixtures")))
    bad = 0
    for name in names:
        n, errs = check(name)
        for e in errs:
            print(f"FAIL  {name}: {e}")
        print(f"{name}: {n} checks, {len(errs)} failed")
        bad += len(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
