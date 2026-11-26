# mailketing: subscribers and email through Mailketing

Status: **Spec** (Indonesian email marketing service). Add a subscriber to a list, read the lists, send one email, receive the new subscriber, unsubscribe and bounce webhooks. Checked against synthetic fixtures only (no Mailketing account yet).

## What it covers

| | Name | Mailketing API v2 |
| --- | --- | --- |
| Action | `lists_get` | `GET /api/v2/lists` |
| Action | `subscriber_add {list_id, email, first_name, last_name, mobile, birth_date, city, country, company}` | `POST /api/v2/subscribers` (answers `added` or `already_exists`) |
| Action | `send_email {from_name, from_email, subject, recipient, content, attach1..3}` | `POST /api/v2/send` (no retry: no idempotency key) |
| Trigger | `subscriber_added` | webhook `newsubscriber` |
| Trigger | `subscriber_unsubscribed` | webhook `unsubscribe` |
| Trigger | `email_bounced` | webhook `bounce` |

There is no unsubscribe or campaign call in the v2 reference, and no tags. Custom fields are extra body keys, which a fixed body cannot express (`experimental.custom_fields`).

## Setup for the owner

1. Dashboard Mailketing > Integrations > API: copy the token into `api_token` (sent as `Authorization: Bearer`).
2. `from_email` must be on a domain verified in the account.
3. Webhooks: Menu > Integrations > Webhook, one URL per event, each pointing at its own trigger:

   | Event | URL |
   | --- | --- |
   | New subscriber | `/hooks/<org>/mailketing/subscriber_added` |
   | Unsubscribe | `/hooks/<org>/mailketing/subscriber_unsubscribed` |
   | Bounce | `/hooks/<org>/mailketing/email_bounced` |

## Personal data and consent (UU PDP)

Email, name, mobile and birth date are personal data under UU PDP (Law 27/2022). Add a subscriber only when the person agreed to receive marketing email (opt-in), keep the proof, and treat an unsubscribe webhook as a withdrawal of consent: stop sending and mark the contact in your own records.

## Needs from the kernel

- **Webhook verification.** Mailketing documents no signature, secret or token header, so the triggers cannot be verified (rule 11): they emit only raw fields and no `unsubscribed` / `bounced` flag; flows should confirm before acting. The flags are under `experimental.flags`.
- Custom fields (merge a json input into the body).

## Sources

- https://api.mailketing.co.id/docs/ (API v2 reference)
- https://api.mailketing.co.id/docs/webhook.md (webhook events)
