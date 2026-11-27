# PayPal

International PayPal payments through REST: Orders v2 (create, capture), Payments v2 (refund), and webhooks.

Status: Spec (public API reference; synthetic fixtures in `fixtures/`; no account used).

## Covers

- Trigger `payment_event` (webhook): `CHECKOUT.ORDER.APPROVED`, `PAYMENT.CAPTURE.COMPLETED`, `.PENDING`, `.DENIED`,
  `.DECLINED`, `.REFUNDED`, `.REVERSED`. Emits `event_ref`, `gateway_ref`, `order_id`, `capture_id`, `external_id`,
  `amount`, `currency`, and `approved`, `paid`, `pending`, `failed`, `refunded`, `reversed`.
- Actions: `create_order`, `capture_order`, `get_order`, `create_refund`, `get_event` (the confirm action).

## Flow

`create_order` returns the raw `links`; the flow picks the one with `rel` `payer-action` (else `approve`) for the payer. On `event.approved` a flow calls
`capture_order` with `order_id`; `event.paid` (capture completed) then books the money, with `capture_id` as `gateway_ref`.
`create_refund` takes that `capture_id`.

## Setup (owner)

Requires the rangka-os release carrying contract 0084 (OAuth2 grants): the kernel fetches and renews the PayPal token itself.

1. developer.paypal.com > Apps & Credentials: create a REST app (Sandbox first). Enter `client_id` and `client_secret`, and
   choose the `sandbox` or `production` environment (`api-m.sandbox.paypal.com` or `api-m.paypal.com`). That is all: the
   kernel posts `grant_type=client_credentials` to `https://<api host>/v1/oauth2/token` with HTTP Basic and keeps
   `access_token` and `expires_at` itself (leave both empty). Sandbox and live keys are separate apps: change the keys
   when you switch the environment.
2. App > Webhooks > Add webhook. URL: `https://<your-rangka-host>/hooks/<org>/paypal/payment_event`. Subscribe to the
   events above. Copy the webhook id into `webhook_id`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-m.sandbox.paypal.com`; production uses `api-m.paypal.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Amounts and rupiah

PayPal does not use minor units: `value` is a decimal text in the major unit with `currency_code` ("150.00" USD; JPY, HUF
and TWD have no decimals). The connector passes `amount` (text) and `currency` through. **PayPal's currency list has no
IDR**, so a rupiah invoice cannot be charged in rupiah: the flow converts to a listed currency and keeps the rupiah
amount on the invoice.

## How the webhook is trusted

PayPal signs with RSA headers (`PAYPAL-TRANSMISSION-SIG`, `-CERT-URL` ...), verified by PayPal itself through
`POST /v1/notifications/verify-webhook-signature`. That needs the delivery's headers and the unmodified body, which the
0.5 verify and confirm blocks do not carry. So the trigger confirms every event another way: `confirm: get_event` fetches
`GET /v1/notifications/webhooks-events/{id}` with our token and flows act on that answer only.

## Needs from the kernel

- **Webhook postback verification** (`experimental.webhook_verify`): call `verify-webhook-signature` with the delivery's
  `PAYPAL-*` headers, the `webhook_id` and the raw event, and refuse the delivery unless `verification_status` is `SUCCESS`.
  Mock events from the PayPal simulator cannot be verified this way.

- **Select a link by rel**: the kernel's CEL has `filter`, but `tests/check_fixtures.py` evaluates no macros, so
  `payment_url` (`experimental.payment_url`) cannot be an output yet. Until then `create_order` emits `links` raw.
- **Optional body keys**: a refund with no `amount` should omit the whole `amount` object (full refund); the 0.5 body
  template sends the placeholders it is given, so an unset amount may go out as an empty value. Check before relying on it.

## Not verified against the docs

- The resource of `PAYMENT.CAPTURE.REFUNDED`: the event-names page only says it is tied to the captured payment. Whether it
  carries `custom_id` or `supplementary_data.related_ids` is a guess, and the refund fixtures are synthetic; `external_id`,
  `order_id` and `capture_id` may be null on refund events.
- The answer of `verify-webhook-signature` (`verification_status` of `SUCCESS`): not on the pages read.
- That `GET /v1/notifications/webhooks-events/{id}` returns the stored event: the docs show it only as a `self` link and a
  one-line description.

## Sources

- https://developer.paypal.com/docs/api/orders/v2/, /docs/api/payments/v2/, /docs/api/webhooks/v1/
- https://developer.paypal.com/api/rest/webhooks/rest/, /api/rest/webhooks/event-names/, /api/rest/authentication/,
  /docs/api/reference/currency-codes/
