# tiktok_shop

TikTok Shop Partner API: orders and stock of one shop. Status: spec, no account used, fixtures are synthetic. Request signing and token
refresh are described under `experimental:`.

## Webhook: `webhook_received` (requires the rangka-os release carrying contract 0086)

Register `https://<your site>/hooks/<org>/tiktok_shop/webhook_received` per shop and topic (Partner Center, or `PUT /event/202309/webhooks`).
The push is a hint only (order status change, cancellation, return): no money, no lines, no flow books from it; the `order_changed` poll
reads the orders.

- Verified: `Authorization` is the lower-case hex HMAC-SHA256, keyed with `app_secret`, of `app_key + raw body`, no prefix. The kernel signs
  `{auth.app_key}{body.raw}`, so `app_key` and `app_secret` must both be filled in.
- The body carries a `timestamp` (covered by the raw-body signature) but no header timestamp is signed, so there is no freshness window.
  Pushes are delivered at least once: `notification_id` (`tts_notification_id`) is the idempotency key.
