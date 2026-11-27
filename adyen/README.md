# Adyen

Payment links (Pay by Link) and refunds through Checkout API v72, with standard webhook notifications.

Status: Spec (public API reference; synthetic fixtures in `fixtures/`; no account used).

## Covers

- Trigger `payment_notified` (webhook, HMAC signature verified; requires the rangka-os release carrying contract 0086): AUTHORISATION, REFUND, CANCELLATION, CHARGEBACK,
  OFFER_CLOSED. Emits `event_ref` (`pspReference:eventCode`), `gateway_ref` (the payment's pspReference), `external_id`
  (our reference), `amount`, `currency`, and `paid`, `failed`, `refunded`, `refund_failed`, `chargeback`, `canceled`, `expired`.
- Actions: `create_payment_link`, `get_payment_link`, `create_refund` (the answer is only `received`; the outcome is a
  REFUND notification).

## Setup (owner)

1. Customer Area > Developers > API credentials: create a web service user, copy its API key into `api_key`. Put the
   merchant account name in `merchant_account`.
2. Test: `checkout_host` = `checkout-test.adyen.com`, `checkout_path` = `v72`. Live: your prefix host from Developers >
   API URLs (`<prefix>-checkout-live.adyenpayments.com`) and `checkout_path` = `checkout/v72`.
3. Developers > Webhooks > Add Standard webhook. Method JSON, URL
   `https://<your-rangka-host>/hooks/<org>/adyen/payment_notified`. Under Security generate the HMAC key (hex) and put it in
   `hmac_key`. Basic-auth credentials on the webhook are optional and not checked by the connector (the HMAC is the check).
   Enable OFFER_CLOSED if you want expiry events. Keep your references (`reference` of the payment link) free of `:` and `\`.

## Amounts and rupiah

Adyen takes integers in the minor unit from its own decimals table, which leads over ISO 4217. **IDR has 0 decimals at
Adyen**, so Rp 150.000 is `amount: 150000`, the same as the Rangka rupiah integer. USD and EUR have 2 decimals (2500 =
25,00), JPY and KRW 0. Note the difference with Stripe, where IDR is two-decimal. `currency` is upper case and passed
through.

## How the webhook is trusted

`additionalData.hmacSignature` = base64(HMAC-SHA256(hex-decoded key, `pspReference:originalReference:merchantAccountCode:merchantReference:amount.value:amount.currency:eventCode:success`)),
an absent field as empty text; the kernel checks it (published sample in `fixtures/hmac_vector.txt`). Payments are strict:

- The signature covers item 0 only, so a body with more than one `notificationItems` entry is refused (Adyen sends one per
  delivery), and the trigger emits only fields the signature covers: reference, merchant account, amount, currency, event code, success.
  `eventDate`, `paymentMethod`, `reason` and `live` are not signed and are not emitted.
- No timestamp is signed, so there is no freshness window or replay check; a flow books money once per `gateway_ref` (event dedupe
  on `event_ref` helps). No `confirm:`: the notification carries no payment-link id for `get_payment_link`; a flow that stored the link
  id can call it as a second opinion.
- Adyen's libraries escape `\` as `\\` and `:` as `\:` inside each signed value; the kernel's message cannot, so a delivery whose
  `merchantReference` holds `:` or `\` is refused (401) and Adyen retries. Keep references free of those characters.

## Needs from the kernel

Nothing beyond the release carrying contract 0086.

## Not verified against the docs

- HMAC escaping of backslash and colon for webhooks: the webhook page omits it; the hosted-payment-pages HMAC page
  (`/online-payments/classic-integrations/hosted-payment-pages/hmac-signature-calculation/`) escapes `\` as `\\` and `:` as `\:`.
- Acknowledgement: the docs say respond 2xx; no `[accepted]` body is claimed.
- One item per delivery: the webhook-types page says JSON and HTTP POST webhooks carry one item (SOAP up to six); the kernel refuses more than one.

## Sources

- https://docs.adyen.com/api-explorer/Checkout/latest/post/paymentLinks
- https://docs.adyen.com/api-explorer/Checkout/latest/post/payments/(paymentPspReference)/refunds
- https://docs.adyen.com/unified-commerce/pay-by-link/create-payment-links/api/
- https://docs.adyen.com/development-resources/webhooks/, /webhook-types/, /secure-webhooks/verify-hmac-signatures/
- https://docs.adyen.com/development-resources/currency-codes/
- https://docs.adyen.com/online-payments/classic-integrations/hosted-payment-pages/hmac-signature-calculation/
