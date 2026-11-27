# SendGrid

Send email through the v3 Mail Send API and follow its Event Webhook.

Status: Spec (send and the signed Event Webhook run; the Event Webhook requires the rangka-os release carrying contract 0086; Inbound Parse stays experimental).

## Covers

- Action `send_email` (`POST /v3/mail/send`, Bearer API key). SendGrid documents no idempotency key; `message_ref` goes to
  `custom_args` and returns in every event. The answer is `202` with an empty body, so there is no output.
- Trigger `email_event` (webhook, ECDSA-verified; one event per element of SendGrid's array): `event_ref` (`sg_event_id`),
  `message_ref`, `event`, `email`, `reason`, `status`, `timestamp` and the flags `delivered`, `bounced` (bounce or dropped),
  `complained`, `opened`. The flags are email outcomes, not money.
- Not covered: Inbound Parse (multipart, no signature: nothing proves the sender), under `experimental.inbound_parse`.

## Setup (owner)

1. SendGrid > Settings > API Keys: create a key with Mail Send. Paste it in `api_key`; `api_host` is `api.sendgrid.com`
   (or `api.eu.sendgrid.com`). Verify the sender (Sender Authentication).
2. Event Webhook: Settings > Mail Settings > Event Webhook, HTTP POST URL `https://<your site>/hooks/<org>/sendgrid/email_event`, turn on
   Signed Event Webhook and paste the **public key** it shows (base64) into `webhook_public_key` (not a secret). The kernel checks the
   ECDSA P-256 signature over `timestamp + raw body` and refuses a timestamp more than 15 minutes off.
3. `content` is a JSON list, text/plain first: `[{"type": "text/plain", "value": "..."}, {"type": "text/html", "value": "..."}]`.

## Needs from the kernel

- **Inbound Parse** has no signature, so it stays unverifiable; nothing else is needed beyond contract 0086.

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
