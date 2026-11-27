# Stripe

International card and wallet payments. A PaymentIntent is created on the server, the customer pays in your own front end
with the `client_secret`, and Stripe sends events. Refunds go through the API.

Status: Spec (public API reference; synthetic fixtures in `fixtures/`; no account used). Runs: trigger `payment_event`, `get_payment_intent`, `get_event`, `create_payment_intent`, `create_refund` (the last two send form bodies and require the rangka-os release carrying contract 0083). Still experimental: the Stripe-Signature check.

## Covers

- Trigger `payment_event` (webhook): `payment_intent.succeeded`, `payment_intent.payment_failed`,
  `payment_intent.canceled`, `charge.refunded`. Emits `event_ref`, `gateway_ref` (the PaymentIntent id), `external_id`,
  `amount`, `currency`, and the flags `paid`, `failed`, `canceled`, `refunded`, `fully_refunded`.
- Actions: `get_payment_intent`, `get_event` (the confirm action), `create_payment_intent`, `create_refund` (`encoding: form`, Idempotency-Key header, retried on 429 and 5xx because the key makes a repeat safe).

## Setup (owner)

1. Dashboard Stripe > Developers > API keys: copy the secret key (`sk_test_...` for test, `sk_live_...` for real, or a
   restricted key with write on PaymentIntents and Refunds, read on Events) into the `secret_key` field.
2. Developers > Webhooks > Add endpoint. URL: `https://<your-rangka-host>/hooks/<org>/stripe/payment_event`. Subscribe to
   the four events above only. Copy the signing secret (`whsec_...`) into `webhook_secret`.
3. A flow that records money starts with `if: event.paid` and holds `gateway_ref` in its claim.

## Amounts and rupiah

Stripe uses the smallest unit of each currency and the connector passes `amount` and `currency` through unchanged.
**IDR is a two-decimal currency at Stripe** (docs.stripe.com/currencies: minimum 0.50 IDR, maximum 9,999,999,999.99 IDR
as `999999999999`), so Rp 150.000 is `amount: 15000000`. A flow booking Rangka money (rupiah integers) divides by 100 for
`idr` and multiplies by 100 before `create_payment_intent` / `create_refund`. JPY and other zero-decimal currencies need
no scaling. Currency codes are lowercase.

## How the webhook is trusted

Stripe signs with `Stripe-Signature: t=...,v1=...` (HMAC-SHA256 of `t.rawBody`, 5 minute tolerance). The kernel's verify
block cannot read that header, so the trigger confirms every event with Stripe instead: `confirm: get_event` fetches
`GET /v1/events/{id}` and everything flows act on comes from that answer. A forged body starts nothing. Events are kept
30 days by Stripe, so a redelivery older than that cannot be confirmed.

## Needs from the kernel

- **Stripe-Signature check** (`experimental.webhook_verify`): parse `t` and every `v1` out of one header, HMAC-SHA256
  over `<t>.<raw body>` with the `webhook_secret` (every accepted version), accept if any `v1` matches, reject outside a
  300 second tolerance. Ignore `v0`, `secret`, `destination` and `payload` entries.

The form bodies need the rangka-os release carrying contract 0083 (`request.encoding: form`); nothing else is missing for the two create actions.

## Sample answers

`create_payment_intent` answer (`POST /v1/payment_intents`, amount 2500 usd, `metadata[external_id]=INV-2026-00007`):

```json
{"id": "pi_contoh0001", "object": "payment_intent", "amount": 2500, "amount_received": 0, "currency": "usd",
 "status": "requires_payment_method", "latest_charge": null, "livemode": false,
 "metadata": {"external_id": "INV-2026-00007"}, "client_secret": "pi_contoh_secret_contoh"}
```
Maps to `gateway_ref: pi_contoh0001`, `status: requires_payment_method`, `amount: 2500`, `currency: usd`, `client_secret`.

`create_refund` answer (`POST /v1/refunds`, payment_intent pi_contoh0001, amount 1000):

```json
{"id": "re_contoh0001", "object": "refund", "amount": 1000, "charge": "ch_contoh0001", "currency": "usd",
 "payment_intent": "pi_contoh0001", "reason": "requested_by_customer", "status": "succeeded",
 "metadata": {"external_id": "RET-2026-00001"}}
```
Maps to `refund_ref: re_contoh0001`, `status: succeeded`, `amount: 1000`, `gateway_ref: pi_contoh0001`, `charge_id: ch_contoh0001`.

## Sources

- https://docs.stripe.com/api/payment_intents/create, /api/payment_intents/object, /api/refunds/create,
  /api/events/retrieve, /api/charges/object, /api/idempotent_requests
- https://docs.stripe.com/webhooks (verify manually), https://docs.stripe.com/currencies, https://docs.stripe.com/rate-limits
