# GrabFood

**Risk: the poll reads page 0 of the order list only.** Grab pages the list (`more: true` means page + 1) and the kernel does not follow it, so a store with more orders in a day than one page holds loses orders until the relay pages. Do not rely on `order_changed` alone for a busy store.

Orders of one GrabFood store into the cashier (rangka-apps `pos` and `kitchen`), plus accept or reject, mark ready, store
pause and item out of stock. Category `sales`. Status: spec, no merchant account used.

## What it covers

| Piece | Name | Grab endpoint |
|---|---|---|
| Trigger (poll, 1 min) | `order_changed` | `GET /partner/v1/orders?merchantID&date&page` |
| Trigger (webhook, confirmed) | `order_submitted` | Grab's Submit Order webhook |
| Trigger (webhook, confirmed) | `order_state` | Grab's Push Order State webhook |
| Action | `list_orders`, `get_order` | `GET /partner/v1/orders` (by date, by `orderIDs`) |
| Action | `accept_order`, `reject_order` | `POST /partner/v1/order/prepare` (`toState` Accepted / Rejected) |
| Action | `mark_order_ready` | `POST /partner/v1/orders/mark` (`markStatus` 1) |
| Action | `get_store_status`, `pause_store` | `GET .../store/status`, `PUT /partner/v1/merchant/pause` |
| Action | `set_item_availability` | `PUT /partner/v1/menu` (item `availableStatus`, `maxStock`) |

Base URL: `https://partner-api.grab.com/grabfood` (production) or `/grabfood-sandbox` (staging), set by the environment. Grab's reference (https://developer.grab.com/docs/grab-food/) is a script-rendered page; every path, field and
enum here was read from the OpenAPI spec of Grab's official SDKs (`grab/grabfood-api-sdk-go`, `api/openapi.yaml`, v1.1.3).

## Setup for the owner

1. Ask Grab (your GrabFood account manager or integration team) for a GrabFood Partner API app: you get `client_id` and
   `client_secret`, the scope `food.partner_api`, and your store's `merchantID` (like `1-CYNGRUNGSBCCC`). Start on staging.
2. Get a token: `POST https://api.grab.com/grabid/v1/oauth2/token` with JSON
   `{"client_id", "client_secret", "grant_type": "client_credentials", "scope": "food.partner_api"}`. It lives 7 days.
3. Fill the connector: `access_token`, `merchant_id`, and `client_id` /
   `client_secret` for later. Paste a new token before the 7 days end (see "Needs from the kernel").
4. Orders arrive through the poll `order_changed` with no more setup. To get them faster, give Grab these URLs (the
   integration team registers them): `/hooks/<org>/grabfood/order_submitted` and `/hooks/<org>/grabfood/order_state`.
   Grab does not push before the partner token endpoint below exists.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `grabfood-sandbox`; production uses `grabfood`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Events and flags

`order_changed` emits every order of today on every poll; the kernel drops an event only when all emitted values are the
same, so every flow keys on `order_ref + ':' + state` (idempotency). Fields: `order_ref` (Grab `orderID`),
`short_number` (`shortOrderNumber`, unique per store per day, the number the cashier calls out), `state`, `accept_type`
(`AUTO` or `MANUAL`), `order_type` (`DeliveredByGrab`, `DeliveredByRestaurant`, `TakeAway`, `DineIn`, ...), `payment_type`
(`CASH` / `CASHLESS`), `cashless`, `sold`, `completed`, `cancelled`, `refunded`, `ordered_at`, `scheduled_at`, `currency`,
`exponent`, `subtotal_raw`, `merchant_charge_fee_raw`, `merchant_fund_promo_raw`, `tax_raw`, `total_raw`, `lines`.

- `sold` = the order is accepted (or auto-accepted) and not cancelled or failed: stage it then. A `MANUAL` order that
  nobody accepted stays `sold: false`; the flow calls `accept_order` (or `reject_order`) and the next poll shows it.
- `refunded` = state `REFUNDED` (Grab returned the money after the sale). `sold` is false then, even for an `AUTO` order.
  Refund handling: the staging flow (key `order_ref:REFUNDED`) reverses what it staged, like a cancel: a negative line when the
  day's sale is already submitted, a removal from the draft otherwise, or a void on the sale's day (`pos_sale_on_cancel`). A partial
  refund is not visible in the order state: a person books it from Grab's report.
- `cancelled` = state `CANCELLED` or `FAILED`; `completed` = `COMPLETED` or `DELIVERED`.
- The state names of the order list are only partly documented (the push enum is ACCEPTED, DRIVER_ALLOCATED,
  DRIVER_ARRIVED, COLLECTED, DELIVERED, BILL_PAID, COMPLETED, REFUNDED, FAILED, CANCELLED); `state` is emitted unchanged
  so a new name never breaks a flow, it only waits.
