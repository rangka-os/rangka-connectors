# Google Calendar

Reads and writes events in Google Calendar for the appointments, rental and courses modules of rangka-apps, with a Google
Meet link on create and a free/busy check. Spec only (`Spec`): not run against a real Google
account yet.

## What it covers

| Action | Google call | Scope (one is enough) |
|---|---|---|
| `list_calendars` | `GET users/me/calendarList` | `calendar.calendarlist.readonly` (or `calendar.readonly`) |
| `create_event` | `POST calendars/{id}/events` | `calendar.events` |
| `create_event_with_meet` | same, with `conferenceDataVersion=1` and `conferenceData.createRequest` (`hangoutsMeet`) | `calendar.events` |
| `update_event` | `PATCH calendars/{id}/events/{eventId}` | `calendar.events` |
| `delete_event` | `DELETE calendars/{id}/events/{eventId}` | `calendar.events` |
| `list_events` | `GET calendars/{id}/events` (with `syncToken`, `pageToken`) | `calendar.events` (or `calendar.events.readonly`) |
| `query_free_busy` | `POST freeBusy` | `calendar.freebusy` |

Scopes are prefixed `https://www.googleapis.com/auth/`. The smallest set for everything here:
`calendar.events`, `calendar.calendarlist.readonly`, `calendar.freebusy`.

Triggers:
- `calendar_changed` (webhook, push notification of `events.watch`; requires the rangka-os release carrying contract 0086). The push has no body and no event data; the trigger reads the `X-Goog-*` headers and checks `X-Goog-Channel-Token` against the `channel_token` field (constant-time; Google sends no signature or timestamp). Register `/hooks/<org>/google_calendar/calendar_changed` as the channel address (https only) and open the channel yourself with the same token (the kernel refuses a secret in a request body). The first message has `resource_state: sync`; a flow then calls `list_events` with its stored sync token. Channels live 7 days.
- `event_changed` (poll, every 5 minutes): the same read on a timer, using `next_sync_token` as cursor. Works today without a
  public HTTPS address. Emits one event per changed event; a deletion has `cancelled: true` (only `event_id` is certain).
  Key a change on `event_id` plus `etag`; a deletion has only `event_id` (etag and the rest are null).

Idempotency: Calendar accepts an event id chosen by the caller (docs: `events.insert`, `id`: lowercase letters a-v and
digits 0-9, 5 to 1024 characters, unique per calendar). `create_event*` send `event_id` as that id, so a retried insert
cannot normally make a second event, though Google's docs say a collision may not be detected at creation time: after a timeout, look the event up with `list_events` (`private_extended_property` = `rangka_ref=...`) before inserting again. Derive it from the booking's name, for example the lowercase hex of its SHA-256.

## Two-way sync with rangka-apps (high level)

- appointments: a submitted `appointment` becomes an event (`start`/`end` from date and start/end time, staff or room in
  `location`, the customer as attendee when there is an e-mail). Store the appointment name in
  `extended_properties.private.rangka_ref`. A cancelled appointment calls `delete_event` (or `update_event` with
  `status: cancelled`). Use `create_event_with_meet` for online consultations.
- rental: a rental booking becomes an all-day or timed event on a per-item calendar; `query_free_busy` answers "is this
  item free" before the booking is accepted.
- courses: a class session becomes an event, with a Meet link for online classes; attendees are the enrolled students.
- Back to Rangka: `event_changed` tells a flow that someone moved or deleted the
  event in Calendar. The flow finds the booking by `rangka_ref` and updates the date or cancels it. A flow must ignore the
  change its own write caused (same `etag` as the one the create/update answer returned).
- Built: rangka-apps module `calendar_sync` does the appointments part. A submitted appointment calls `create_event` with
  event id `rk` + sha256(appointment name) (hex fits the a-v, 0-9 alphabet; the same booking always has the same id) and
  `rangka_ref`; a cancel calls `update_event` with `status: cancelled`. On `event_changed`, an event Rangka made never
  moves the booking (head office is told of a move or deletion; a deletion carries only the id, so the flow finds the
  booking through its own link row); an event made in Calendar becomes a draft appointment keyed by `external_ref`
  `google_calendar:<id>`, moves with the event while it is a draft and is deleted with it. The flow's idempotency is
  event id + etag.

## Mock

`google_calendar/mock/google_calendar_mock.py serve` (stdlib, 127.0.0.1 only, a dummy bearer from
`GOOGLE_CALENDAR_MOCK_TOKEN`) answers events insert (the caller's id, 409 duplicate, 400 for an id outside a-v0-9), patch
(status cancelled deletes), delete, list (full and incremental with `syncToken`/`nextSyncToken`, deletions as
`{id, etag, status: cancelled}`, 410 `fullSyncRequired` for an expired token, `privateExtendedProperty`, paging), a
pending then ready Meet link, `/calls` with the bearer masked, and `/simulate/create|move/<id>|cancel/<id>|expire_sync`
for what a person does in Calendar. `python3 tests/check_google_calendar_mock.py` (PyYAML) builds every request from
`connector.rk` and runs the sync both ways: a booking in, the duplicate refused, then the person's new event, move and
deletion back through `poll_events` with exactly the emit keys of `event_changed`.

## Setup for the owner

1. Google Cloud Console: create a project, enable the **Google Calendar API**, configure the OAuth consent screen and create
   an **OAuth client ID** (type Web application). Put `client_id` and `client_secret` in the connector.
2. Get a refresh token once: open
   `https://accounts.google.com/o/oauth2/v2/auth?client_id=<id>&redirect_uri=<uri>&response_type=code&access_type=offline&prompt=consent&scope=<scopes, space separated>`,
   approve, exchange the `code` at `https://oauth2.googleapis.com/token` (`grant_type=authorization_code`), and paste the
   `refresh_token` (and the `access_token`) into the connector. The kernel then refreshes the access token itself.
   While the app is in "Testing" status Google expires the refresh token after 7 days; publish the app (or use an
   internal Workspace app) for a long-lived one.
3. `calendar_id` field: `primary`, or an address from `list_calendars` (it is read by the poll trigger; actions take it as input).

### When Google answers 410 (sync token expired)

`event_changed` then fails every 5 minutes, because it keeps sending the dead token. Until the kernel resets it, the owner
(or an operator) deletes the cursor row of this trigger, and the next poll reads everything again:

```sql
delete from rk_poll_cursors where org_id = '<org>' and connector = 'google_calendar' and trigger = 'event_changed';
```

## Needs from the kernel

- **Opening the push channel** (`experimental.push`): `watch_events` and `stop_channel` are not declared, because the channel token (a secret) goes in the request body, which the kernel refuses (`secret_misplaced`); the owner opens the channel outside Rangka.
- **Consent flow** (authorization-code with `access_type=offline`) is not run by the kernel (`experimental.consent`).
- **410 on an expired sync token**: the poll should clear its cursor itself (`experimental.on_error`); see above for the manual reset.
- Owner-entered values (the calendar id) are non-secret auth fields, as the kernel fills settings only from defaults.

## Sources

- https://developers.google.com/workspace/calendar/api/v3/reference (events insert, patch, delete, list, watch; calendarList; freebusy)
- https://developers.google.com/workspace/calendar/api/guides/push (experimental only)
- https://developers.google.com/workspace/calendar/api/guides/sync
- https://developers.google.com/workspace/calendar/api/guides/create-events
- https://developers.google.com/workspace/calendar/api/guides/quota
- https://developers.google.com/identity/protocols/oauth2/web-server
