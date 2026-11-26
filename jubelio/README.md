# Jubelio

Omnichannel hub with a WMS. Rangka connects once to Jubelio; orders of the marketplaces linked in Jubelio arrive as the
shared `order_changed` event of `marketplace/README.md` (`channel` `jubelio`, `storefront` the channel name Jubelio
reports, e.g. Shopee or Tokopedia).

**Do not connect the same marketplace both directly (`shopee/`, `tiktok_shop/`) and through Jubelio.** Orders would be
staged twice and stock pushed from two systems.

**Status: Spec for orders only.** No stock push and no settlement trigger (see below).

## What is public

- **Jubelio API Reference** (https://docs.jubelio.com redirects to https://docs-wms.jubelio.com, Redoc over
  `dist.yaml`, base `https://api2.jubelio.com`): the seller-account API, about 260 operations: sales orders, invoices,
  inventory and adjustments, products, contacts, purchasing, locations, WMS, webhooks. This is what the connector uses.
- **Jubelio Open API / App Platform** (https://github.com/rosyidi-jubelio/poc-web-developer_docs, committed
  `openapi/openapi.yaml`, version 0.2.0-draft, staging host only): OAuth apps installed from the Jubelio App Store.
  Public modules: Auth, Merchant Info, Catalogue (categories, products, prices), WMS (locations only), Finance
  (invoices, sales orders and `.../escrow`, journals, ...) and Reference. The repository says Orders is unpublished,
  Finance is still a slice, and the module has no stock endpoint. Not used; a candidate once it is final.

## Covers

- `order_changed` (poll, 10 min): `GET /sales/v2/orders/` (modified in the last two days; the kernel reads one page of
  100) then `GET /sales/orders/{id}` for the lines. Flags from `wms_status`, `is_paid`, `is_cod`, `is_canceled`.
  Buyer data is read by the call but never emitted.
- `salesorder_pushed` (webhook): hint only.
- Actions: `list_orders`, `get_order`, `get_tracking`.

## Not built

- **Stock push (`update_stock`)**: the documented write is `POST /inventory/adjustments/`, a delta that needs cost and
  account and books a real stock adjustment in Jubelio. There is no documented absolute-quantity call
  (`/marketplace/update-stock` appears only in the rate limits). Stock sync from Rangka is therefore open.
- **Settlement (`order_settled`)**: per-order `escrow_amount` and `escrow_list` have a marketplace-specific shape and
  no release event; `GET /sales/settlements/` lists cash-bank settlement documents.
- Returns (not read in v0.1).

## Setup (owner)

1. Create a dedicated Jubelio user. `POST /login` with its email and password returns a token.
2. Paste the token into Rangka. Its lifetime is not documented and the kernel cannot log in by itself, so replace it
   when calls answer 401.
3. Webhook (optional, hint only): Jubelio Pengaturan > Developer > Webhook, set the Webhook Secret Key, and register
   `/hooks/<org>/jubelio/salesorder_pushed` for the update-salesorder action.
4. Make the item code in Jubelio equal the item's `sku` in Rangka.

## Needs from the kernel

- A login call that refreshes the token (`experimental.login`; also needs email and password as auth fields).
- Webhook verification: Jubelio signs with sha256(stringified body + secret), header name only in an image of the docs.

## To confirm on an account

The detail's own `wms_status` values (the documented list is the list filter's enum), and the order and money field
types in the detail answer.

## Sources

- https://docs-wms.jubelio.com/ and https://docs-wms.jubelio.com/dist.yaml
- https://github.com/rosyidi-jubelio/poc-web-developer_docs
