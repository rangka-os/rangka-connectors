# waha: WhatsApp through your own WAHA server (UNOFFICIAL)

**Peringatan / Warning.** ID: API WhatsApp tidak resmi (protokol WhatsApp Web); nomor bisa diblokir WhatsApp. Jangan pakai untuk pesan bisnis yang penting; pakai konektor resmi (`whatsapp_business`, `dialog360`, `infobip`, dan lainnya). EN: Unofficial WhatsApp API (WhatsApp Web protocol), not approved by Meta; the number can be banned by WhatsApp. For business-critical messages use the official connectors (`whatsapp_business`, `dialog360`, `infobip` and others).

**BLOCKED until the kernel allows owner-declared hosts (see Needs from the kernel).** Status: **Spec**, checked against synthetic fixtures only. The validator prints the expected `connector_unofficial` warning.

## What it covers

| | Name | WAHA API |
| --- | --- | --- |
| Action | `send_text {chat_id, text}` | `POST /api/sendText` |
| Action | `send_image {chat_id, url, mimetype, filename, caption}` | `POST /api/sendImage` |
| Action | `send_file {chat_id, url, mimetype, filename, caption}` | `POST /api/sendFile` |
| Action | `get_session` (status, `connected`) | `GET /api/sessions/{session}` |
| Trigger | `waha_event`, `kind` = `message`, `message.any`, `message.ack`, `session.status` | one webhook |

`waha_event` emits `event_ref` (envelope id, idempotency), `kind`, `session`, `message_ref`, `from`, `to`, `from_me`,
`text`, `has_media`, `media_url`, `media_mimetype`, `ack`, `ack_name`, `delivered` (ack 2 or more), `read` (ack 3 or
more), `failed` (ack below 0), `inbound` (`message` from someone else), `session_status`. Fields that do not belong to the
kind are null. `chat_id` is the number with the country code, no `+`, then `@c.us` (`6281200000001@c.us`).

The ack flags are real because the webhook is HMAC-signed (verified). Send actions have no retry or idempotency key (WAHA
offers none): never repeat a send in a flow.

## Send rate and ban risk

`limits.rate` is **1 request per second, no bursts**, a conservative cap: WAHA publishes no limit, and unofficial stacks
get numbers banned by bulk or fast sending. Do not send blasts, and never to people who did not opt in or write to you first.
Keep flows to replies and notifications a customer expects.

## Setup for the owner

1. Run WAHA behind HTTPS (reverse proxy). The kernel sends the API key only over https.
2. Connector settings: `base_host` (for example `waha.perusahaan.id`), `session` (for example `default`); auth `api_key`
   (the plain `WAHA_API_KEY`, not its sha512) and `webhook_hmac_key` (a long random string).
3. Register ONE webhook on the session (`POST /api/sessions` or `PUT /api/sessions/{session}`), with the same key:

   ```json
   {"name": "default", "config": {"webhooks": [{
     "url": "https://<rangka-host>/hooks/<org>/waha/waha_event",
     "events": ["message", "message.ack", "session.status"],
     "hmac": {"key": "<webhook_hmac_key>"}}]}}
   ```

   The kernel runs only the trigger named in the URL, so every event goes to `waha_event` and flows filter on `kind`.
4. WAHA signs the raw body with HMAC-SHA512 in `X-Webhook-Hmac`; the spec expects hex. The docs do not state the
   encoding (their example looks like hex). If it is base64 the kernel refuses every call (401, fails closed): then set
   `encoding: base64` after a live check.

## Needs from the kernel

- **Owner-declared host (blocks the connector).** The host is the owner's own server. The kernel matches the request
  host exactly against `hosts:` and drops templated hosts, so it refuses to send the API key to `{base_host}`. `hosts:`
  is left out and the host is the setting `base_host` (as in `infobip/`). Until the kernel accepts a host the owner
  declares, the actions are refused. See `experimental.hosts_needed`.
- Optional: per-kind routing (`experimental.split`) so one hook URL can feed `waha_message_received`,
  `waha_message_ack` and `waha_session_status` separately.

## Open points

- Hex versus base64 of `X-Webhook-Hmac` (above).
- `message.ack` `from` is confirmed in the OpenAPI schema `WAMessageAckBody` (id, from, to, participant, fromMe, ack, ackName).
- The send answer is the `WAMessage` schema of the OpenAPI (`id`, `timestamp`); no example shows it.

## Sources

- https://waha.devlike.pro/docs/how-to/security/ (X-Api-Key)
- https://waha.devlike.pro/docs/how-to/send-messages/
- https://waha.devlike.pro/docs/how-to/receive-messages/
- https://waha.devlike.pro/docs/how-to/events/ (webhook config, HMAC headers, events, ack values)
- https://waha.devlike.pro/docs/how-to/sessions/ (session status)
- https://waha.devlike.pro/swagger/openapi.json (WAMessage, SessionInfo)
