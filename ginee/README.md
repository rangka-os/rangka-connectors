# Ginee

Omnichannel hub (Advance Intelligence Group). Rangka connects once to Ginee; orders of every marketplace linked in
Ginee (Shopee, Lazada, Tokopedia, TikTok, Blibli, Bukalapak, Zalora ...) arrive as the shared events of
`marketplace/README.md`. `channel` is `ginee`; `storefront` is Ginee's channel code (`SHOPEE_ID`, `TOKOPEDIA_ID` ...).

**Do not connect the same marketplace both directly (`shopee/`, `tiktok_shop/`) and through Ginee.** Orders would be
staged twice and two systems would push stock for the same SKU.

**No call can succeed until the kernel supports a placeholder-aware signing prefix** (see "Needs from the kernel"):
every Ginee request needs `Authorization: <access key>:<signature>` and the kernel cannot build it today.

## Covers

- Trigger `order_changed` (poll, 10 min): `list_orders` (the kernel reads one page of 100; that a relay follows `nextCursor` is unverified, none exists for Ginee) then `get_orders`; flags `sold`, `shipped`, `completed`,
  `cancelled` derived from `orderStatus` (a COD order in `PENDING_PAYMENT` is `sold`). Times are Unix seconds. No buyer data is emitted.
- Trigger `ginee_pushed` (webhook): hint only, Ginee documents no signature.
- Actions: `list_orders`, `get_orders`, `update_stock` (spare stock `OVER_WRITE`, with `revision`), `get_tracking`.
- No `order_settled`: Ginee's Open API has no settlement/payout endpoint. Payouts stay with the marketplace's own
  statements.

## Setup (owner)

1. Ask Ginee for Open API access; they give an Access Key and a Secret Key.
2. Enter in Rangka: Access Key, Secret Key, server (`api.ginee.com`), country code `ID`, and the Ginee warehouse id
   (`WW...`) whose spare stock Rangka drives.
3. Make each Ginee master SKU equal the item's `sku` in Rangka.
4. Webhook (optional, hint only): send Ginee staff the URL `/hooks/<org>/ginee/ginee_pushed` (one endpoint per module;
   subscribe the Order module).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `genie-sandbox.advai.net`; production uses `api.ginee.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Signing: `Authorization: <access key>:<base64 HMAC-SHA256(secret, "POST$/path$")>`. `auth.sign` can sign the line
  but its `prefix` is literal, so the owner's access key cannot be put before the signature. Needs a placeholder-aware
  prefix. Recorded under `experimental.sign`.
- No webhook verification exists to check (Ginee documents none).

## To confirm

- Stock path (the batch path used here can set 0 and takes up to 20 items per request, one item sent per call; the other cannot set 0): `/openapi/v1/oms/stock/spare-stock/update` vs `/openapi/warehouse-inventory/v1/update-spare-stock`
  (two Ginee pages).
- Sandbox host `genie-sandbox.advai.net` appears only in a cURL example.
- `data.more` (end of paging) is documented only in an example.

## Sources

https://doc.ginee.com/ , `_get_started.html` (signature, headers), `_dictionary.html` (statuses, channels),
`_web_hooks.html`, `api/order/_list_order_v2.html`, `api/order/_get_order_details.html`,
`api/warehouseInventory/_spare_stock_update.html`.
