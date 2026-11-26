> **Peringatan / Warning.** Gateway ini TIDAK RESMI: bukan produk Meta, dan WhatsApp dapat memblokir nomor yang dipakai. Untuk pesan penting bisnis pakai konektor resmi `whatsapp_business` atau `rangka_whatsapp`. Jangan kirim pesan massal ke orang yang belum setuju menerimanya.
> This gateway is UNOFFICIAL: it is not a Meta product and WhatsApp can ban the number it uses. For business-critical messages use the official `whatsapp_business` or `rangka_whatsapp` connectors. Never send bulk messages to people who did not opt in.

# wablas: WhatsApp through Wablas (unofficial)

Status: **Spec**, checked against synthetic fixtures only. `experimental.risk.level: unofficial` (the validator prints a `connector_unofficial` warning, expected).

## What it covers

| | Name | Wablas API |
| --- | --- | --- |
| Action | `send_text {to, text, message_ref}` | `POST /api/v2/send-message` (JSON `{data: [ {...} ]}`, one item) |
| Action | `send_image`, `send_document`, `send_video` `{to, file_url, caption, message_ref}` | `POST /api/v2/send-image`, `/v2/send-document`, `/v2/send-video` (JSON, public URL) |
| Action | `get_device_info` | `GET /api/device/info?token=` (secret in the query: validator warning `secret_in_query`, accepted) |
| Trigger | `message_in` | Webhook URL for inbound message |
| Trigger | `message_status` | Tracking URL (pending, delivered, received, sent, read, cancel, rejected) |
| Trigger | `device_status` | device webhook (connected, disconnected) |

Sends use the documented v2 JSON endpoints (the v1 endpoints are form-encoded, which the kernel cannot send, rule 14); one message per call, though v2 takes up to 50.
Every call goes to the account's own Wablas server (`auth.api_host`, for example `deu.wablas.com`). POST calls use
`Authorization: <token>.<secret_key>`. HTTP 200 is not enough: read `ok` (`status`). A send answers "pending" (queued); `message_ref` is the
Wablas message id, and `message_ref` input is also sent as `ref_id`. Wablas says ref_id is a tracking key, not an idempotency guarantee:
after a timeout check the report before resending.

## Rate and opt-in

Wablas publishes a ceiling of 200 requests and 10,000 recipients a minute per credential, and a device speed setting (10 to 120 s between batches
of 5). `limits.rate` is deliberately lower: about 6 messages a minute, one every 10 s. Do not send bulk messages to people who did not opt in.

## Setup for the owner

1. Wablas dashboard > Device: connect the number (QR). Settings show the token; generate the secret key (it is sent to the admin's WhatsApp).
2. Register three URLs in Device > Settings (Wablas has a URL per event, so three triggers; activate "Get Incoming Message"):
   - Webhook URL for Inbound Message: `/hooks/<org>/wablas/message_in`
   - Tracking URL: `/hooks/<org>/wablas/message_status`
   - device webhook: `/hooks/<org>/wablas/device_status`
   Or by API: `POST /api/device/change-webhook-url` (`webhook_url`) and `/change-tracking-url` (`tracking_url`). Wablas can also use the
   answer of the inbound webhook as an auto reply ("Get Auto Reply From Webhook"); the kernel answers with its own body, so leave that off.

## Unverifiable webhooks: flags are constant false

Wablas documents no signature, secret or header on webhooks, so the kernel cannot check who calls (rule 11). In `message_status`, `delivered`,
`read` and `failed` are the constant false; flows read the raw `status`. The real expressions are under `experimental.flags`. `device_ref` of
`device_status` is device id plus timestamp. `message_in` also fires for the device's own messages: filter on `from_me`.

## Needs from the kernel

- A webhook check Wablas can satisfy: none exists today.
- A host list the owner can extend: `hosts:` names only the two servers seen in the docs (deu and pati); other Wablas servers need it.
- Unconfirmed: whether Device Info also needs the secret key (the docs show the token only).

## Sources

- https://deu.wablas.com/documentation/api (sections: Send Simple Text Message, Single Send Text/Image/Document/Video, Device Info, the three webhook sections, Change Device Webhook URL / Tracking URL, error responses, rate limiting)
