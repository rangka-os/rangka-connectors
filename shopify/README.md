# shopify: online store through the Admin GraphQL API

**BLOCKED until the kernel supports a per-shop host (see Needs from the kernel).** Status: **Spec**, checked against synthetic fixtures only (no shop yet). API version pinned in every URL: `2026-10` (latest stable on 27 Nov 2026; 2027-01 is the release candidate).

The kernel has no GraphQL transport, but a GraphQL call is a JSON `POST {query, variables}`, so every action is an ordinary action whose body is the query text. Keep two things in mind when editing: every `{` in a query is followed by a space (the renderer reads `{id}` as a placeholder), and Shopify answers HTTP 200 for a bad query, a missing scope, a throttle and a refused mutation. Each action therefore exposes `errors` (and mutations `user_errors`); a flow must treat a non-empty one as a failure. The kernel's `retry:` reads HTTP statuses only, so a GraphQL throttle is not retried.

## What it covers

| | Name | Shopify API | Scope |
| --- | --- | --- | --- |
| Trigger | `order_event` (create, paid, fulfilled, cancelled, updated: the order's state and the flags `sold paid shipped fulfilled cancelled refunded`) | webhooks `orders/*` | `read_orders` |
| Trigger | `product_event` | webhooks `products/create`, `products/update` | `read_products` |
| Trigger | `inventory_level_changed` | webhook `inventory_levels/update` | `read_inventory` |
| Action | `get_order {order_id}`, `list_orders {first, after, query}` | `order`, `orders` | `read_orders` (+ `read_all_orders` past 60 days) |
| Action | `find_inventory_item {sku}` | `inventoryItems` | `read_inventory`, `read_products` |
| Action | `inventory_set {inventory_item_id, location_id, quantity, revision}` | `inventorySetQuantities` (absolute `available`) | `write_inventory` |
| Action | `list_products`, `create_product`, `update_product`, `update_variant` | `products`, `productCreate`, `productUpdate`, `productVariantsBulkUpdate` | `read_products`, `write_products` |
| Action | `subscribe_webhook {topic, callback_url}` | `webhookSubscriptionCreate` | the topic's scope |

Fulfilling an order (creating a fulfillment with tracking) is not in v0.1: shipping stays in Shopify's admin, as in the marketplace connectors.

## Setup for the owner

1. Create an app that can reach the shop (Dev Dashboard, or an existing admin-created custom app) with the scopes in the table. Copy the Admin API access token (`shpat_...`) and the app's **client secret**.
2. Fill the auth fields `access_token`, `client_secret` and `shop_domain` (`contoh-toko.myshopify.com`).
3. Register webhooks (admin: Settings > Notifications > Webhooks, or the `subscribe_webhook` action). Shopify takes one URL per subscription, and the kernel runs only the trigger in the URL:

   | Topics | URL |
   | --- | --- |
   | `orders/create`, `orders/paid`, `orders/fulfilled`, `orders/cancelled`, `orders/updated` | `/hooks/<org>/shopify/order_event` |
   | `products/create`, `products/update` | `/hooks/<org>/shopify/product_event` |
   | `inventory_levels/update` | `/hooks/<org>/shopify/inventory_level_changed` |

   The kernel verifies `X-Shopify-Hmac-Sha256` (base64 HMAC-SHA256 of the raw body, keyed with the client secret) before any flow runs. The topic header is not readable in `emit`, so the order trigger emits the order's state; flows filter on the flags (`if: event.sold`, `event.cancelled`, ...) and key on `order_ref + ':' + status`. Shopify may deliver twice and deletes a subscription after 8 failed deliveries.

## Mapping to Rangka

- Stock is mastered in Rangka: `inventory_set` sends an absolute number (computed in Rangka, buffer included) and is never read back as stock. `revision` is unique per push (milliseconds). The mutation carries `@idempotent(key:)` and `changeFromQuantity: null` (required from `2026-04`), so it needs API version 2026-04 or later.
- `sold` = paid (or partially refunded) and not cancelled. A cash-on-delivery or bank-transfer order stays `pending` until the merchant marks it paid; `payment_gateways` names the manual method so a flow can treat it as sold. A cancelled order sets `cancelled`; refunds of a completed order set `refunded` only (returns are booked by a person, as in the marketplace mapping).
- A test order (`test: true`) is never `sold`. `find_inventory_item` searches `sku:"<sku>"` quoted, so a SKU with spaces or hyphens matches whole.
- `inventorySetQuantities` `name: "available"` and `reason: "correction"` are taken from the doc examples; the full set of accepted values was not verified.
- `create_product` retries only on 429 (no idempotency key, so a retry after a 5xx could duplicate the product).
- No buyer data: no customer, email, phone or address key is read or emitted. Ids are GraphQL global ids (text), since numeric ids can exceed a JSON number's exact range. Amounts are decimal texts ("150000.00"); convert with `double()`.

## Needs from the kernel

- **Per-shop host (blocks the connector).** Every shop has its own `<shop>.myshopify.com`. The kernel matches the host exactly against `hosts:`, so `hosts:` is left out and the token is refused until `hosts:` accepts `*.myshopify.com` or an auth-derived host.
- **Client credentials grant** for Dev Dashboard apps (a 24 hour token from `POST /admin/oauth/access_token`, form body `grant_type=client_credentials`): needs form request bodies and a grant in `oauth.go`. Until then paste a permanent token (admin-created apps).
- **GraphQL errors as failures**: retry and `on_error` should be able to read `errors[].extensions.code` (`THROTTLED`) at HTTP 200.

## Sources

- https://shopify.dev/docs/api/admin-graphql/latest (endpoint, `X-Shopify-Access-Token`, cost and errors)
- https://shopify.dev/docs/api/usage/versioning and https://shopify.dev/docs/api/usage/access-scopes
- https://shopify.dev/docs/api/webhooks (topics and payloads) and https://shopify.dev/docs/apps/build/webhooks/subscribe/https (HMAC, headers, retries)
- https://shopify.dev/docs/api/admin-graphql/latest/mutations/inventorySetQuantities, `productCreate`, `productUpdate`, `productVariantsBulkUpdate`, `webhookSubscriptionCreate`; queries `order`, `orders`, `inventoryItems`, `products`
- https://shopify.dev/docs/apps/build/authentication-authorization/client-credentials-grant
