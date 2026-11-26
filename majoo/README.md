# majoo (research note, no connector.rk)

## Status
Research note. majoo has an Open API, but its documentation is not public: it is sent only after a paid application is
approved. No endpoint, field or auth scheme can be cited, so there is no `connector.rk` (rule 3).

## What exists
- "Open API majoo" (https://majoo.id/majoo-api): lets a merchant pull merchant identity, outlet details, sales (orders,
  products, transaction history) and inventory (product, sales, warehouse stock) into its own systems.
- A separate "Consumer App API" track for third parties connecting to active merchants, with a per-transaction charge.
- The page lists no endpoints and no public docs.

## How to get access
1. Submit https://majoo.id/majoo-api/request and wait for a majoo consultant.
2. Requirements stated on the page: active majoo Prime subscription, at least one outlet, the integration fee, a
   committed schedule; the merchant's own IT team does the integration.
3. After approval majoo generates a token and sends the API documents. Integration is said to take 1 to 2 months.
4. Fees on the page: Rp25,000,000 the first year, then Rp12,000,000 a year; Consumer App API adds 3.5% per
   transaction (one pricing card says 5%: confirm with majoo). Hotline 1500 460.
   A third-party listing says the auth is OAuth 2.0 and mentions webhooks and GraphQL: unverified, ignore until the
   documents arrive.

## What the connector would do
Once the documents are in hand, same shape as `moka/`: poll `transaction_created` per outlet over a two-day re-read window
(late refunds, offline syncs), `list_outlets`, `list_items`; money in whole rupiah, times in Unix seconds via `epoch()`.
Because the integration costs Rp25 million a year, a merchant switching away from majoo will usually not buy it: the
practical route is the report export.

## Mapping to rangka-apps `outlet_sales`
Same as Pawoon: a new POS API needs its own staging pair (`majoo_transaction`, `majoo_sale_line`), flow
`majoo_transaction_staged`, outlet fields `majoo_outlet_id`, `majoo_name`, `majoo_api_from`, and a `majoo` sales source;
the `moka_*` models are Moka-only. Today the generic `pos_sales_file` import (Tanggal, No struk, Jenis, SKU, Qty,
Penjualan kotor, Diskon, Retur) takes a majoo sales report export, which is what a side-by-side migration should use.

## Sources
- https://majoo.id/majoo-api
- https://majoo.id/majoo-api/request
- https://platform.softwareone.com/product/majoo-api/PCP-4475-4312 (third-party marketplace listing, secondhand: sales and outlet sync; not used for any endpoint or price)
