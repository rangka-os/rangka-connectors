# dialog360: WhatsApp through 360dialog

Actions `send_template` and `send_text` (24-hour window) on `https://waba-v2.360dialog.io/messages`; one trigger,
`message_event`, for inbound messages and delivery status (`kind` = `message` or `status`; flags `delivered`, `read`,
`failed`; `message_ref` = wamid, the id the send answer returns).

## Setup (pemilik usaha)

1. 360dialog Hub > your number > API Settings: copy the API key.
2. Choose a secret value for an Authorization header, for example `Basic ` + base64(`rangka:<sandi panjang>`).
   Put the whole value in the connector field "Header Authorization webhook".
3. Hub > API Settings > webhook: URL `/hooks/<org>/dialog360/message_event`, and the same Authorization header
   (Hub field "header"); confirm the code mailed to you.
4. One URL per number carries messages and statuses, and the kernel runs only the trigger named in the URL, so there is
   one trigger. Flows filter on `kind`.

## How the webhook is trusted

360dialog has no signature; it supports a custom header (Basic auth) on the webhook. The trigger compares it with
`auth.webhook_authorization` (`verify: header/equals`), which counts as verification, so the flags are real.

## Needs from the kernel

- One trigger that emits for both `messages[]` and `statuses[]` of a block: today the first of each is read per
  `value` block (Meta batches are rare but possible), and the per-type split is under `experimental.webhook_split`.
- Fixtures hold an `item` key next to the raw payload because the fixture checker evaluates emits on the file.

## Sources

https://docs.360dialog.com/docs/waba-messaging/messaging, https://docs.360dialog.com/docs/messaging-api/api-reference/messages.md,
https://docs.360dialog.com/docs/messaging/webhook/webhook-reference.md, https://docs.360dialog.com/docs/hub/webhook-url.md
