# Lazada

Orders, fee lines and stock of one Lazada Indonesia shop, for the shared mapping in `marketplace/README.md`. Spec only:
no account was used; paths and fields come from Lazada's official API reference (read as JSON from
`https://open.lazada.com/handler/share/apidoc/getApi.json?path=<path>`; pages: `https://open.lazada.com/apps/doc/api?path=<path>`).

## What it covers

| Trigger | Reads | Notes |
|---|---|---|
| `order_changed` (10 min) | `/orders/get` by `update_after` (two days back; sent as `2026-11-25T00:00:00Z`, Lazada's examples use `+08:00`: confirm the `Z` form in the sandbox), then `/order/items/get` per order | flags below |
| `order_settled` (1 h) | `/finance/transaction/details/get` (last month), then the same per order (`trade_order_id`, last 3 months) | fee lines, see below |

Actions: `list_orders`, `get_order_detail`, `list_settlements`, `get_settlement`, `get_tracking`. `update_stock` is under
`experimental.actions` (rule 14): `/product/price_quantity/update` takes the form parameter `payload` (an XML string).

## Order flags (Lazada has no single order status)

`/orders/get` gives `statuses[]`, the unique statuses of the order's items (official list: `unpaid`, `pending`,
`repacked`, `packed`, `ready_to_ship_pending`, `ready_to_ship`, `shipping`, `delivered`, `lost`, `failed`, `canceled`,
`returned`, `damaged_by_3pl`, `lost_by_3pl`). The connector derives the contract's flags from that set:

| Flag | Rule |
|---|---|
| `sold` | no item `unpaid`, and at least one of `pending`, `repacked`, `packed`, `ready_to_ship_pending`, `ready_to_ship`, `shipping`, `delivered` |
| `shipped` | `sold`, no item in `pending`/`repacked`/`packed`/`ready_to_ship_pending`/`ready_to_ship`, at least one `shipping` or `delivered` |
| `completed` | `sold`, no item before `delivered`, at least one `delivered` (Lazada has no completed status) |
| `cancelled` | every item `canceled` (`statuses` is exactly `['canceled']`) |
| none | `unpaid`, or only `returned`/`failed`/`lost`/`damaged_by_3pl`/`lost_by_3pl` |

Assumption to confirm in the sandbox: `pending` means paid (or cash on delivery) and not yet packed, `unpaid` means
awaiting payment. An order with some items cancelled goes on (`sold`, not `cancelled`): the staging flow skips the lines
whose `status` is `canceled` and reverses a staged line whose status became `canceled` (key `... :line_cancelled`).
Returns are not read in v0.1 (marketplace rule 3).

## Units

Times are Unix seconds as the contract says: `created_at` and `updated_at` are `epoch()` of Lazada's ISO 8601 text (the
`+07:00` offset is accepted); `paid_at` is the first item's `payment_time` (milliseconds) divided by 1000, null for COD or
until paid. Lazada describes `payment_time` only as "local time": confirm the timezone in the sandbox. Money stays decimal
text as Lazada reports it (contract rule 9: a flow uses `double()`). `currency` is the constant `IDR` (the order APIs carry
none at order level). `buyer_total` is null: Lazada's order `price` excludes vouchers and `shipping_fee`, so no reported
field is what the buyer paid; flows use the lines' `paid_price`. `status` is the `statuses` list.

Lines are `/order/items/get` projected by `get_order_detail` to `order_item_id`, `sku` (seller SKU), `name`, `item_price`,
`paid_price`, `status`, `product_id`, `sku_id`, `tracking_code`, `shipment_provider`, `payment_time`: quantity is 1 per
entry (one entry per unit, as TikTok Shop; to confirm in the sandbox). Lazada rows are in the contract's "Lines per marketplace".

## Settlement

