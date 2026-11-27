> **Peringatan / Warning.** Gateway ini TIDAK RESMI: bukan produk Meta, dan WhatsApp dapat memblokir nomor yang dipakai. Untuk pesan penting bisnis pakai konektor resmi `whatsapp_business` atau `rangka_whatsapp`. Jangan kirim pesan massal ke orang yang belum setuju menerimanya.
> This gateway is UNOFFICIAL: it is not a Meta product and WhatsApp can ban the number it uses. For business-critical messages use the official `whatsapp_business` or `rangka_whatsapp` connectors. Never send bulk messages to people who did not opt in.

# fonnte: WhatsApp through Fonnte (unofficial)

Status: **Spec**, checked against synthetic fixtures only. `get_device`, `send_text`, `send_media`, `send_file` and the `event` trigger run. The sends post form fields (`send_file`: multipart with the file as an attachment id) and **require the rangka-os release carrying contract 0083**. `certification.tier: unofficial` (the validator prints a `connector_unofficial` warning, expected).

## What it covers

| | Name | Fonnte API |
| --- | --- | --- |
| Action | `send_text {to, text, message_ref}` | `POST https://api.fonnte.com/send` |
| Action | `send_media {to, file_url, caption, message_ref}` | same, with `url` (needs the super, advanced or ultra package) |
| Action | `send_file {to, file, caption, filename, message_ref}` | same, multipart with the `file` part from an attachment (super, advanced or ultra package; 4 MB) |
| Action | `get_device` (connection status, quota, package) | `POST https://api.fonnte.com/device` (rate-limited: prefer the webhook) |
| Trigger | `event` (ONE trigger, `kind` = `message`, `status` or `device`) | the device webhook |

HTTP 200 with `status: false` is a failure (`reason`: token invalid, insufficient quota, ...): flows check `ok`. A send answers
"in queue", not delivered. `message_ref` of a send answer is Fonnte's message id (`id[0]`); the status webhook echoes it as `id`.
Fonnte has no idempotency key, so `message_ref` input is the kernel's idempotency key. The deprecated `/status` poll is not mapped.

## Rate and opt-in

Fonnte publishes no send rate (it offers a `delay` between targets). `limits.rate` says: about 6 messages a minute per device, one every 10 s.
Do not send bulk messages to people who did not opt in: reports and blocks are what get numbers banned. Media: png jpg jpeg webp, mp4, pdf doc(x) xls(x) csv txt, mp3.

## Setup for the owner

1. Fonnte dashboard > Device: add a device, scan the QR code with the WhatsApp that will send. Copy the device token (button Token): auth field `token`.
2. Webhook: Device > Edit, field Webhook, with **auto read On** (the webhook does not work otherwise). Register ONE URL:

   `/hooks/<org>/fonnte/event`

   Fonnte documents one webhook per device, with incoming messages, message status and device status as payloads of it, so one trigger handles all
   three. A flow starts with `if: event.kind == 'message'`, `'status'` or `'device'`; the fields of the other shapes are null. The split into three
   triggers is described under `experimental.webhook_split`, for when Fonnte documents a URL per kind.
   Note from Fonnte: its own autoreply does not work while a webhook is set.

## Unverifiable webhooks: flags are constant false

Fonnte documents no signature, secret or header on its webhook, so the kernel cannot check who calls (catalogue rule 11). `delivered`, `read`
and `failed` are the constant false; flows read the raw `status` (sent, pending, waiting, invalid, failed, expired, url unreachable) and `state`.
Fonnte lists no delivered or read status, and does not list the values of `state`. The expression for `failed` is under `experimental.flags`.

## Needs from the kernel

- A webhook check Fonnte can satisfy: none exists today (needs a secret header or signature on the Fonnte side).
- A per-type webhook route, only if Fonnte adds one URL per kind.

## Sample

`send_text`, `send_media` and `send_file` answer the same (HTTP 200; `status: false` is a failure):

```json
{"detail": "success! message in queue", "id": ["80367170"], "process": "pending", "requestid": 2937124, "status": true, "target": ["6281200000002"]}
```

Request fields: `target`, `message` (text), plus `url` for media or the `file` part for `send_file`. A refused send answers `{"reason": "insufficient quota", "requestid": 2937125, "status": false}` (`ok: false`; fixture `send_text_failed.json`). Mapped output: `{"ok": true, "message_ref": "80367170", "request_ref": 2937124, "process": "pending", "reason": null}`.

## Sources

- https://docs.fonnte.com/ (index), api-send-message, api-device-profile, webhook-url, webhook-reply-message, webhook-update-message-status,
  webhook-device-status, message-status, file-limitation, api-check-message-status (deprecated), token-api-key (all under https://docs.fonnte.com/)
