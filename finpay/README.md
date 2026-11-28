# Finpay

Requires the rangka-os release that carries contract 0087 (Basic auth with a user name and a password: `auth.basic`).

Payment Gateway Hosted Payment: `create_payment_page` returns the Finpay page URL, `get_status` checks an order, and trigger
`payment_notified` receives the callback and confirms it with `get_status` before any flow runs.

## Setup (owner)
1. Dashboard Finpay > Access Keys: take the Merchant Id and Merchant Key (sandbox keys for tests).
2. Store `merchant_id` and `merchant_key` (the kernel sends them as Basic `MerchantId:MerchantKey` itself, `auth.basic`, contract 0087).
3. Pass `/hooks/<org>/finpay/payment_notified` as `notify_url` (callbackUrl) when creating a page.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `devo.finnet.co.id`; production uses `live.finnet.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Money semantics
`gateway_ref` is the order id (`<invoice>_<attempt>` from the second page); `external_id` is the invoice. `paid` needs Finpay's own status answer to say PAID or CAPTURED for the same order id and amount; `refunded` for REFUNDED or PARTIALLY_REFUNDED.

`channel`, `payment_ref` and `paid_at` come from the callback body and are display-only: neither signed nor confirmed, flows must not book from them.

## Needs from the kernel
- Callback signature (`experimental.verify`): HMAC-SHA512 over the JSON of the body without `signature`. Not needed for money while the status confirm is in place; it would only reject forged callbacks earlier.

## Sources
https://docs.finpay.id/finpay-pg/authorization-and-headers, /hosted-payment, /after-payment/notification-callback, /after-payment/status-check-payment-gateway, https://docs.finpay.id/appendix/enumeration/status-list
