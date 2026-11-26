> **Peringatan / Warning.** Gateway ini TIDAK RESMI: bukan produk Meta, dan WhatsApp dapat memblokir nomor yang dipakai. Untuk pesan penting bisnis pakai konektor resmi `whatsapp_business` atau `rangka_whatsapp`. Jangan kirim pesan massal ke orang yang belum setuju menerimanya.
> This gateway is UNOFFICIAL: it is not a Meta product and WhatsApp can ban the number it uses. For business-critical messages use the official `whatsapp_business` or `rangka_whatsapp` connectors. Never send bulk messages to people who did not opt in.

# watzap: WhatsApp through WatZap API numbers (unofficial)

Status: **Spec, not runnable yet** (kernel gap below). `experimental.risk.level: unofficial` (the validator prints a `connector_unofficial` warning, expected).
This covers the WA UNOFFICIAL numbers of the WatZap "API" tab. WatZap also resells the official WABA (endpoints `waba_*`), which is not covered.

## What it covers

`connector.rk` declares the auth fields (`api_key`, `number_key`), the host, limits and the risk flag. The four calls WatZap documents sit under
`experimental.pending_actions`, because they cannot be actions today:

| Call | WatZap API |
| --- | --- |
| `send_text {to, text, message_ref}` | `POST https://api.watzap.id/v1/send_message` (`number_key` may be `ALL`: a random Online number, text only) |
| `send_image {to, file_url, caption, message_ref}` | `POST /v1/send_image_url` |
| `send_file {to, file_url, message_ref}` | `POST /v1/send_file_url` |
| `validate_number {to}` | `POST /v1/validate_number` (Plus and Premium; answer shape undocumented, read `message`) |

The HTTP status is always 200; the `status` field is the result (`"200"` ok, `"1001"`-`"1005"`, `"3001"`, boolean `false` for a rate limit), so `ok` is
`status == '200'`. Group calls (`send_message_group`, `send_file_group`) are not mapped.

## No triggers

The documented REST API for these numbers has no webhook for incoming messages, message status or device status. The webhook calls
(`set_webhook`...) belong to WABA Official, and the n8n webhook event list in the help centre has no payload documentation. Nothing is guessed:
no trigger, no delivered/read/failed flags and no device status call (the number's Online or Offline state is shown in the dashboard; sending
from an Offline number answers `1005`).

## Rate and opt-in

WatZap's own limits: 30 messages a minute per Number Key and 5,000 (Personal), 7,000 (Plus) or 10,000 (Premium) a day. Its anti-ban page
suggests about 65 to 85 s between broadcast messages per number (Auto speed) and says to send only to people who know you. `limits.rate` is
about 6 messages a minute. Do not send bulk messages to people who did not opt in.

## Setup for the owner

Plus or Premium package; WhatsApp > connect the number > tab API; copy the Number Key (it changes when the number is moved or re-added) and the
API key from INTEGRATIONS > API Key. Treat both like passwords.

## Needs from the kernel

- **A secret in a JSON request body.** WatZap takes `api_key` and `number_key` only as body fields. The validator refuses a secret in a body
  (`secret_misplaced`, contract 0017 §5), and the fields must stay `secret: true`. Needed: `allow_secret_in: [body]` (a warning, like the query form).
  Then `pending_actions` move to `actions` unchanged and get fixtures.

## Sources

- https://docs.watzap.id/help/integrations/solusi-kendala-kirim-pesan-via-api (endpoints, parameters, response codes, limits)
- https://docs.watzap.id/help/integrations/mendapatkan-api-key-di-member-area and .../mendapatkan-number-key-untuk-api
- https://docs.watzap.id/help/connect-to-whatsapp/tips-anti-banned-whatsapp
- https://docs.watzap.id/help/llms.txt (index)
