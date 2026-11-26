# Akulaku (research note, no connector.rk)

## Status

No connector. Akulaku's own merchant API for Akulaku PayLater (the buy-now-pay-later checkout) has no public
documentation that could be read on 26 Nov 2026, so no endpoint, signature or callback field is written down here.

## What exists

- `https://www.akulaku.com/develop` ("Akulaku Pay - Terhubung ke Merchant Mitra") answers with an empty page to an
  automated fetch (the body is only a title); search snippets describe a change history from 2017 to 2018 for
  Generate Order and signature examples, so what is there looks dated.
- `https://test-developer.akulaku.com/` (the "akulaku open platform") refused the connection, and
  `developer.akulaku.com` answered 405 to a plain request. The community package `yc-hwc/laravel-akulaku` calls that
  platform's Open API (`/v1/open/order/list`, a shop authorization flow with `clientId` and `redirectUri`,
  `appId`, `accessToken`, `privateKey`). That is the shop and order side of the Akulaku marketplace, not the BNPL
  checkout, and the README does not say how `privateKey` signs.
- Akulaku PayLater is sold to merchants through payment gateways, which publish their own contract for it. These are
  the gateways' APIs, not Akulaku's:
  - Midtrans: Core API `payment_type: akulaku` (Charge returns a `redirect_url`; status changes arrive as the usual
    Midtrans notification, `signature_key` included). Midtrans's page lists no refund for Akulaku.
  - DOKU: Direct API Non-SNAP, Akulaku (generate order, refund of the full amount only, HMACSHA256 header signature).

## How to get access

A merchant either signs up with Akulaku directly (merchant partnership page on `akulaku.com`, which hands out the
integration spec and credentials once the account is approved) or turns Akulaku on in a gateway account it already
has. Without a signed Akulaku merchant account the spec is not available to read.

## What the connector would do

- Checkout: create an order with the invoice number, amount and items, and return the Akulaku payment URL.
- Status callback: verify the callback's signature, confirm it with an order-status call, and emit `gateway_ref`,
  `external_id`, `paid`, `refunded` and `paid_amount` like `midtrans` and `atome` do.
- Refund: one refund action, idempotent on a refund id.

Until then, an owner who wants Akulaku can use the existing `midtrans` connector: add `akulaku` to `methods` of
`create_snap` (Snap `enabled_payments`; check the value name in the Midtrans Snap docs) if the Midtrans account has Akulaku enabled. The Midtrans notification then
carries `payment_type: akulaku`, and `payment_notified` handles it (channel `akulaku`).

## Sources

- https://www.akulaku.com/develop
- https://test-developer.akulaku.com/ (not reachable)
- https://github.com/yc-hwc/laravel-akulaku
- https://docs.midtrans.com/reference/akulaku-1
- https://developers.doku.com/accept-payments/direct-api/non-snap/paylater/akulaku
