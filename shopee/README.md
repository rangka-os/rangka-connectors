# shopee

Shopee Open Platform (Open API v2): orders, settlements and stock of one Shopee shop. Status: spec, no account used, fixtures are
synthetic. Request signing and token refresh are described under `experimental:` (the kernel cannot sign into the query yet).

## Webhook: `push_received` (requires the rangka-os release carrying contract 0086)

Shopee posts one callback URL per app: register `https://<your site>/hooks/<org>/shopee/push_received` in the app's push settings.
The push is a hint only (order status code 3, tracking number code 4): it carries no lines and no money, and no flow books from it.

- Verified: `Authorization` is the hex HMAC-SHA256, keyed with `partner_key`, of `<callback url>|<raw body>`
  (https://open.shopee.com/developer-guide/229). The kernel signs `{request.url}|{body.raw}`.
- **Set `auth.issuer` in `system.rk` to the public https origin of the site.** `{request.url}` is that origin plus the hook path, and it
  has to equal the callback URL registered in the Shopee app exactly. Without `auth.issuer` the kernel guesses from the Host header, which
  breaks behind a TLS proxy (and the validator warns).
- The body carries a `timestamp` (covered by the raw-body signature) but Shopee signs no header timestamp, so there is no freshness window.
- Orders still arrive through the `order_changed` poll.
