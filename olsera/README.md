# olsera: Olsera POS

Status: **Spec**, checked against nothing live (no Olsera account). The Open API is public and documented, but **its answers
are not**: the docs list endpoints and request parameters and show no sample response for orders, stores or products. So the
actions return the whole answer (no `output:`), there is no poll trigger yet, and the only trigger is the status webhook, whose
payload is documented.

## What it covers

| | Name | Olsera API (`https://api-open.olsera.co.id/api/open-api/v1/en/...`) |
| --- | --- | --- |
| Trigger | `status_changed` (webhook) | `openOrderUpdateStatus`, `returnOrderUpdateStatus`, `openPurchaseUpdateStatus` and purchase-return callbacks |
| Action | `list_stores`, `get_store` | `global/store`, `global/store/detail?id=` |
| Action | `list_products`, `get_product` | `product` (`collection_id`, `search`, `per_page`, `page`), `product/detail?id=` |
| Action | `list_closed_orders`, `get_closed_order` | `order/closeorder` (`start_date`, `end_date`, dates), `order/closeorder/detail?id=` |
| Action | `list_cancelled_orders`, `list_sales_returns` | `order/cancelledorder`, `order/salesreturn` |

Webhook payload (documented): `{flag_webhook, openorder_id, order_no, store_id, status, modified_time, modified_by}` (a return carries
`returnorder_id`, `return_no`; a purchase `openpurchase_id`, `purchase_no`). Order status: P delay, A confirmed, S and T sent, **Z done**,
**X cancelled**. `modified_time` is `YYYY-MM-DD HH:MM:SS` without a zone, and the webhook has no amounts: a flow must NOT act on `order_done` or `order_cancelled` from the webhook alone: the custom header is unconfirmed, so always re-read the order with `get_closed_order` (`order_id`) and act on its answer (status and amounts).

## Setup for the owner

1. Create an Olsera Open Platform account at https://docs-api-open.olsera.co.id (Console), log in with your Olsera account, pick the store and
   create an app: you get an `app_id` and `secret_key`.
2. In the app detail press **Get Token**: copy the `access_token` (valid 1 day). To get a `refresh_token` (valid 30 days), request the token by
   API: `POST https://api-open.olsera.co.id/api/open-api/v1/id/token` with form `app_id`, `secret_key`, `grant_type=secret_key`
   (the Introduction says the secret key signs the request: `hash_hmac('sha256', app_id:timestamp, secret_key)`; follow its curl example).
3. Paste `client_id` (= app_id), `client_secret` (= secret_key), `access_token`, `refresh_token` into the connector. The kernel refreshes at the
   same URL with `grant_type=refresh_token` (it also sends `client_id`, which Olsera does not list; to confirm).
4. Webhook: in the app edit page set the callback URL to `https://<your rangka host>/hooks/<org>/olsera/status_changed` and add the header
   `X-Rangka-Token: <token webhook>` ("Add more header" in the webhook setting; set the same value as `webhook_token`). One URL receives
   all four kinds; flows filter on `kind`. Olsera "verifies" a callback URL when you save it: how is not documented; if it sends a GET
   (a probe), the kernel answers only a trigger with `verify.challenge`, so saving the URL may fail: RISK, untested. Fall back to saving it before the header is required, or ask Olsera.

## Mapping to rangka-apps (`modules/outlet_sales`)

rangka-apps stages a Moka sale as `moka_transaction` and `moka_sale_line` (see `iseller/README.md` for the field list and the proposal: one shared
staging pair with a `source` field). For Olsera the needed fields are `order id`, `order number`, `store`, `date/time`, `payment`, `total`, and per
line `id`, `sku`, `name`, `qty`, `gross`, `discount`; the names in `get_closed_order` are not documented, so the mapping is written after the first real
answer. Refunds are `list_sales_returns` (status Draft/P/A/X) and `list_cancelled_orders`.

## Needs from the kernel

- Nothing for the actions and the webhook. The first token (`secret_key` grant with a signed request) is obtained outside Rangka.
- `experimental.triggers.closed_order` (poll): needs only the answer shape. It re-reads `start_date = yesterday` to `end_date = today` each time
  (the filters are dates), which covers late syncs but not a refund older than a day (use `list_sales_returns`).

## Sources

- https://docs-api-open.olsera.co.id/ (Introduction, Postman collection, Webhook pages: a single-page app whose collection is in its JavaScript)
- https://api-open.olsera.co.id/ (the live host; `GET .../order/openorder` answers 401 without a token, the token path answers 406 asking for `grant_type`)
