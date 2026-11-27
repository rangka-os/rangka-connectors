# Calendly

Bookings made on a Calendly page become appointments in rangka-apps (`modules/appointments`), and cancellations and
reschedules update them. API v2 (`api.calendly.com`). Spec only (`Spec`): not run against a real Calendly account yet.

## What it covers

| Action | Calendly call | Token scope |
|---|---|---|
| `get_current_user` | `GET /users/me` (gives the user and organization URIs) | `users:read` |
| `list_events` | `GET /scheduled_events` | `scheduled_events:read` |
| `get_event` | `GET /scheduled_events/{uuid}` (also the confirm read of the trigger) | `scheduled_events:read` |
| `get_invitee` | `GET /scheduled_events/{uuid}/invitees/{uuid}` | `scheduled_events:read` |
| `list_invitees` | `GET /scheduled_events/{uuid}/invitees` | `scheduled_events:read` |
| `cancel_event` | `POST /scheduled_events/{uuid}/cancellation` | `scheduled_events:write` |
| `create_webhook_subscription` | `POST /webhook_subscriptions` | `webhooks:write` |
| `list_webhook_subscriptions` | `GET /webhook_subscriptions` | `webhooks:read` |

Trigger (one, see "Webhook"): `booking_notified`.

Calendly has **no reschedule endpoint**. An invitee or host reschedules with the `reschedule_url` that `get_invitee`
returns. Calendly then sends two notifications: `invitee.canceled` (old event, `rescheduled: true`) and `invitee.created`
(new event, `old_invitee` set to the old invitee URI).

## Setup for the owner

1. In Calendly open Profile > Developer > Personal access tokens, create a token with the scopes above and copy it (it is
   shown once). An organization owner or admin token reads the whole organization. Paste it as `token`.
2. Run `get_current_user`; note `organization_uri` (and `user_uri`).
3. Run `create_webhook_subscription` with `url` = `https://<your site>/hooks/<org>/calendly/booking_notified`,
   `organization` = the organization URI, `scope` = `organization` (owner or admin) or `user`.
   Events default to `invitee.created` and `invitee.canceled`. Run `list_webhook_subscriptions` to check `state: active`.
   Calendly retries a failing hook for 24 hours and then disables it: create it again.

## Webhook

URL to register: `/hooks/<org>/calendly/booking_notified`. One URL takes both events, so one trigger emits both (rule 12).

**The signature is checked** (requires the rangka-os release carrying contract 0086). Calendly signs with
`Calendly-Webhook-Signature: t=<unix>,v1=<hex>` (HMAC-SHA256 of `t + '.' + body`, the signing key you set). The kernel reads
`t` and `v1`, covers the timestamp in the signed message and refuses a delivery more than 3 minutes off. On top of that the
trigger confirms every notification by reading the scheduled event back from Calendly (`confirm: get_event`): a forged
notification for an event that does not exist starts no flow, and `created` and `canceled` are true only when Calendly's
own answer says so (`status` active or canceled, same event URI as the body).

Setup of the signing key: Calendly has no screen for it. Choose a long random string, create the subscription once yourself
with `signing_key` in the body of `POST https://api.calendly.com/webhook_subscriptions` (the kernel does not send a secret
in a request body, so `create_webhook_subscription` cannot do it), and paste the same string into the `signing_key` field.
Never type it on a shell command line that is kept in history; read it with `read -rs`.

What is confirmed (from Calendly): `status`, `start_at`, `end_at` (UTC), `title`, `event_type`, `location`, `join_url`,
host, `cancel_reason`, `canceled_by`. What is not (from the body): `invitee_name`, `invitee_email`, `invitee_phone`,
`answers`, `rescheduled_raw` and the old/new invitee links. A flow that needs the customer certain calls `get_invitee`.

## Mapping to appointments (for flows)

- Before any write, call `get_invitee` with `event_uuid` and `invitee_uuid`: the confirm proves the event, not the
  invitee, so a caller who knows a real event UUID could post a made-up invitee (or replay an old `invitee.created`).
  Take the customer's name, email and phone from that answer, not from the trigger.
- `created` and no `old_invitee_ref`: find or create the customer by `invitee_email` / `invitee_phone`, map the event
  (`title` or `event_type`) to a `booking_service`, make an `appointment` (kind service) and submit it. Keep `invitee_ref`
  on the appointment (idempotency: `invitee_ref`).
- `created` with `old_invitee_ref`: a reschedule. Move or amend the appointment holding `old_invitee_ref`.
- `canceled`: cancel the appointment holding `invitee_ref` (a reschedule's old event also arrives here, followed by the new
  `created`).
- A `created` notice delivered after the event was already canceled confirms as `created: false`, so a flow may see only
  the cancellation; never assume both notices arrive.
- `start_at` / `end_at` are UTC (`...Z`); the appointment's `date` and `start_time` are local `HH:MM`: convert with the
  outlet's offset (Asia/Jakarta is +07:00).

## Needs from the kernel

- Sending `signing_key` in the subscription body (a secret in a request body is refused today).
- Nothing else: no money flags, the token is plain Bearer.

## Sources

- https://developer.calendly.com/api-docs and https://developer.calendly.com/openapi/calendly-api.yaml
- https://developer.calendly.com/api-docs/overview/webhooks/webhook-signatures
- https://developer.calendly.com/docs/api-guides/receive-data-from-scheduled-events-in-real-time-with-webhook-subscriptions
- https://developer.calendly.com/docs/api-guides/see-how-webhook-payloads-change-when-invitees-reschedule-events
- https://developer.calendly.com/docs/authentication/how-to-authenticate-with-personal-access-tokens
- https://developer.calendly.com/api-docs/overview/rate-limits
