# iseller: iSeller POS

**BLOCKED UNTIL THE KERNEL SUPPORTS A PER-ACCOUNT HOST** (`<store>.isellershop.com`: the kernel drops a templated host and refuses to send a token to it, so no action runs today). Status: **Spec**, nothing live (no iSeller account). The three actions are the spec for when the host gap is closed; order polling is also blocked (form request bodies) and the order webhook cannot be verified.

## What it covers

| | Name | iSeller API |
| --- | --- | --- |
| Action | `list_outlets {page, page_size, modified_after, includes}` | ERP API v3 `GetOutlets` (POST, JSON) |
| Action | `get_product {sku or product_id, includes}` | ERP API v3 `GetProduct` (one product; v3 has no list) |
| Action | `list_outlet_stock {outlet_code, page, page_size}` | ERP API v3 `GetOutletInventories` (stock per product of one outlet) |
| No trigger | | `GetOrders` (Public API v2) is POST with a form body; the order webhook is signed with a plain hash. Both under `experimental:` |

Money is whole rupiah (IDR). Order times carry no zone: Public API v2 takes `time_zone` (hours, use 7) and the `epoch(order_date + '+07:00')`
mapping in `experimental.triggers` turns them into Unix seconds.

## Setup for the owner

1. Ask iSeller for API access and register an app: you get a `client_id` and `client_secret`. API documents are public PDFs
   (links under Sources).
2. The store owner approves the app: open
   `https://isellershop.com/oauth/authorize?response_type=code&client_id=<client_id>&redirect_uri=<your redirect>&state=<x>`,
   log in with the store account, grant access, then POST the returned `code` to `https://isellershop.com/oauth/token`
   (`grant_type=authorization_code`, `code`, `redirect_uri`, `client_id`, `client_secret`). The answer holds `access_token`
   (about 14 days, `expires_in` 1209599), `refresh_token` and `resource_url` (`https://<store>.isellershop.com`). The kernel does
   not run this consent flow; use Postman or curl once.
3. Paste `client_id`, `client_secret`, `access_token`, `refresh_token` and `store` (the part of `resource_url` before
   `.isellershop.com`) into the connector. The kernel refreshes at `https://isellershop.com/oauth/token` with `grant_type=refresh_token`.
   (The PDFs' Postman page names `https://api.isellershop.com/oauth/token` as the token URL; confirm with the first refresh.)

## Mapping to rangka-apps (`modules/outlet_sales`)

rangka-apps stages a Moka sale as `moka_transaction` (one per sale: `transaction_id` unique, `receipt_no`, outlet, `sold_at`, `date`,
`payment_type`, `total_collected`, `refunded`) and one `moka_sale_line` per item (`checkout` = the line's id, `sku`, `description`,
`qty`, `gross`, `discount`, `refund`, `status` staged/held/unmapped/posted), written by flow `moka_transaction_staged` from event
`moka.transaction_created`. Everything in those names is Moka's. A second POS needs either its own pair of models and flows, or one
shared staging pair with a `source` field (moka / iseller / olsera) and the flow listening to a neutral event: that is the staging
model a new POS needs (a `pos_transaction` + `pos_sale_line`, unique on `source` + `transaction_id`, and the outlet's
`<pos>_outlet_id` / `<pos>_name` / `<pos>_api_from` gate, as `outlet.moka_*` does today).

| rangka-apps field | iSeller `GetOrders` field |
| --- | --- |
| `transaction_id` | `order_id` (GUID) |
| `receipt_no` | `order_reference` |
| `outlet` match | `outlet_id` (GUID), `outlet_name`, `outlet_code` (webhook) |
| `sold_at`, `date` | `order_date` (no zone; ask `time_zone=7`) |
| `payment_type` | `transactions[].gateway` / `payment_type_name` (with `includes=Transactions`) |
| `total_collected` | `total_amount` (what the customer paid, tax and rounding in) |
| line `checkout` | `order_details[].order_detail_id` |
| line `sku`, `description` | `sku`, `product_name` (a modifier is its own detail with `product_modifier_id` and `parent_order_detail_id`) |
| line `qty`, `gross`, `discount` | `quantity`, `base_price * quantity` (or the detail's `total_order_amount`), `discount_amount` |
| refund line | `refunded_orders[]` (`refund_date`, `refund_amount`, `units_returned`, `quantity`), only with `includes=TrackInventory` |

Skip orders whose `status` is `void` or `draft`; refunds change `payment_status` to `refunded` or `partially_refunded`.

## Running beside the old POS

(Once unblocked, with form bodies.) Poll the window again every time (see `experimental.triggers.order_changed`): `time_zone` and `created_after` (both required by `GetOrders`), `modified_after` two days back, sorted by `ModifiedDate`,
so a late refund or an offline sync is read again; the kernel drops an event whose emitted fields did not change.

## Needs from the kernel

- **Form request bodies** (rule 14): `GetOrders` and `GetProducts` of Public API v2 are POST `x-www-form-urlencoded`; the PDF documents no JSON form.
  Without it there is no transaction poll and no product list.
- **Plain-hash webhook signature**: the order/refund webhooks send `Signature` = hex SHA-256 of `ApiKey + RawBody + Timestamp`
  (concatenation, not HMAC). Until the kernel can check it, the hook URL is open to forged orders, so no trigger is declared.
- **Per-store host (blocks every action)**: `<store>.isellershop.com`; `hosts:` needs an auth-derived host or a wildcard (same gap as `azure_blob`).
- **Authorization-code and client-credentials grants**: the kernel only refreshes a pasted token.
- To confirm on first contact: v3 calls are POST with a JSON body (shown for `GetProduct` only; `GetOutlets` and `GetOutletInventories` are assumed), the token URL, and `GetStoreInfo` as a GET.

## Sources

- https://www.isellercommerce.com/id/open-api (links to the documents)
- https://drive.google.com/drive/folders/1xqpcwZys8pDx9BElfO9FibsGPyq0VWXg: `iSeller - Public API v2 (new).pdf`, `iSeller - ERP API v3 v4 (new).pdf`, `iSeller Webhook Notification.pdf`