- The webhooks are not trusted by their body. `confirm` re-reads the order from Grab (`get_order`) and every flag comes
  from that answer. `order_state` also emits the pushed state as `pushed_state`, for reading only.

## Money

Whole rupiah is `*_raw / 10^exponent`. Grab's spec says `exponent` is 2 for Indonesia, which would make Rp 25.000 the
integer 2500000; this is **unconfirmed on a live IDR order**, so the connector emits the raw integer and `exponent`
and the staging flow divides. Check the first sandbox order. Item `price` in `lines` is per unit, tax-inclusive, with its
modifiers included; `price.total` is the merchant's amount before commission.
**Commission is booked at settlement, never at the order**: the order carries no commission (`merchantEarning` exists
only for scan-to-order), Grab pays out net, so the fee comes from Grab's payout statement when it is booked.

## Mapping to the cashier (rangka-apps `pos`, `kitchen`)

An accepted order becomes a **draft `pos_sale`** with `send_kitchen` checked, so flow `kitchen_ticket_on_draft` sends
the lines to the stations before payment, and a person (or a later flow) submits it. A flow never submits.

| GrabFood (`lines[]` of the event, or the order) | `pos_sale` / `pos_sale_item` | Note |
|---|---|---|
| store `merchantID` | `outlet` (+ `shift`, required, the open one) | owner maps the store to an outlet |
| `ordered_at` (`orderTime`) | `sold_at`, `date` (WIB day) | |
| `short_number` | `buyer` = `GrabFood <short_number>` | shown as the ticket heading `heading` |
| (constant) | `order_type` = `online` | `service_charge` is dine-in only, so none is added |
| `items[].id` | `item` = the catalogue item whose `sku` equals it | no match: held unmapped |
| `items[].quantity` | `qty` | |
| `items[].price / 10^exponent` | compare with the item's `rate`; any difference is a `discount_pct` | the POS takes prices from the item, never from the line |
| `items[].specifications` + modifier `id`s | `note` | copied by the kitchen to `kitchen_ticket_item.note` |
| `orderID` | the sale's reference (idempotency `grabfood:<orderID>:<state>`) | |
| `payment_type`, `price.total` | `payments` | gap, below |

| Kitchen (`kitchen_ticket`) | From |
|---|---|
| `sale` | the draft sale |
| `buyer` / `heading` | `GrabFood <short_number>` |
| `items[].item`, `qty`, `note` | the lines above, routed by item category to a station |
| `status` ready | flow calls `mark_order_ready` with `order_ref` |

Gaps in rangka-apps (not in this repository): `pos_payment.method` has only `cash` and `qris`, no "paid by platform"
method, so a GrabFood sale has no honest payment row yet; and a sale's price cannot differ from the item's `rate`. Both
belong to the staging flow task. A cancelled or refunded order reverses the draft (or voids the sale on its day, `pos_sale_on_cancel`).

## Needs from the kernel

- **Client-credentials token** (JSON body, `food.partner_api`, 7 day life): `experimental.token`. Until then the owner
  pastes a token every 7 days.
- **A partner token endpoint** that Grab calls before each push (`client_id`, `client_secret`, `grant_type` in, `access_token`,
  `token_type: Bearer`, `expires_in` out) and a check of that bearer on the two webhooks: `experimental.partner_token_endpoint`.
  Until then the webhooks only work through `confirm` and Grab cannot even call them.
- **A trigger that answers a GET with a menu document** for Grab's menu pull (`experimental.menu_pull`). Until then the menu
  is changed per item with `set_item_availability`.
- **Paging the order list** (`more` -> `page + 1`): the poll reads page 0 only (see the risk at the top); the relay must follow `more`.

Not in v0.1: menu pull and notification, campaigns, edit order, cancel order (cancel codes 1001 to 1004 are not
explained in the spec), refund, scan-to-order, loyalty.

## Sources

- https://developer.grab.com/docs/grab-food/ (portal; sections Authorisation, Order sync, Store, Menu sync)
- https://github.com/grab/grabfood-api-sdk-go (`api/openapi.yaml`, `docs/*.md`)
- Cashier models: `rangka-apps/modules/pos/models/pos_sale.rk`, `pos_sale_item.rk`, `pos_payment.rk`;
  `rangka-apps/modules/kitchen/models/kitchen_ticket.rk`, `kitchen_ticket_item.rk`, `flows/kitchen_ticket_on_draft.rk`.
