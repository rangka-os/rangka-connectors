# Adyen

Payment links (Pay by Link) and refunds through Checkout API v72, with standard webhook notifications.

Status: Spec (public API reference; synthetic fixtures in `fixtures/`; no account used).

## Covers

- Trigger `payment_notified` (webhook, `Authorization` header checked): AUTHORISATION, REFUND, CANCELLATION, CHARGEBACK,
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
   `https://<your-rangka-host>/hooks/<org>/adyen/payment_notified`. Set a username and password. Adyen sends them in the header of
   each notification; the docs name neither the header nor its format (unverified: `Authorization: Basic <base64(username:password)>`).
   Send a test notification, read the header, and put its exact value into `webhook_authorization`. Under Security generate the HMAC key and put it in
   `hmac_key`. Enable OFFER_CLOSED if you want expiry events.

## Amounts and rupiah

Adyen takes integers in the minor unit from its own decimals table, which leads over ISO 4217. **IDR has 0 decimals at
Adyen**, so Rp 150.000 is `amount: 150000`, the same as the Rangka rupiah integer. USD and EUR have 2 decimals (2500 =
25,00), JPY and KRW 0. Note the difference with Stripe, where IDR is two-decimal. `currency` is upper case and passed
through.

## Needs from the kernel

- **HMAC check of the body** (`experimental.webhook_verify`): `additionalData.hmacSignature` =
  base64(HMAC-SHA256(hex-decoded key, `pspReference:originalReference:merchantAccountCode:merchantReference:amount.value:amount.currency:eventCode:success`)),
  empty fields as empty text. The 0.5 body-field signature is a plain hash, not an HMAC, and takes no hex-decoded key.
  Until then only the basic-auth header is checked, which proves a shared secret but not an unmodified body: keep HTTPS only.

## Not verified against the docs

- The basic-auth header name and format (the secure-webhooks page says only that credentials are in the header).
- HMAC escaping of backslash and colon for webhooks: the webhook page omits it; the hosted-payment-pages HMAC page
  (`/online-payments/classic-integrations/hosted-payment-pages/hmac-signature-calculation/`) escapes `\` as `\\` and `:` as `\:`.
- Acknowledgement: the docs say respond 2xx; no `[accepted]` body is claimed.
- One item per delivery: the webhook-types page says JSON and HTTP POST webhooks carry one item (SOAP up to six), so emits read
  `notificationItems[0]`; the checker cannot evaluate `for_each`, so a delivery with more items would lose the rest.

## Sources

- https://docs.adyen.com/api-explorer/Checkout/latest/post/paymentLinks
- https://docs.adyen.com/api-explorer/Checkout/latest/post/payments/(paymentPspReference)/refunds
- https://docs.adyen.com/unified-commerce/pay-by-link/create-payment-links/api/
- https://docs.adyen.com/development-resources/webhooks/, /webhook-types/, /secure-webhooks/verify-hmac-signatures/
- https://docs.adyen.com/development-resources/currency-codes/
- https://docs.adyen.com/online-payments/classic-integrations/hosted-payment-pages/hmac-signature-calculation/
