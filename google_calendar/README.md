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

Trigger (one; push is not supported yet, see below):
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

- **Push notifications (events.watch) are experimental** (`experimental.push`): the trigger `calendar_changed` and the
  actions `watch_events` and `stop_channel` are described there and not declared, because they could never run:
  - Calendar's notification body is empty and the kernel answers 400 "body is not JSON": an empty body must be read as `{}`.
  - The state is only in headers (`X-Goog-Resource-State`, `X-Goog-Channel-ID`, `X-Goog-Message-Number`): emit must read headers.
  - Identical empty bodies are dropped as duplicates: dedupe would have to use `channel id:message number`.
  - The channel token (`X-Goog-Channel-Token`, verified with `header/equals`) is a shared secret that Google takes in the
    `events.watch` request body; the validator refuses a secret auth field in a body (`secret_misplaced`).
  Notifications carry no event data anyway: a flow would still call `list_events` with the stored sync token.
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
