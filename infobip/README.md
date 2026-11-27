# infobip: WhatsApp and SMS through Infobip

`hosts:` carries the pattern `<base_subdomain>.api.infobip.com`, so the API key goes only to the account entered in `base_subdomain`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). The send actions can run once that release is in; webhook verification stays open (see Needs from the kernel). Spec for Infobip as a WhatsApp Business Solution Provider. SMS (SMS API v3) is in the same connector with the `sms_` prefix; WhatsApp names start with `whatsapp_`. Status: **Spec**, checked against synthetic fixtures only (no Infobip account yet).

## What it covers

| | Name | Infobip API |
| --- | --- | --- |
| Action | `whatsapp_send_template {to, template, language, placeholders, message_ref, callback_data}` | `POST /whatsapp/1/message/template` |
| Action | `whatsapp_send_text {to, text, message_ref, callback_data}` (24-hour window) | `POST /whatsapp/1/message/text` |
| Trigger | `whatsapp_message_received` (customer message) | MESSAGE webhook, `results[]` |
| Trigger | `whatsapp_delivery_report` (flags constant false, read `status_group`) | DELIVERY webhook |
| Action | `sms_send {to, text, message_ref, delivery_url, callback_data}` (auth `sms_sender`) | `POST /sms/3/messages` |
| Trigger | `sms_delivery_report` (flags constant false, read `status_group`) | SMS delivery report webhook, `results[]` |
| Trigger | `whatsapp_seen_report` (flags constant false, the event itself means seen) | SEEN webhook |

`message_ref` is the `messageId` the flow sent (Infobip accepts a caller messageId and returns it in the delivery and seen
reports), so one value follows a message through every trigger. For inbound messages it is the customer message's wamid.

## Setup for the owner

1. Portal Infobip > Developer Tools > API keys: create a key with scope `whatsapp:message:send`. Add scope `sms:message:send` for SMS. Copy the account base URL
   shown in the portal (looks like `xxxxx.api.infobip.com`); only the `xxxxx` part is entered. **US-region accounts (`xxxxx.api-us.infobip.com`, shown on Infobip's base-URL page) are not covered yet**: only `xxxxx.api.infobip.com` is accepted, because a host pattern takes one field and a wider pattern would send the key to any `*.infobip.com` name. Such an account needs a separate connector variant.
2. Fill the connector auth fields `base_subdomain` first (only `xxxxx` of `xxxxx.api.infobip.com`, no `https://`, no `.api.infobip.com`; a key cannot be saved before it is set), then `api_key`, `sender` and, for SMS, `sms_sender` (your registered WhatsApp number, e.g. `6281200000000`).
   Changing `base_subdomain` later deletes the stored keys (they belong to the account they were entered for), so enter them again. Keys are saved for the account shown in the form.
3. Webhooks (inferred, not stated outright: Infobip subscriptions are per event type with their own notification profile
   and URL, so register one URL per event type; the kernel runs only the trigger in the URL; confirm on an account):

   | Event | URL |
   | --- | --- |
   | MESSAGE (inbound) | `/hooks/<org>/infobip/whatsapp_message_received` |
   | DELIVERY | `/hooks/<org>/infobip/whatsapp_delivery_report` |
   | SEEN | `/hooks/<org>/infobip/whatsapp_seen_report` |
   | SMS delivery report (`webhooks.delivery.url` on `sms_send`, or SMS subscription) | `/hooks/<org>/infobip/sms_delivery_report` |

   Infobip can protect a notification profile with Basic, HMAC or OAuth 2.0, but its docs do not name the Basic header or the
   HMAC encoding, so the kernel cannot check calls yet (see below).

## Flow example

The webhooks are unverified, so `delivered`, `read` and `failed` are the constant false (rule 11). Flows read
`status_group` (PENDING, UNDELIVERABLE, DELIVERED, EXPIRED, REJECTED), `error_code` and `error` as raw values, and take
the real outcome from a status read, not from the webhook. The flag expressions are under `experimental.flags`.

## Needs from the kernel

- **Webhook verification.** Infobip offers Basic (credentials, header not named in the docs), HMAC (default header
  `X-Hub-Signature`, algorithm chosen on the setting, over the raw body, encoding and prefix not stated) and OAuth 2.0.
  Confirm one of them on an account, then add `verify:` and restore the real flags (`experimental.flags`).
- The `messageId` echo in delivery and seen reports comes from one source (the OpenAPI request schema; no example shows it).

## Sources

- OpenAPI of all Infobip APIs: https://api.infobip.com/platform/1/openapi (version 3.272.0 read)
- https://www.infobip.com/docs/api/channels/whatsapp (send template, send text, inbound, delivery, seen)
- https://www.infobip.com/docs/developer-resources/api-fundamentals/webhooks
- https://www.infobip.com/docs/subscriptions/subscription-components
- https://www.infobip.com/docs/essentials/api-essentials/base-url
- https://www.infobip.com/docs/essentials/response-status-and-error-codes
- https://www.infobip.com/docs/api/channels/sms and OpenAPI https://api.infobip.com/platform/1/openapi/sms (`/sms/3/messages`, delivery report webhook)
