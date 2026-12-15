#!/usr/bin/env python3
"""A local stand-in for the Google Calendar API v3 (events of one or more calendars), for demos and tests of connector
`google_calendar` and of the two-way appointment sync in rangka-apps (module calendar_sync) without a Google account.

    GOOGLE_CALENDAR_MOCK_TOKEN=dummy-gcal-token python3 google_calendar/mock/google_calendar_mock.py serve --port 8941 \
        [--calendar salon@contoh.test]

Dummy tokens only: the mock listens on 127.0.0.1 only, reads the bearer it accepts from GOOGLE_CALENDAR_MOCK_TOKEN (not
argv, which `ps` shows) and refuses one that does not say it is a dummy (a part "dummy" or "test" between - _ or .). It
never prints the token.

Every /calendar/v3 call needs `Authorization: Bearer <token>` (else 401 authError "Invalid Credentials", Google's error
envelope {"error": {"code", "message", "errors": [{"domain", "reason", "message"}], "status"}}). The calendar in the path
is `primary` or the --calendar address (both name the same calendar); any other is 404 notFound. Answers follow
https://developers.google.com/workspace/calendar/api/v3/reference/events and the sync guide
(https://developers.google.com/workspace/calendar/api/guides/sync):
- POST   /calendar/v3/calendars/<cal>/events            insert. `id` chosen by the caller must be 5 to 1024 of a-v and 0-9
                                                          (else 400 invalid "Invalid resource id value."); an id already
                                                          used in the calendar, also by a deleted event, is 409 duplicate
                                                          "The requested identifier already exists."; no id: one is made.
                                                          start and end are required (400 required "Missing time.").
                                                          conferenceDataVersion=1 with conferenceData.createRequest gives a
                                                          pending conference and, on the next read, a Meet link.
- PATCH  /calendar/v3/calendars/<cal>/events/<id>       the fields sent replace the old ones (attendees as a whole list);
                                                          status cancelled deletes the event, as Google does
- DELETE /calendar/v3/calendars/<cal>/events/<id>       204; a deleted event answers 410 deleted on a second delete
- GET    /calendar/v3/calendars/<cal>/events            list. Without syncToken: every live event (showDeleted=true adds
                                                          the cancelled ones), timeMin/timeMax by end/start, q in the
                                                          summary, privateExtendedProperty=k=v. With syncToken: only what
                                                          changed since that token, deletions included as {kind, etag, id,
                                                          status: cancelled}; timeMin, timeMax, q, privateExtendedProperty
                                                          or showDeleted=false with it is 400 invalid; an unknown or expired
                                                          token is 410 fullSyncRequired. maxResults (default 250, at most
                                                          2500) pages with nextPageToken; only the last page carries
                                                          nextSyncToken.
- GET    /calls                                         every request, the bearer masked, for tests
- POST   /simulate/create   {summary, start, end, description?, location?, attendees?}  a person adds an event in Calendar
- POST   /simulate/move/<id>   {start, end}             a person drags an event to another time
- POST   /simulate/cancel/<id>                          a person deletes an event
- POST   /simulate/expire_sync                          every sync token issued so far expires (the next sync read is 410)
Times are kept as sent; `updated` is the mock's clock in UTC. Synthetic data only. Stdlib only.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ID_RE = re.compile(r"^[a-v0-9]{5,1024}$")
ALPHABET = "abcdefghijklmnopqrstuv0123456789"
PATCHABLE = ("summary", "description", "location", "start", "end", "attendees", "status", "extendedProperties", "colorId",
             "transparency", "visibility", "reminders")
INSERTABLE = PATCHABLE + ("id", "conferenceData", "recurrence")


def dummy_key(secret: str) -> bool:
    """True for a token that says it is a dummy: a real Google token must never reach the mock."""
    return bool(re.search(r"(^|[-_.])(dummy|test)([-_.]|$)", secret or "", re.IGNORECASE))


def rfc3339(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class GError(Exception):
    STATUS = {400: "INVALID_ARGUMENT", 401: "UNAUTHENTICATED", 404: "NOT_FOUND", 409: "ALREADY_EXISTS", 410: "GONE"}

    def __init__(self, code: int, reason: str, message: str):
        super().__init__(message)
        self.code, self.reason, self.message = code, reason, message

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message,
                          "errors": [{"domain": "global", "reason": self.reason, "message": self.message}],
                          "status": self.STATUS.get(self.code, "UNKNOWN")}}


class Calendar:
    """The mock's memory: one calendar, its events, the change sequence and the sync tokens issued."""

    def __init__(self, token: str, calendar: str = "salon@contoh.test", clock=None):
        self.token, self.calendar = token, calendar
        self.clock = clock or time.time
        self.lock = threading.RLock()
        self.events: dict[str, dict] = {}   # id -> event, deleted ones kept with status cancelled
        self.seq = 0                        # bumped on every change; an event's _seq is the change that last touched it
        self.tokens: dict[str, int] = {}    # sync token -> seq at issue
        self.calls: list[dict] = []

    # -- helpers
    def bump(self, ev: dict):
        self.seq += 1
        ev["_seq"] = self.seq
        ev["etag"] = f'"{3_400_000_000_000_000 + self.seq}"'
        ev["updated"] = rfc3339(self.clock())
        ev["sequence"] = ev.get("sequence", -1) + 1

    def public(self, ev: dict) -> dict:
        if ev["status"] == "cancelled":
            return {"kind": "calendar#event", "etag": ev["etag"], "id": ev["id"], "status": "cancelled"}
        out = {k: copy.deepcopy(v) for k, v in ev.items() if not k.startswith("_")}
        conf = ev.get("_conference")
        if conf:
            # Meet links are made asynchronously: pending on the insert answer, a link on the next read
            if conf["reads"] > 0:
                out["hangoutLink"] = conf["link"]
                out["conferenceData"] = {"createRequest": {"requestId": conf["request_id"], "status": {"statusCode": "success"},
                                                           "conferenceSolutionKey": {"type": "hangoutsMeet"}},
                                         "entryPoints": [{"entryPointType": "video", "uri": conf["link"]}],
                                         "conferenceSolution": {"key": {"type": "hangoutsMeet"}, "name": "Google Meet"},
                                         "conferenceId": conf["link"].rsplit("/", 1)[-1]}
            else:
                out["conferenceData"] = {"createRequest": {"requestId": conf["request_id"], "status": {"statusCode": "pending"},
                                                           "conferenceSolutionKey": {"type": "hangoutsMeet"}}}
            conf["reads"] += 1
        return out

    def check_cal(self, cal: str):
        if urllib.parse.unquote(cal) not in ("primary", self.calendar):
            raise GError(404, "notFound", "Not Found")

    def new_id(self) -> str:
        return "".join(secrets.choice(ALPHABET) for _ in range(26))

    # -- API
    def insert(self, body: dict, q: dict, creator: str = "") -> dict:
        unknown = [k for k in body if k not in INSERTABLE]
        if unknown:
            raise GError(400, "invalid", f"Invalid value for: {unknown[0]}")
        eid = body.get("id")
        if eid is None or eid == "":
            eid = self.new_id()
        if not isinstance(eid, str) or not ID_RE.match(eid):
            raise GError(400, "invalid", "Invalid resource id value.")
        if eid in self.events:
            raise GError(409, "duplicate", "The requested identifier already exists.")
        for k in ("start", "end"):
            t = body.get(k)
            if not isinstance(t, dict) or not (t.get("dateTime") or t.get("date")):
                raise GError(400, "required", "Missing time.")
        now = rfc3339(self.clock())
        who = creator or self.calendar
        ev = {"kind": "calendar#event", "id": eid, "status": body.get("status") or "confirmed",
              "htmlLink": f"https://www.google.com/calendar/event?eid={eid}", "created": now,
              "summary": body.get("summary") or "", "creator": {"email": who}, "organizer": {"email": self.calendar, "self": True},
              "start": body["start"], "end": body["end"], "iCalUID": f"{eid}@google.com", "reminders": {"useDefault": True},
              "eventType": "default"}
        for k in ("description", "location", "attendees", "extendedProperties", "colorId", "recurrence", "transparency", "visibility"):
            if body.get(k) not in (None, ""):
                ev[k] = body[k]
        req = ((body.get("conferenceData") or {}).get("createRequest") or {})
        if req and q.get("conferenceDataVersion") == "1":
            code = "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(10))
            ev["_conference"] = {"request_id": req.get("requestId", ""), "reads": 0,
                                 "link": f"https://meet.google.com/{code[:3]}-{code[3:7]}-{code[7:]}"}
        self.events[eid] = ev
        self.bump(ev)
        return self.public(ev)

    def get_live(self, eid: str) -> dict:
        ev = self.events.get(eid)
        if not ev:
            raise GError(404, "notFound", "Not Found")
        if ev["status"] == "cancelled":
            raise GError(410, "deleted", "Resource has been deleted")
        return ev

    def patch(self, eid: str, body: dict) -> dict:
        ev = self.get_live(eid)
        unknown = [k for k in body if k not in PATCHABLE]
        if unknown:
            raise GError(400, "invalid", f"Invalid value for: {unknown[0]}")
        for k, v in body.items():
            if v is None:
                ev.pop(k, None)
            else:
                ev[k] = v
        self.bump(ev)
        return self.public(ev)

    def delete(self, eid: str):
        ev = self.get_live(eid)
        ev["status"] = "cancelled"
        self.bump(ev)

    def list(self, q: dict) -> dict:
        try:
            max_results = int(q.get("maxResults") or 250)
        except ValueError:
            raise GError(400, "invalid", "Invalid value for: maxResults")
        if not 1 <= max_results <= 2500:
            raise GError(400, "invalid", "Invalid value for: maxResults")
        sync = q.get("syncToken") or ""
        page = q.get("pageToken") or ""
        if page:
            m = re.fullmatch(r"p(\d+)-(\d+)-(\d+)", page)   # offset, the seq the read started at, the seq it reads after
            if not m:
                raise GError(400, "invalid", "Invalid page token value.")
            offset, upto, after = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            offset, upto = 0, self.seq
            if sync:
                for bad in ("timeMin", "timeMax", "q", "privateExtendedProperty", "updatedMin", "iCalUID"):
                    if q.get(bad):
                        raise GError(400, "invalid", f"Invalid sync request: {bad} cannot be used with syncToken.")
                if q.get("showDeleted") == "false":
                    raise GError(400, "invalid", "Invalid sync request: showDeleted=false cannot be used with syncToken.")
                if sync not in self.tokens:
                    raise GError(410, "fullSyncRequired", "Sync token is no longer valid, a full sync is required.")
                after = self.tokens[sync]
            else:
                after = -1
        rows = [e for e in self.events.values() if e["_seq"] <= upto]
        if after >= 0:
            rows = [e for e in rows if e["_seq"] > after]
        else:
            if q.get("showDeleted") != "true":
                rows = [e for e in rows if e["status"] != "cancelled"]
            prop = q.get("privateExtendedProperty") or ""
            if prop:
                k, _, v = prop.partition("=")
                rows = [e for e in rows if ((e.get("extendedProperties") or {}).get("private") or {}).get(k) == v]
            if q.get("q"):
                rows = [e for e in rows if q["q"].lower() in (e.get("summary") or "").lower()]
            tmin, tmax = q.get("timeMin") or "", q.get("timeMax") or ""
            key = lambda t: (t or {}).get("dateTime") or (t or {}).get("date") or ""   # noqa: E731
            if tmin:
                rows = [e for e in rows if e["status"] == "cancelled" or key(e["end"]) > tmin]
            if tmax:
                rows = [e for e in rows if e["status"] == "cancelled" or key(e["start"]) < tmax]
        rows.sort(key=lambda e: (e["_seq"], e["id"]))
        chunk = rows[offset:offset + max_results]
        out = {"kind": "calendar#events", "etag": f'"p{upto}"', "summary": self.calendar, "updated": rfc3339(self.clock()),
               "timeZone": "Asia/Jakarta", "accessRole": "owner", "defaultReminders": [{"method": "popup", "minutes": 30}],
               "items": [self.public(e) for e in chunk]}
        if offset + max_results < len(rows):
            out["nextPageToken"] = f"p{offset + max_results}-{upto}-{after}"
        else:
            tok = "sync" + secrets.token_hex(12)
            self.tokens[tok] = upto
            out["nextSyncToken"] = tok
        return out

    # -- a person in Calendar
    def simulate(self, what: str, eid: str, body: dict) -> dict:
        if what == "create":
            return self.insert({k: body[k] for k in ("summary", "start", "end", "description", "location", "attendees") if k in body},
                               {}, creator="pemilik@contoh.test")
        if what == "move":
            return self.patch(eid, {k: body[k] for k in ("start", "end") if k in body})
        if what == "cancel":
            self.delete(eid)
            return {"id": eid, "status": "cancelled"}
        if what == "expire_sync":
            n = len(self.tokens)
            self.tokens.clear()
            return {"expired": n}
        raise GError(404, "notFound", "no such simulation")