Lazada reports one fee line per fee per order item and no per-order net. `order_settled` therefore emits `net`,
`adjusted_net`, `commission_fee`, `service_fee`, `transaction_fee` and `withheld_tax` as null (the contract allows null when
the vendor has no such single line) and `income` = the order's lines unchanged (`fee_type`, `fee_name`, `transaction_type`,
`amount` negative for a cost, `WHT_amount`, `VAT_in_amount`, `paid_status`, `order_no`, `orderItem_no`). `settled_at` is null because `transaction_date` is text such as `26 Nov 2026`, which `epoch()` cannot read. The list returns one line per fee, so an order repeats in `each:`; every repeat emits the same event and the kernel drops it. A flow books an order only when every line has
`paid_status == 'Yes'` and sums the lines it books from `income`. The `fee_type` ids (16 Commissions, 3 Payment Fee, 13 Item
Price Credit, 8 customer shipping, 7 shipping charged by Lazada) are from Lazada's legacy Seller Center page
(`https://lazada-sellercenter.readme.io/docs/gettranscationdetails`), not the Open Platform reference: confirm in the sandbox.

## No buyer data

No event carries `customer_first_name`, `address_billing`, `address_shipping`, `recipient_info` or `buyer_note`
(Lazada returns them in `/orders/get` and has no field filter, but the trigger emits chosen fields only). `buyer_id` and the rest of the item answer are dropped by the projection in `get_order_detail`.

## Setup for the owner

1. Register at https://open.lazada.com, create an app in the App Console, note `app_key` and `app_secret`.
2. The shop owner authorizes the app; exchange the code at `https://auth.lazada.com/rest/auth/token/create`
   (official: `.../getApi.json?path=/auth/token/create`). The answer carries `access_token`, `refresh_token`, `expires_in`,
   `refresh_expires_in`, `country_user_info` (seller id). Token lifetimes: read `expires_in`/`refresh_expires_in`. A
   third-party PHP wrapper (laraditz/lazada) states 30 and 180 days live, 7 and 30 days in test: not from Lazada.
3. Enter `app_key`, `app_secret`, `api_host` (`api.lazada.co.id`), `access_token`, `refresh_token`.
4. Each country has its own host and its own authorization; one shop per company.
5. No webhook is used: Lazada's push mechanism was not read and flows take nothing from a push.

## Needs from the kernel (all under `experimental:`)


- Query signing (part A): `sign` = UPPER-CASE hex HMAC-SHA256, key `app_secret`, over the API path (`/orders/get`, without
  `/rest`) + every parameter sorted by name as name+value (system parameters `app_key`, `timestamp` in milliseconds,
  `sign_method=sha256`, `access_token` and business ones, `sign` excluded). Source: signing guide `docId=108068`.
- Lazada's own token refresh (part C): signed call to `https://auth.lazada.com/rest/auth/token/refresh`; the refresh token
  rotates, so the new pair must be stored.
- Form request bodies (rule 14) for `update_stock`; the reference documents no per-SKU failure list, so a flow treats a
  `code` other than `"0"` as a failed push (E501 update failed, E204 too many SKUs, E901 too frequent).
- Poll `each:`/`for_each:` read the mapped outputs (`orders`, `detail`, `lines`, `settlement`).

## Mock

`lazada/mock/lazada_mock.py serve` (dummy secret from `LAZADA_MOCK_APP_SECRET`, 127.0.0.1 only) checks every call as
Lazada documents it (app key, millisecond timestamp, `sign_method`, the UPPER-CASE HMAC-SHA256 over the path and the
sorted parameters, the access token), answers `/orders/get`, `/order/items/get`, `/finance/transaction/details/get`,
`/product/price_quantity/update` (the XML `payload` form field: absolute, refused below what open orders hold) and the
token refresh (the refresh token rotates), and simulates an order's item statuses (`/simulate/create`, `pay`, `pack`,
`ship`, `deliver` with unpaid fee lines, `release` for the payout, `cancel`, `cancel_item`). Its `poll` command signs,
pages and refreshes the way the kernel will and posts each event to `lazada_order_staged` or `lazada_order_settled`.
`tests/check_lazada_mock.py` checks it; `tests/check_marketplace_mocks.py` runs the shared marketplace suite.

## Sources

- https://open.lazada.com/apps/doc/api?path=/orders/get , /order/items/get , /finance/transaction/details/get ,
  /product/price_quantity/update , /auth/token/refresh (reference; JSON via `handler/share/apidoc/getApi.json`)
- https://open.lazada.com/apps/doc/doc?nodeId=10450&docId=108068 (signing)
- https://open.lazada.com/apps/doc/doc?nodeId=42713&docId=121234 (stock payload)
- https://lazada-sellercenter.readme.io/docs/gettranscationdetails (legacy fee type ids, third-party-style wording flagged above)
