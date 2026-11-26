# Postmark

Kirim email transaksional (biasa atau dari template Postmark), pantau terkirim, pental, keluhan spam, dibuka dan diklik, dan terima email masuk.
Actions: `send_email`, `send_template_email`. Triggers: `email_event`, `email_received`. All request bodies are JSON.

## Setup
1. Postmark > Server > API Tokens: copy the Server token into `server_token`. The From address needs a confirmed Sender Signature or verified domain.
2. Pick a user and password for the webhooks. Compute `echo -n "user:password" | base64` and store `Basic <result>` in `webhook_authorization`.
3. Webhook URLs (Postmark > Server > Webhooks, tick Delivery, Bounce, Spam complaint, Open, Click):
   - events: `https://user:password@<site>/hooks/<org>/postmark/email_event`
   - inbound (Server > Settings > Inbound > Webhook): `https://user:password@<site>/hooks/<org>/postmark/email_received`

Postmark has no HMAC signature. The kernel compares the `Authorization` header Postmark builds from the URL credentials with `webhook_authorization` (rule 11 clarification), so the flags `delivered`, `bounced`, `complained`, `opened`, `clicked` are real. Use HTTPS.
Flows key on `message_ref` + `type` (+ `recipient`): one message gives many events. `message_ref` is the MessageID that the send actions return.

## Needs from the kernel
Nothing. Postmark has no send idempotency key; `idempotency_key` is kernel-side only, retry on 429 only.

## Sources
https://postmarkapp.com/developer/api/email-api, https://postmarkapp.com/developer/api/templates-api, https://postmarkapp.com/developer/webhooks/webhooks-overview, https://postmarkapp.com/developer/webhooks/inbound-webhook (plus the delivery, bounce, spam-complaint, open-tracking and click webhook pages)
