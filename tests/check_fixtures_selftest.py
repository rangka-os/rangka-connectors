#!/usr/bin/env python3
"""Self-test of the evaluator in check_fixtures.py for the parts that follow rangka-os contract 0087 (stdlib only).

    python3 tests/check_fixtures_selftest.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_fixtures import evaluate  # noqa: E402

DOC = {
    "response": [{"id": 1}, {"id": 2}],
    "http": {"status": 200,
             "headers": {"x-wp-totalpages": "3", "operation-location": "https://x/y"},
             "links": {"next": "https://shop.example/wp-json/wc/v3/orders?page=2"}},
}
OK = [
    ("int(http.headers['x-wp-totalpages'])", 3),
    ("http.links.next", "https://shop.example/wp-json/wc/v3/orders?page=2"),
    ("http.status == 200", True),
    ("http.headers['operation-location']", "https://x/y"),
    ("size(response)", 2),
    ("int(2.9)", 2),
    ("int(true)", 1),  # the kernel converts a bool (kernel/internal/cel/eval.go)
]
FAIL = [
    "int('3.5')",
    "int(' 3')",
    "int(null)",
    "http.headers['etag']",   # a header the answer does not carry: an error, the kernel leaves the output null
    "http.links.prev",
]
bad = 0
for expr, want in OK:
    got = evaluate(expr, DOC)
    if got != want or type(got) is not type(want):
        print(f"FAIL  {expr}: got {got!r}, want {want!r}")
        bad += 1
for expr in FAIL:
    try:
        print(f"FAIL  {expr}: expected an error, got {evaluate(expr, DOC)!r}")
        bad += 1
    except (KeyError, ValueError):
        pass
# `http` is the metadata key: a fixture without it cannot read http, and an answer field named http is not it
for doc in ({"a": 1}, {"response": {"http": {"status": 200}}}):
    try:
        evaluate("http.status", doc)
        print(f"FAIL  http.status read from {doc!r}")
        bad += 1
    except (KeyError, ValueError):
        pass
print(f"check_fixtures_selftest: {len(OK) + len(FAIL) + 2} checks, {bad} failed")
sys.exit(1 if bad else 0)
