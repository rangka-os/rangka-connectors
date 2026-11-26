# evolution_api: WhatsApp through your own Evolution API server (UNOFFICIAL)

**Peringatan / Warning.** ID: API WhatsApp tidak resmi (protokol WhatsApp Web); nomor bisa diblokir WhatsApp. Jangan pakai untuk pesan bisnis yang penting; pakai konektor resmi (`whatsapp_business`, `dialog360`, `infobip`, dan lainnya). EN: Unofficial WhatsApp API (WhatsApp Web protocol), not approved by Meta; the number can be banned by WhatsApp. For business-critical messages use the official connectors (`whatsapp_business`, `dialog360`, `infobip` and others).

**BLOCKED until the kernel allows owner-declared hosts (see Needs from the kernel).** Status: **Spec**, checked against synthetic fixtures only. The validator prints the expected `connector_unofficial` warning.

## What it covers

| | Name | Evolution API |
| --- | --- | --- |
| Action | `send_text {number, text}` | `POST /message/sendText/{instance}` |
| Action | `send_media {number, mediatype, media, mimetype, file_name, caption}` | `POST /message/sendMedia/{instance}` |
| Action | `get_connection_state` (`state`, `connected`) | `GET /instance/connectionState/{instance}` |
| Trigger | `evolution_event`, `kind` = `messages.upsert`, `send.message`, `messages.update`, `connection.update` | one webhook |

`evolution_event` emits `event_ref` (idempotency), `kind`, `instance`, `message_ref`, `remote_jid`, `from_me`,
`push_name`, `message_type`, `text`, `status` (ERROR, PENDING, SERVER_ACK, DELIVERY_ACK, READ, PLAYED), `delivered`,
`read`, `failed`, `inbound`, `connection_state` (open, close, connecting, refused), `status_reason`. Fields that do not
belong to the kind are null. `number` is the number with the country code, no `+`. `remote_jid` ends in `@s.whatsapp.net`.

Send actions have no retry or idempotency key (none offered): never repeat a send in a flow.

## Send rate and ban risk

`limits.rate` is **1 request per second, no bursts**, a conservative cap: Evolution API publishes no limit, and unofficial stacks
get numbers banned by bulk or fast sending. Do not send blasts, and never to people who did not opt in or write to you first.
Keep flows to replies and notifications a customer expects.

## Setup for the owner

1. Run the server behind HTTPS. The kernel sends the `apikey` only over https.
2. Connector settings: `base_host` (for example `evo.perusahaan.id`), `instance` (the instance name); auth `api_key`
   (the global `AUTHENTICATION_API_KEY` or the instance token) and `webhook_token` (a long random string).
3. Set ONE webhook on the instance, keeping `webhook_by_events` false (so every event goes to one URL):

   ```json
   POST /webhook/set/<instance>
   {"enabled": true, "url": "https://<rangka-host>/hooks/<org>/evolution_api/evolution_event",
    "events": ["MESSAGES_UPSERT", "MESSAGES_UPDATE", "SEND_MESSAGE", "CONNECTION_UPDATE"],
    "headers": {"X-Webhook-Token": "<webhook_token>"}}
   ```

   Evolution API has no signature; the static `X-Webhook-Token` header is what the kernel compares. The kernel runs only
   the trigger named in the URL, so flows filter on `kind`.
   Keep the webhook URL private: the token is static, with no replay protection, so anyone who learns the URL and token can replay calls.

## Needs from the kernel

- **Owner-declared host (blocks the connector).** Same as `waha/`: the host is the owner's server, the kernel refuses to
  send the `apikey` to a templated host, so `hosts:` is left out and the host is the setting `base_host`
  (`experimental.hosts_needed`).
- Optional: per-kind routing (`experimental.split`).

## Open points (confirm on a live server)

The vendor's doc site moved to https://docs.evolutionfoundation.com.br and is thinner than the code:

- Send text: the docs OpenAPI shows `{number, textMessage: {text}}`; the repository DTO (and this spec) use
  `{number, text}`.
- Send media: the docs OpenAPI shows `multipart/form-data` with a binary file; the repository DTO (and this spec) use
  JSON with `media` as a URL or base64.
- The webhook payload shapes come from the repository code, not from a documented example.

## Sources

- https://docs.evolutionfoundation.com.br/llms.txt (index)
- https://docs.evolutionfoundation.com.br/evolution-api/send-text-message.md
- https://docs.evolutionfoundation.com.br/evolution-api/send-media-message.md
- https://docs.evolutionfoundation.com.br/evolution-api/get-connection-state.md
- https://docs.evolutionfoundation.com.br/evolution-api/configuration/webhooks.md and set-webhook.md
- https://github.com/EvolutionAPI/evolution-api (src/api/dto/sendMessage.dto.ts, src/api/integrations/event/webhook/webhook.controller.ts, src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts, src/utils/renderStatus.ts)
