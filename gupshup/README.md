# gupshup: WhatsApp through Gupshup

Status: only the trigger runs today. The actions `send_template` (`/wa/api/v1/template/msg`) and `send_text`
(`/wa/api/v1/msg`, 24-hour window) are under `experimental.actions` because Gupshup takes form-urlencoded bodies only
(its docs show `Content-Type: application/x-www-form-urlencoded`, no JSON variant) and the kernel sends JSON. One trigger,
`message_event`, for inbound messages and message events. `message_ref` is the Gupshup message id
(`messageId` of the send answer).

## Setup (pemilik usaha)

1. Gupshup console: copy the API key, the app name and the registered number (E.164, no +).
2. Webhooks tab > Add Webhook: `/hooks/<org>/gupshup/message_event`; tick Message events and the inbound messages
   subscription. Gupshup has one callback per app for both, so there is one trigger; flows filter on `kind`.
3. Ask Gupshup support for their source IPs and allowlist them at your reverse proxy: it is the only protection Gupshup documents.

## How the webhook is trusted

It is not: Gupshup documents no signature, token or header. By rule 11 `delivered`, `read` and `failed` are constant
false and the raw `status` (enqueued, sent, delivered, read, failed) is emitted instead; take delivery truth from your own
records until the kernel can check an allowlist or Gupshup adds a secret. Real expressions: `experimental.flags`.

## Needs from the kernel

- form/multipart request bodies (for `send_template` and `send_text`).
- A per-type split of one URL (`experimental.webhook_split`) and a callback authentication (`experimental.webhook_verify`).

## Sample (send actions, not runnable yet)

Answer of both sends: `{"status": "submitted", "messageId": "GSID-CONTOH-0001"}`, i.e. `message_ref` GSID-CONTOH-0001,
`status` submitted. Form fields: `source`, `destination`, `template` (JSON text) or `message` (JSON text), `src.name`, `channel=whatsapp`.

## Sources

https://docs.gupshup.io/docs/template-messages, https://docs.gupshup.io/reference/session-text-message.md,
https://docs.gupshup.io/docs/message-events.md, https://docs.gupshup.io/docs/text, https://docs.gupshup.io/docs/webhooks
