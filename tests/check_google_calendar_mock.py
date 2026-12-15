#!/usr/bin/env python3
"""Check google_calendar/mock/google_calendar_mock.py against the connector's own manifest, as the two-way appointment
sync uses it (rangka-apps module calendar_sync): a booking goes in with create_event built from connector.rk (the
caller's event id, rangka_ref in the private extended properties, Jakarta times), the same id again is refused as a
duplicate, and what a person changes in Calendar (a new event, a move, a deletion) comes back through poll_events and
the event_changed trigger's paging and sync token, each event with exactly the trigger's emit keys. Also: update_event
and delete_event from the manifest, the privateExtendedProperty search, an expired sync token answering 410 (the
manifest resets the cursor), the bearer refused, /calls without the token, dummy tokens only.
Needs PyYAML (as tests/check_fixtures.py does); no network beyond 127.0.0.1.

    python3 tests/check_google_calendar_mock.py
"""
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "google_calendar", "mock"))
import google_calendar_mock as m  # noqa: E402

SPEC = yaml.safe_load(open(os.path.join(ROOT, "google_calendar", "connector.rk")))
TOKEN, CAL = "dummy-gcal-check", "salon@contoh.test"
fails = []


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else f"  {str(detail)[:400]}"))
    if not cond:
        fails.append(name)


DROP = object()


def render(action, auth, inp):
    """Build an action's request from the manifest the way the kernel does: {auth.x} and {input.x} placeholders; a
    string that is exactly one placeholder keeps its value's type; a placeholder with no value drops the key; an input
    default (a CEL literal) fills a missing input."""
    act = next(a for a in SPEC["actions"] if a["name"] == action)
    inp = dict(inp)
    for f in act.get("input") or []:
        if f["name"] not in inp and "default" in f:
            inp[f["name"]] = yaml.safe_load(f["default"]) if isinstance(f["default"], str) else f["default"]
            if isinstance(inp[f["name"]], str):
                inp[f["name"]] = inp[f["name"]].strip("'")
        if f.get("required") and f["name"] not in inp:
            raise KeyError(f["name"])
    vals = {**{f"auth.{k}": v for k, v in auth.items()}, **{f"input.{k}": v for k, v in inp.items()}}

    def sub(v, path=False):
        if isinstance(v, str):
            one = re.fullmatch(r"\{([a-z_.]+)\}", v)
            if one and not path:
                return vals.get(one.group(1), DROP)
            return re.sub(r"\{([a-z_.]+)\}", lambda mm: urllib.parse.quote(str(vals[mm.group(1)]), safe="") if path else str(vals[mm.group(1)]), v)
        if isinstance(v, dict):
            out = {k: sub(x) for k, x in v.items()}
            return {k: x for k, x in out.items() if x is not DROP}
        return v

    req = act["request"]
    url = sub(req["url"].replace("https://www.googleapis.com", ""), path=True)
    query = sub(req.get("query") or {})
    body = sub(req["body"]) if "body" in req else None
    headers = sub(req.get("headers") or {})
    return req["method"], url + ("?" + urllib.parse.urlencode(query) if query else ""), headers, body, act


def emit(trigger, item):
    """The trigger's emit over one item: paths (item.a.b, null when absent) and the one comparison it uses."""
    out = {}
    for name, expr in trigger["emit"].items():
        mm = re.fullmatch(r"(item(?:\.[A-Za-z_]+)+)(?: == '([a-z]+)')?", expr)
        assert mm, expr
        v = item
        for p in mm.group(1).split(".")[1:]:
            v = v.get(p) if isinstance(v, dict) else None
        out[name] = (v == mm.group(2)) if mm.group(2) else v
    return out


