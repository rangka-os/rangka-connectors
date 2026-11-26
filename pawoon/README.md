# Pawoon

Pull transactions, outlets and products from Pawoon POS through its Open API v1.0, to migrate history out of Pawoon and to
run Pawoon side by side with a new POS while switching. Status: Spec (fields from the official Postman documentation,
not checked against a live account).

## Covers
- Trigger `transaction_created` (poll every 5 minutes, per outlet): reads `GET /transactions` filtered by
  `start_device_timestamp` = two days back, every page, so a sale an offline till uploads late and a later void or change
  come in again; an unchanged transaction emits the same event and the kernel drops it. Emits ids, receipt code,
  `sold_at`/`created_at`/`updated_at`/`deleted_at` as Unix seconds (`epoch()`), void fields and money in whole rupiah.
- Actions: `latest_transactions`, `list_transaction_items` (lines, with modifiers), `list_outlets`, `list_items`.
- No webhook exists for sales, so nothing to register under `/hooks/...`.

## Auth setup (for the owner)
1. Pawoon back office > Aplikasi > Marketplace > Open API > create a new app. Pawoon shows the application ID
   (client_id) and secret key (client_secret).
2. Get a token once: `POST https://open-api.pawoon.com/oauth/token` with JSON
   `{"grant_type":"client_credentials","client_id":"...","client_secret":"..."}`. The answer holds `access_token`
   and `expires_in` 31536000 (about one year).
3. Paste `access_token` into the connector's Access token field. Replace it by hand before the year is up.

## Needs from the kernel
- OAuth client-credentials grant (token request with the app's id and secret, renewal before `expires_in`): the kernel's
  `oauth2` only refreshes with a refresh token and refuses a secret in a request body. Described under
  `experimental.oauth_client_credentials`.
- A poll cannot make a second call per item, so transaction lines come from `list_transaction_items`, called by the
  staging flow for each `transaction_id`.

## Mapping to rangka-apps `outlet_sales`
Moka's path is: poll -> flow `moka_transaction_staged` -> `moka_transaction` (unique `transaction_id`) + `moka_sale_line`
(one per item; a refund is its own negative line keyed by checkout id) -> `moka_daily_sales` -> draft `outlet_sales`.
Pawoon needs its own staging pair, `pawoon_transaction` and `pawoon_sale_line` (transaction id = Pawoon `id`, receipt =
`receipt_code`, line key = item `id`), a flow `pawoon_transaction_staged`, outlet fields `pawoon_outlet_id`, `pawoon_name`
and `pawoon_api_from` (the same cut-over gate as `moka_api_from`) and a Pawoon sales source. Do not reuse `moka_*`: the
names, the `source_matches_outlet` rule and the gate belong to Moka. Until then the generic `pos_sales_file` import
takes a Pawoon report export.

## Open questions (confirm once access is granted)
- Format `start_device_timestamp` accepts (doc: `<date>T<time>`; the connector sends a Z time) and the largest `per_page`.
- How a void is stored: a `void_id`/`void_master_id` pair on two rows, and what `deleted_at` on a sale means (it is set
  in the documentation's example). The connector emits the raw fields and no void flag.
- `GET /outlets` documents no page parameter and its example answer shows `per_page` 25: how a business with more outlets
  pages.
- Pawoon's pricing pages disagree on the free plan's cap (about 500 transactions a month, or 7 a day), so no figure is
  given here; check the plan before a pilot.

## Sources
- Official Postman documentation: https://documenter.getpostman.com/view/2468476/UVRGF4ms (collection JSON read via
  https://documenter.gw.postman.com/api/collections/2468476/UVRGF4ms). Changelog: 1.0.4 transactions endpoint updated
  (2021-04-14), 1.0.5 All Payment added and query params updated (2021-08-03), 1.0.8 Outlet params updated (2022-05-18),
  1.0.9 Get Transaction response updated (2022-07-06), 1.1.1 inventory endpoints (2022-11-18).
- https://docs.pawoon.com/ (the rendered reference; host open-api.pawoon.com)
- https://www.pawoon-helpcenter.com/cara-melakukan-aktivasi-open-api
- https://www.pawoon.com/pricing/ and https://www.pawoon.com/harga/
