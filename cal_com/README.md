# Cal.com

Bookings made on a Cal.com page become appointments in rangka-apps (`modules/appointments`), and cancellations and
reschedules update them. API v2 at `api.cal.com/v2`. Spec only (`Spec`): not run against a real Cal.com account yet.

**Cloud only.** A self-hosted Cal.com has its own host per instance; the kernel drops a per-account host from the allowed
hosts, so a self-hosted instance is **not supported** (listed under Needs from the kernel).

## What it covers

| Action | Cal.com call | `cal-api-version` |
|---|---|---|
| `list_bookings` | `GET /v2/bookings` (cursor paging, filters incl. `afterUpdatedAt`) | 2026-05-01 |
| `get_booking` | `GET /v2/bookings/{bookingUid}` | 2026-02-25 |
| `cancel_booking` | `POST /v2/bookings/{bookingUid}/cancel` | 2026-02-25 |
| `reschedule_booking` | `POST /v2/bookings/{bookingUid}/reschedule` (answer is the NEW booking) | 2026-02-25 |

Trigger (one): `booking_notified`. The version header per call is the one the OpenAPI document pins to that endpoint.

## Setup for the owner

1. Cal.com > Settings > Security > API keys: create a key and paste it as `api_key` (prefix `cal_` or `cal_live_`).
   Limit: 120 requests per minute per key (raiseable on request).
2. The connector form generates `webhook_secret`. In Cal.com > Settings > Developer > Webhooks > New, set
   - Subscriber URL: `https://<your site>/hooks/<org>/cal_com/booking_notified` (Cal.com cloud takes HTTPS only),
   - triggers: Booking Created, Booking Cancelled, Booking Rescheduled (add Booking Requested and Booking Rejected when
     bookings need your approval),
   - Secret: the generated `webhook_secret`. It is write-only in Cal.com, so keep a copy.

## Webhook

URL to register: `/hooks/<org>/cal_com/booking_notified`. One URL takes every event, so one trigger emits every shape
(rule 12); flows filter on `kind`, `created`, `cancelled`, `rescheduled`, `requested`, `rejected`.

`X-Cal-Signature-256` is the HMAC-SHA256 of the raw body with the webhook secret. The docs page does not state the encoding; lowercase hex
comes from Cal.com's own verification sample (unconfirmed against a live delivery), which `verify.signature`
expresses directly. A webhook with no secret sends `no-secret-provided` and is refused. Cal.com signs no timestamp, so a
replay of an old body cannot be detected by the signature; the kernel's dedupe over the emitted fields (incl. `occurred_at`)
absorbs repeats. The webhook spells status in capitals (`ACCEPTED`, `CANCELLED`, `PENDING`), the REST API in lower case.

## Mapping to appointments (for flows)

- `created`: find or create the customer by `attendee_email`, map `event_type_id` or `title` to a `booking_service`, make an
  `appointment` (kind service) and submit it; keep `booking_ref` on it (idempotency: `booking_ref` plus `kind`).
- `rescheduled`: Cal.com makes a NEW booking. `booking_ref` is the new uid, `reschedule_from_ref` the old one: move the
  appointment holding the old uid and store the new uid.
- `cancelled`: cancel the appointment holding `booking_ref` (`cancellation_reason` explains).
- `requested` / `rejected`: a booking waiting for the host, and one the host declined; a flow may hold the slot or release it.
- `start_at` / `end_at` are UTC; the appointment's `date` and `start_time` are local `HH:MM`: convert with the outlet's
  offset (Asia/Jakarta is +07:00).
- Reverse direction: `cancel_booking` when the shop cancels an appointment, `reschedule_booking` (`start` in UTC ISO 8601) when
  it moves one. `list_bookings` with `after_updated_at` catches changes a missed webhook would have carried.

## Needs from the kernel

- Self-hosted Cal.com: a per-account host in the allowed hosts and in the request URL (`experimental.self_hosted`).
- OAuth access tokens (60 minutes) cannot be refreshed by the kernel from a fixed URL, so an API key is used
  (`experimental.oauth`).

## Sources

- https://cal.com/docs/api-reference/v2/introduction and https://cal.com/docs/api-reference/v2/openapi.json
- https://cal.com/docs/api-reference/v2/bookings/get-all-bookings, `.../get-a-booking`, `.../cancel-a-booking`,
  `.../reschedule-a-booking`
- https://cal.com/help/webhooks (payloads, creating a subscription) and https://cal.com/docs/features/workflow-webhooks
  (`X-Cal-Signature-256`)
