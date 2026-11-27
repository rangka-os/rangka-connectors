# woocommerce: a WooCommerce store on the owner's own site

`hosts:` lists the owner's domain as an `any_domain` entry (the auth field `site_host`). **Requires the rangka-os release carrying contract 0082** (per-account hosts). Everything declared can run once it is in; the keys stay in the query until the kernel can send Basic with a user and a password. **Risk:** the keys go to the domain the owner types (https only, public addresses only; the validator warns `account_host_any_domain` and the catalogue shows `host_risk: any_domain`). A store on a LAN needs `RANGKA_CONNECTOR_EGRESS_ALLOW` on a self-hosted kernel. Status: **Spec**, checked against synthetic fixtures only (no site yet). REST API v3 (`/wp-json/wc/v3`), docs https://woocommerce.github.io/woocommerce-rest-api-docs/.

## What it covers

| | Name | WooCommerce API |
| --- | --- | --- |
| Trigger | `order_event` (order.created and order.updated; state plus flags `sold paid fulfilled cancelled refunded`) | webhook, signed `X-WC-Webhook-Signature` |
| Trigger | `product_event` (product.created and product.updated, with stock fields) | webhook |
| Action | `get_order {order_id}`, `list_orders {status, modified_after, page, per_page}` | `GET /orders/<id>`, `GET /orders` |
| Action | `update_order_status {order_id, status}` (for example `completed`) | `PUT /orders/<id>` |
| Action | `list_products {sku, search, modified_after, page, per_page}`, `create_product`, `update_product` | `GET/POST /products`, `PUT /products/<id>` |
| Action | `set_stock {product_id, quantity, revision}`, `set_variation_stock {product_id, variation_id, quantity, revision}` (absolute) | `PUT /products/<id>` and `/products/<id>/variations/<id>` |

`list_*` answers are bare JSON lists: `count` is the page size; page until `count` is below `per_page` (WooCommerce's totals are in headers the kernel does not expose).

## Setup for the owner

1. The site must serve `/wp-json/` (pretty permalinks) over HTTPS. WooCommerce > Settings > Advanced > REST API > Add key: permission Read, or Read/Write when stock and status are pushed. Copy `ck_...` and `cs_...` (shown once).
2. Fill `site_host` first (a key cannot be saved before it is set): the domain only, `toko.contoh.co.id`, without `https://`, port or path. A store in a subdirectory (`example.com/shop`) is not supported: the path is refused. Then `consumer_key`, `consumer_secret` and `webhook_secret` (any text you choose). Changing `site_host` later deletes the stored keys (they belong to the site they were entered for), so paste them again. Keys are saved for the site shown in the form.
3. WooCommerce > Settings > Advanced > Webhooks > Add webhook, Status Active, **Secret = the same text as `webhook_secret`**, API version WP REST API Integration v3:

   | Topics | Delivery URL |
   | --- | --- |
   | Order created, Order updated | `/hooks/<org>/woocommerce/order_event` |
   | Product created, Product updated | `/hooks/<org>/woocommerce/product_event` |

   The kernel verifies `X-WC-Webhook-Signature` (base64 HMAC-SHA256 of the raw body). The topic is a header the kernel cannot read in `emit`, so the trigger emits the order's state; flows filter on flags and key on `channel + ':' + order_id + ':' + status`. Saving a webhook sends a form-encoded "ping" the kernel refuses (JSON only); it shows as failed in WooCommerce and does no harm. WooCommerce disables a webhook after 5 consecutive failures. `*.deleted` topics send only an id and are not covered.

## Mapping to Rangka

- Stock is mastered in Rangka: `set_stock` sends an absolute `stock_quantity` with `manage_stock: true`; `revision` (milliseconds) only feeds the kernel's idempotency key, WooCommerce has no idempotency header.
- `sold` = status `processing` or `completed`. `pending` and `on-hold` (bank transfer, cash on delivery on some setups) are not sold: flows read `payment_method` for those. `cancelled` and `refunded` are their own flags; `failed` sets none. `paid` is true only for a paid order that still stands (WooCommerce keeps `date_paid_gmt` on refunded, cancelled and failed orders, so those are excluded); flows book from `sold`.
- `update_order_status` needs `revision` (milliseconds) in its idempotency key so a repeated transition is not dropped; `create_product` retries only on 429 (no idempotency key).
- No buyer data: `billing`, `shipping`, `customer_*` and IP keys are never read or emitted; `lines` is `line_items` unchanged (sku, quantity, price). Amounts are decimal texts; convert with `double()`.

## Needs from the kernel

- **HTTP Basic with a user and a password.** WooCommerce Basic is `consumer_key:consumer_secret`; the kernel's `basic` sends the first secret with an empty password. Until then every action sends the keys as query parameters (documented for HTTPS), with `allow_secret_in: [query]` and the validator's `secret_in_query` warning (8 warnings, one per action). Use the least permission each task needs.
- Response headers (`X-WP-Total`, `X-WP-TotalPages`, `Link`) for paging.

## Sources

- https://woocommerce.github.io/woocommerce-rest-api-docs/ (authentication, webhooks, orders, products, product variations)