def main():
    srv, cal = m.make_server(0, TOKEN, CAL)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    auth = {"access_token": TOKEN, "calendar_id": CAL}

    def call(method, url, headers=None, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, json.loads(raw) if raw else None

    def act(name, inp, token=None):
        method, url, headers, body, a = render(name, {**auth, "access_token": token or TOKEN}, inp)
        return call(method, url, headers, body)

    trig = next(t for t in SPEC["triggers"] if t["name"] == "event_changed")
    poll = next(a for a in SPEC["actions"] if a["name"] == trig["action"])
    retry_on = set(next(a for a in SPEC["actions"] if a["name"] == "create_event")["retry"].get("on")
                   or next(a for a in SPEC["actions"] if a["name"] == "create_event")["retry"][True])

    def run_poll(cursor):
        """One poll as the kernel runs the trigger: input from cursor and page, follow next, keep the new cursor."""
        events, page = [], None
        for _ in range(20):
            inp = {k: v for k, v in (("sync_token", cursor), ("page_token", page)) if v}
            st, out = act(trig["action"], inp)
            if st != 200:
                return st, out, events, cursor
            mapped = {k: out.get(v) for k, v in poll["output"].items()}
            events += [emit(trig, it) for it in mapped["items"] or []]
            page = mapped.get(trig["next"])
            if not page:
                return st, out, events, mapped.get(trig["cursor"]) or cursor
        return 0, None, events, cursor

    # 1. the manifest and the mock agree on the calls the sync uses
    check("event_changed polls poll_events with the sync token as cursor and the page token as page",
          trig["via"] == "poll" and trig["input"] == {"sync_token": "cursor", "page_token": "page"} and trig["cursor"] == "next_sync_token"
          and trig["next"] == "next_page_token" and trig["for_each"] == "items[]")
    check("an expired sync token (410) resets the cursor", SPEC["experimental"]["on_error"]["list_events"] == {"status": 410, "reset_cursor": True})

    # 2. a booking goes in, as module calendar_sync sends it
    eid = "rk" + "0a1b2c3d4e5f60718293a4b5c6d7e8f9"
    booking = {"event_id": eid, "summary": "Ayu Contoh: Potong rambut", "description": "JNJ-2026-00012 di Salon Dago",
               "start": {"dateTime": "2026-12-17T10:00:00+07:00", "timeZone": "Asia/Jakarta"},
               "end": {"dateTime": "2026-12-17T10:45:00+07:00", "timeZone": "Asia/Jakarta"},
               "extended_properties": {"private": {"rangka_ref": "JNJ-2026-00012"}}}
    st, out = act("create_event", booking)
    check("create_event built from the manifest answers the event", st == 200 and out.get("id") == eid and out.get("status") == "confirmed", (st, out))
    outputs = next(a for a in SPEC["actions"] if a["name"] == "create_event")["output"]
    check("every create_event output is in the answer", all(v in out for v in outputs.values()), out)
    check("the event went to the owner's calendar with the Jakarta times and rangka_ref",
          cal.events[eid]["start"]["dateTime"] == "2026-12-17T10:00:00+07:00" and cal.events[eid]["extendedProperties"]["private"]["rangka_ref"] == "JNJ-2026-00012")
    st, out = act("create_event", booking)
    check("the same event id again is 409 duplicate, not retried", st == 409 and out["error"]["errors"][0]["reason"] == "duplicate" and st not in retry_on, (st, out))
    check("create_event's idempotency is the event id", next(a for a in SPEC["actions"] if a["name"] == "create_event")["idempotency"] == "input.event_id")
    st, out = act("create_event", dict(booking, event_id="RK-Not-Base32"))
    check("an id outside a-v0-9 is 400 invalid", st == 400 and out["error"]["errors"][0]["reason"] == "invalid", (st, out))
    st, out = act("create_event_with_meet", dict(booking, event_id="rkmeet0001", extended_properties={"private": {"rangka_ref": "JNJ-2026-00013"}}))
    check("create_event_with_meet answers a pending conference first", st == 200 and out["conferenceData"]["createRequest"]["status"]["statusCode"] == "pending"
          and "hangoutLink" not in out, out)
    st, out = act("list_events", {"private_extended_property": "rangka_ref=JNJ-2026-00012"})
    check("list_events finds the booking's event by rangka_ref (the check before inserting again)",
          st == 200 and [e["id"] for e in out["items"]] == [eid], (st, out))

    # 3. the first poll reads every event once, in pages, and keeps the sync token
    for i in range(3):
        call("POST", "/simulate/create", body={"summary": f"Acara lain {i}", "start": {"date": "2026-12-20"}, "end": {"date": "2026-12-21"}})
    st, out = call("GET", f"/calendar/v3/calendars/primary/events?maxResults=2", {"Authorization": "Bearer " + TOKEN})
    check("a page of 2 has nextPageToken and no nextSyncToken", st == 200 and len(out["items"]) == 2 and out.get("nextPageToken") and "nextSyncToken" not in out, out)
    st, out, first, cursor = run_poll(None)
    check("the first poll reads every live event once", st == 200 and len(first) == 5 and len({e["event_id"] for e in first}) == 5, (st, first))
    check("every event carries exactly the trigger's emit keys", all(set(e) == set(trig["emit"]) for e in first), first[:1])
    ours = next((e for e in first if e["event_id"] == eid), {})
    check("Rangka's event comes back with its rangka_ref, times and not cancelled",
          ours.get("rangka_ref") == "JNJ-2026-00012" and ours.get("start_at") == "2026-12-17T10:00:00+07:00" and ours.get("cancelled") is False
          and ours.get("time_zone") == "Asia/Jakarta" and ours.get("etag"), ours)
    allday = next((e for e in first if e["summary"] == "Acara lain 0"), {})
    check("an all-day event has start_date and no start_at", allday.get("start_date") == "2026-12-20" and allday.get("start_at") is None, allday)
    check("the poll kept a sync token", bool(cursor))
    st, out, again, cursor2 = run_poll(cursor)
    check("a poll with nothing changed reads nothing", st == 200 and again == [], again)

    # 4. what a person does in Calendar comes back on the next poll
    st, made = call("POST", "/simulate/create", body={"summary": "Booking lewat telepon: Bima", "start": {"dateTime": "2026-12-18T13:00:00+07:00", "timeZone": "Asia/Jakarta"},
                                                      "end": {"dateTime": "2026-12-18T14:00:00+07:00", "timeZone": "Asia/Jakarta"},
                                                      "attendees": [{"email": "bima@contoh.test"}]})
    call("POST", f"/simulate/move/{eid}", body={"start": {"dateTime": "2026-12-17T11:00:00+07:00", "timeZone": "Asia/Jakarta"},
                                                "end": {"dateTime": "2026-12-17T11:45:00+07:00", "timeZone": "Asia/Jakarta"}})
    other = next(e["event_id"] for e in first if e["summary"] == "Acara lain 1")
    call("POST", f"/simulate/cancel/{other}")
    st, out, changes, cursor3 = run_poll(cursor2)
    by = {e["event_id"]: e for e in changes}
    check("the next poll reads the three changes only", st == 200 and set(by) == {made["id"], eid, other}, changes)
    check("an event made in Calendar has no rangka_ref, its time and attendees",
          by.get(made["id"], {}).get("rangka_ref") is None and by[made["id"]]["start_at"] == "2026-12-18T13:00:00+07:00"
          and by[made["id"]]["attendees"] == [{"email": "bima@contoh.test"}], by.get(made["id"]))
    check("the moved booking keeps rangka_ref, has the new time and a new etag",
          by.get(eid, {}).get("rangka_ref") == "JNJ-2026-00012" and by[eid]["start_at"] == "2026-12-17T11:00:00+07:00" and by[eid]["etag"] != ours.get("etag"), by.get(eid))
    check("a deletion is cancelled with only its id and etag", by.get(other, {}).get("cancelled") is True and by[other]["summary"] is None
          and by[other]["etag"] and by[other]["rangka_ref"] is None, by.get(other))
    check("every change carries exactly the emit keys", all(set(e) == set(trig["emit"]) for e in changes))

    # 5. Rangka cancels its booking: update_event status cancelled (or delete_event), seen as a deletion
    st, out = act("update_event", {"event_id": eid, "status": "cancelled"})
    check("update_event status cancelled from the manifest -> 200", st == 200, (st, out))
    st, out, changes, cursor4 = run_poll(cursor3)
    check("the next poll sees the booking cancelled", [(e["event_id"], e["cancelled"]) for e in changes] == [(eid, True)], changes)
    st, out = act("update_event", {"event_id": eid, "summary": "x"})
    check("patching a deleted event is 410 deleted", st == 410 and out["error"]["errors"][0]["reason"] == "deleted", (st, out))
    st, out = act("delete_event", {"event_id": "rkmeet0001"})
    check("delete_event from the manifest -> 204", st == 204 and out is None, (st, out))
    st, out = act("list_events", {"event_id": None, "show_deleted": "true"})
    check("showDeleted lists the deleted ones too", st == 200 and {"rkmeet0001", eid} <= {e["id"] for e in out["items"] if e["status"] == "cancelled"}, out)

    # 6. an expired sync token, refused combinations, the bearer
    call("POST", "/simulate/expire_sync")
    st, out, _, _ = run_poll(cursor4)
    check("an expired sync token is 410 fullSyncRequired", st == 410 and out["error"]["errors"][0]["reason"] == "fullSyncRequired", (st, out))
    st, out, again, _ = run_poll(None)
    check("after a reset the poll reads every live event again (three are deleted by now)", st == 200 and len(again) == 3 and not any(e["cancelled"] for e in again), again)
    st, out = act("list_events", {"sync_token": cursor4, "time_min": "2026-12-01T00:00:00Z"})
    check("timeMin with a sync token is 400", st == 400, (st, out))
    st, out = act("create_event", dict(booking, event_id="rkwrongbearer"), token="dummy-other-token")
    check("a wrong bearer is 401 authError", st == 401 and out["error"]["errors"][0]["reason"] == "authError", (st, out))
    st, out = call("GET", "/calendar/v3/calendars/lain@contoh.test/events", {"Authorization": "Bearer " + TOKEN})
    check("another calendar is 404", st == 404, (st, out))
    st, out = call("GET", "/calls")
    check("/calls never shows the bearer", TOKEN not in json.dumps(out) and any(c["authorization"] == "REDACTED" for c in out["calls"]))
    for bad in ("ya29.real-looking", "s3cr3t"):
        try:
            m.make_server(0, bad)
            check("a token that is not a dummy is refused", False, bad)
        except ValueError:
            check("a token that is not a dummy is refused", True)

    srv.shutdown()
    print(f"\n{len(fails)} failed" if fails else "\nall checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
