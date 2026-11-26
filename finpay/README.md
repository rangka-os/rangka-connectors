# Finpay

Payment Gateway Hosted Payment: `create_payment_page` returns the Finpay page URL, `get_status` checks an order, and trigger
`payment_notified` receives the callback and confirms it with `get_status` before any flow runs.

## Setup (owner)
1. Dashboard Finpay > Access Keys: take the Merchant Id and Merchant Key (sandbox keys for tests).
2. Store `basic_token` = base64 of `MerchantId:MerchantKey` (`echo -n ID:KEY | base64`), `merchant_key`, and `api_host` (`devo.finnet.co.id` or `live.finnet.co.id`).
3. Pass `/hooks/<org>/finpay/payment_notified` as `notify_url` (callbackUrl) when creating a page.

## Money semantics
`gateway_ref` is the order id (`<invoice>_<attempt>` from the second page); `external_id` is the invoice. `paid` needs Finpay's own status answer to say PAID or CAPTURED for the same order id and amount; `refunded` for REFUNDED or PARTIALLY_REFUNDED.

`channel`, `payment_ref` and `paid_at` come from the callback body and are display-only: neither signed nor confirmed, flows must not book from them.

## Needs from the kernel
- Callback signature (`experimental.verify`): HMAC-SHA512 over the JSON of the body without `signature`. Not needed for money while the status confirm is in place; it would only reject forged callbacks earlier.
- Basic auth with a password (the kernel's `basic` type sends an empty password), hence the stored `basic_token`.

## Sources
https://docs.finpay.id/finpay-pg/authorization-and-headers, /hosted-payment, /after-payment/notification-callback, /after-payment/status-check-payment-gateway, https://docs.finpay.id/appendix/enumeration/status-list
