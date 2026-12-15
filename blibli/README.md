# Blibli

Orders, settlements and stock of one Blibli store, for the shared mapping in `marketplace/README.md`.

## Status: spec, not read from Blibli's reference

Blibli's Seller API reference is a Postman workspace issued to sellers after registration at seller-api.blibli.com; no
public page states its paths or fields. This connector is written from what integrators that use the API publish
(sources below) and from an old third-party copy of a Blibli merchant API PDF. **Every path and field name is to
confirm** against the Postman workspace before a store uses it; `experimental.to_confirm` in `connector.rk` lists each
one. `blibli/mock/blibli_mock.py` follows `connector.rk`, so the shared marketplace suite runs; when the reference is
read, the connector, its fixtures and the mock change together.

What the integrators agree on, and this connector keeps:

- Every call: `Authorization: Basic base64(<API client id>:<API client key>)`, the header `Api-Seller-Key`, and the query
  parameters `requestId`, `storeId` (`10001`), `channelId`, `username`, `storeCode` and `businessPartnerCode`.
- Dates in epoch milliseconds (Asia/Jakarta), prices in IDR, paging from page 0, errors as `errorCode` and `errorMessage`
  (families `ERR-PA...` and `ERR-MA...`; `ERR-MA4033009` is a store not bound to the API client).
- Item statuses: `FP` new, `PU` waiting for pickup, `BP` ready for the seller's own delivery, `CX` in delivery by the
  seller, `D` delivered, `X` cancelled, `CR` the customer asked to cancel, `OS` out of stock.
- Rate limits: order list 100 per 30 minutes per store, order item detail 5 per 30 minutes per item, stock update 60 per
  minute per store; beyond them HTTP 429 with `errorCode` `LIMIT_EXCEEDED`. A stock update sets an exact number.
- The optional **Signature Key** of Seller API manager stays off: once set, Blibli wants a signed header on every call,
  which this connector does not send (Ginee and AnythingMCP tell sellers the same).

So the kernel can call Blibli itself: `auth.basic` and one header, nothing under `experimental:` that the kernel would
have to learn.

## What it covers

| Trigger | Reads | Notes |
|---|---|---|
| `order_changed` (10 min) | `list_orders` (orders whose last change is in the last two days, one row per item, keyed by `orderNo`), then `get_order_detail` per order | flags below; the detail is read every 10 minutes per changed order, 3 per 30 minutes, within Blibli's 5 |
| `order_settled` (1 h) | `list_settlements` (records of the last 31 days), then `get_settlement` per order | `net`, `commission_fee`, `withheld_tax` from the record; `adjusted_net`, `service_fee`, `transaction_fee` null |

Actions: `list_orders`, `get_order_detail`, `list_settlements`, `get_settlement`, `update_stock` (absolute, `revision` in
the idempotency key; a refusal is `success: false`, so `failures` is that error as a one-entry list), `get_tracking`.

## Order flags (Blibli has a status per item)

| Flag | Rule |
|---|---|
| `sold` | at least one item `FP`, `PU`, `BP`, `CX` or `D` (Blibli lists an order to the seller only once it is paid) |
| `shipped` | no item `FP`, `PU` or `BP`, and at least one `CX` or `D` |
| `completed` | at least one `D`, and no item `FP`, `PU`, `BP`, `CX` or `CR` |
| `cancelled` | every item `X` or `OS` |
| none | `CR` alone (a cancellation the seller has not answered); a status not listed above |

An item `X` or `OS` beside live items is not staged; a staged item that becomes `X` or `OS` is reversed with a negative
line (key `... :line_cancelled`), as for Lazada.

## Units

`created_at`, `paid_at`, `updated_at` are Blibli's epoch milliseconds divided by 1000. Money stays as Blibli reports it
(rule 9). `buyer_total` is the order's `totalOrderAmount` (goods and shipping). Lines are `get_order_detail` projected
to `orderItemNo`, `merchantSku` (the seller SKU, the join key), `gdnSku` (Blibli's SKU, what `update_stock` takes),
`productName`, `quantity`, `productPrice`, `finalPrice`, `orderItemStatus`, `packageId`, `awbNumber`,
`logisticsProvider`.

## No buyer data

`get_order_detail` projects the order, so `customerName`, `customerEmail`, the recipient's name, phone and address never
leave the action.

## Setup for the owner

1. Seller Center > profile menu > Seller API manager: create an API client; note the client id and key, and the Seller
   API key. Leave Signature Key off.
2. Ask Blibli seller support for the Postman documentation workspace: until its paths are checked against
   `experimental.to_confirm`, do not switch this connector on for a live store.
3. Enter `client_id`, `client_key`, `api_seller_key`, `business_partner_code` (the store code), `channel_id` (the API
   client's app name) and `username` (the Seller Center login that holds the client).

## Mock

`blibli/mock/blibli_mock.py serve` answers the calls of `connector.rk` (dummy keys from `BLIBLI_MOCK_CLIENT_KEY` and
`BLIBLI_MOCK_SELLER_KEY`, 127.0.0.1 only) and simulates an order's life (`/simulate/create`, `pack`, `ship`, `deliver`,
`settle`, `cancel`, `out_of_stock`, `request_cancel`, `next` for a 429). `poll` reads it the way the kernel's triggers do
and posts each event to `blibli_order_staged` or `blibli_order_settled`. `tests/check_blibli_mock.py` builds every
request from `connector.rk` and checks the mock's answers and refusals; `tests/check_marketplace_mocks.py` runs the
shared marketplace suite.

## Sources

- https://anythingmcp.com/guides/blibli-to-mcp (headers, query parameters, statuses, rate limits, error codes; a
  third-party connector)
- https://ginee.com/id/help/how-to-integrate-blibli-stores-into-ginee-oms/ (where the keys are found; Signature Key off)
- https://help.bigseller.pro/en_US/detail/414 (store binding)
- https://www.scribd.com/document/431492328/blibli (an old third-party copy of a Blibli merchant API PDF; dated, not an
  official source)
