# SendGrid

Send email through the v3 Mail Send API. Events and inbound email wait for the kernel.

Status: Spec (send runs today; events and inbound parse are experimental).

## Covers

- Action `send_email` (`POST /v3/mail/send`, Bearer API key). SendGrid documents no idempotency key; `message_ref` goes to
  `custom_args` and returns in every event. The answer is `202` with an empty body, so there is no output.
- No trigger yet. Under `experimental`: `event_webhook` (trigger `email_event`, flags `delivered`, `bounced`, `complained`,
  `opened`, `message_ref`) and `inbound_parse`.

## Setup (owner)

1. SendGrid > Settings > API Keys: create a key with Mail Send. Paste it in `api_key`; `api_host` is `api.sendgrid.com`
   (or `api.eu.sendgrid.com`). Verify the sender (Sender Authentication).
2. `content` is a JSON list, text/plain first: `[{"type": "text/plain", "value": "..."}, {"type": "text/html", "value": "..."}]`.

## Needs from the kernel

- **ECDSA signature**: the Event Webhook is signed over timestamp + raw body (P-256, headers
  `X-Twilio-Email-Event-Webhook-Signature` and `-Timestamp`); not expressible. Until then no trigger exists (rule 11).
- **Top-level JSON array body**: the Event Webhook posts an array of events; `for_each` only walks object paths.
- **Inbound Parse**: posts multipart/form-data (`from`, `to`, `subject`, `text`, `html`, `headers`, `envelope`, ...), which the
  hook refuses. Not available yet.

## Sample payload (Event Webhook, a JSON array)

```json
[{"email": "pelanggan@contoh.id", "timestamp": 1790000000, "event": "delivered", "sg_event_id": "contohEvt1",
  "sg_message_id": "contohMsg1.filter0001", "message_ref": "INV-2026-00007"},
 {"email": "salah@contoh.id", "timestamp": 1790000100, "event": "bounce", "type": "bounce", "status": "5.1.1",
  "reason": "550 No such user", "sg_event_id": "contohEvt2", "sg_message_id": "contohMsg2.filter0001"}]
```

## Sources

- https://www.twilio.com/docs/sendgrid/api-reference/mail-send/mail-send
- https://www.twilio.com/docs/sendgrid/for-developers/tracking-events/event
- https://www.twilio.com/docs/sendgrid/for-developers/tracking-events/getting-started-event-webhook-security-features
- https://www.twilio.com/docs/sendgrid/for-developers/parsing-email/setting-up-the-inbound-parse-webhook