def handler(cal: Calendar):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code: int, obj=None):
            raw = b"" if obj is None else json.dumps(obj).encode()
            self.send_response(code)
            if obj is not None:
                self.send_header("Content-Type", "application/json; charset=UTF-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def handle_any(self, method: str):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            auth = self.headers.get("Authorization", "")
            with cal.lock:
                cal.calls.append({"method": method, "path": u.path, "query": q,
                                  "authorization": "REDACTED" if auth else "", "body": raw.decode(errors="replace")[:2000]})
            try:
                body = json.loads(raw) if raw else {}
            except ValueError:
                return self.send(400, GError(400, "parseError", "Parse Error").body())
            if method == "GET" and u.path == "/calls":
                with cal.lock:
                    return self.send(200, {"calls": copy.deepcopy(cal.calls)})
            parts = u.path.strip("/").split("/")
            try:
                with cal.lock:
                    if parts[0] == "simulate" and method == "POST":
                        return self.send(200, cal.simulate(parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else "", body))
                    if parts[:3] != ["calendar", "v3", "calendars"] or len(parts) < 5 or parts[4] != "events":
                        raise GError(404, "notFound", "Not Found")
                    if not secrets.compare_digest(auth, "Bearer " + cal.token):
                        raise GError(401, "authError", "Invalid Credentials")
                    cal.check_cal(parts[3])
                    if len(parts) == 5 and method == "POST":
                        return self.send(200, cal.insert(body, q))
                    if len(parts) == 5 and method == "GET":
                        return self.send(200, cal.list(q))
                    if len(parts) == 6 and method == "GET":
                        return self.send(200, cal.public(cal.get_live(parts[5])))
                    if len(parts) == 6 and method in ("PATCH", "PUT"):
                        return self.send(200, cal.patch(parts[5], body))
                    if len(parts) == 6 and method == "DELETE":
                        cal.delete(parts[5])
                        return self.send(204)
                    raise GError(404, "notFound", "Not Found")
            except GError as e:
                return self.send(e.code, e.body())

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def do_PATCH(self):
            self.handle_any("PATCH")

        def do_PUT(self):
            self.handle_any("PUT")

        def do_DELETE(self):
            self.handle_any("DELETE")

    return H


def make_server(port: int, token: str, calendar: str = "salon@contoh.test", clock=None):
    """A server on 127.0.0.1 and its Calendar; refuses a token that is not a dummy."""
    if not dummy_key(token):
        raise ValueError("the mock takes dummy tokens only (a part dummy or test, e.g. dummy-gcal-token)")
    cal = Calendar(token, calendar, clock)
    return ThreadingHTTPServer(("127.0.0.1", port), handler(cal)), cal


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8941)
    s.add_argument("--calendar", default="salon@contoh.test", help="the calendar's address (also reachable as primary)")
    a = ap.parse_args(argv)
    token = os.environ.get("GOOGLE_CALENDAR_MOCK_TOKEN", "")
    try:
        srv, _ = make_server(a.port, token, a.calendar)
    except ValueError as e:
        ap.error(f"set GOOGLE_CALENDAR_MOCK_TOKEN: {e}")
    print(f"google_calendar mock: http://127.0.0.1:{srv.server_address[1]} (calendar {a.calendar})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
