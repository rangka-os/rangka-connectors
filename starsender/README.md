> **Peringatan / Warning.** Gateway ini TIDAK RESMI: bukan produk Meta, dan WhatsApp dapat memblokir nomor yang dipakai. Untuk pesan penting bisnis pakai konektor resmi `whatsapp_business` atau `rangka_whatsapp`. Jangan kirim pesan massal ke orang yang belum setuju menerimanya.
> This gateway is UNOFFICIAL: it is not a Meta product and WhatsApp can ban the number it uses. For business-critical messages use the official `whatsapp_business` or `rangka_whatsapp` connectors. Never send bulk messages to people who did not opt in.

# starsender: WhatsApp through Starsender (unofficial)

Status: **Spec**, checked against synthetic fixtures only. `experimental.risk.level: unofficial` (the validator prints a `connector_unofficial` warning, expected).

## What it covers

| | Name | Starsender API |
| --- | --- | --- |
| Action | `send_text {to, text, message_ref}` | `POST https://api.starsender.online/api/send` (`messageType: text`) |
| Action | `send_media {to, file_url, caption, message_ref}` | same, `messageType: media` with `file` |
| Action | `get_message {id}` | `GET /api/messages/{id}` (account key) |
| Action | `get_device {id}`, `list_devices` | `GET /api/devices/{id}`, `GET /api/devices` (account key): the connection status |
| Trigger | `message_in` | webhook for incoming messages |

Two keys: the device key (Device menu) sends; the account key (Profile menu, optional) reads devices and messages. The docs show `data` empty in
every answer, so only `success` and `message` are mapped and `data` is passed through. Starsender documents no message id in the send answer
and no message-status webhook, so there is no delivered, read or failed flag; `message_ref` input is only the kernel's idempotency key.
Delay and schedule exist on the send endpoint but are not mapped.

## Rate and opt-in

Starsender publishes no send rate. `limits.rate` says about 6 messages a minute per device. Do not send bulk messages to people who did not opt in.

## Setup for the owner

1. Starsender dashboard: connect a device by QR (a phone or an Android emulator logged in to WhatsApp), copy its API key (`device_key`); the account key is on the profile page.
2. Set the webhook URL on the device. Register ONE URL: `/hooks/<org>/starsender/message_in`. The webhook variants (base, +device, media, group, premium)
   all send incoming messages; the trigger emits the union of their fields and leaves the ones a variant lacks null. Media, group and
   premium (outgoing, quoted message, `message_id`) webhooks are paid add-ons at Starsender. Without `message_id`, `message_ref` is `from:timestamp`.
   `message_in` also fires for the device's own messages in the premium variant: filter on `from_me`.

## Webhook verification

Starsender documents no signature, secret or header. `message_in` carries no money or outcome flag (rule 11 has nothing to neutralise), but every
field is unauthenticated input: keep the hook URL hard to guess.

## Needs from the kernel

- A webhook check Starsender can satisfy: none exists today.

## Sources

- https://docs.starsender.online/docs/home, /docs/message-api/kirim-pesan, /docs/message-api/detail-pesan, /docs/device-api/detail-device, /docs/device-api/list-device,
  /docs/webhook/, /docs/webhook/webhook2, /docs/webhook/webhook3, /docs/webhook/webhook_group, /docs/webhook/webhook_premium
