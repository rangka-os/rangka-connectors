# GoFood (GoBiz Partner Integration API)

Orders of one GoFood outlet into the cashier (rangka-apps `pos` and `kitchen`), plus accept or reject, food prepared and
menu stock. Category `sales`. Status: spec, no GoBiz account used. GoBiz publishes its API openly at
https://developer.gobiz.com, so unlike ShopeeFood this is a real connector.

## What it covers

| Piece | Name | GoBiz endpoint |
|---|---|---|
| Trigger (webhook, signed) | `gofood_event` | every `gofood.order.*` event and `payment.transaction.settlement` |
| Action | `accept_order` | `PUT /integrations/gofood/outlets/{outlet}/v1/orders/{delivery or pickup}/{order}/accepted` |
| Action | `reject_order` | `PUT .../cancelled` (`cancel_reason_code` HIGH_DEMAND, RESTAURANT_CLOSED, OTHERS) |
| Action | `mark_food_ready` | `PUT .../food-prepared` (`country_code` ID) |
| Action | `set_item_stock`, `set_variant_stock` | `PATCH .../v2/menu_item_stocks`, `.../v2/variant_stocks` |
| Action | `update_catalog` | `PUT .../v1/catalog` (the whole menu each time) |

Hosts: `api.partner-sandbox.gobiz.co.id` (sandbox) and `api.gobiz.co.id`, set by the environment.

## Setup for the owner

1. The GoBiz owner or manager opens https://developer.gobiz.com, creates an integration (direct integration) and gets the
   client id and secret, partner id and outlet id; link the outlet. Start in the sandbox (GoAuth staging credentials;
   the API Simulator sends sample orders).
2. Fill the connector: `client_id` and `client_secret`, `auth_host` (`integration-goauth.gojekapi.com` for the sandbox,
   `accounts.go-jek.com` for a real outlet), `outlet_id` and `notification_secret_key` (the notification secret of the
   portal); the API host comes from the environment (below). Leave `access_token` and `expires_at` empty: the kernel posts
   `grant_type=client_credentials` with HTTP Basic and the scope `gofood:order:read gofood:order:write gofood:catalog:write
   partner:outlet:read`, and renews the token (about one hour) itself. Requires the rangka-os release carrying contract 0084
   (OAuth2 grants).
3. Subscribe the events: `POST /integrations/partner/v1/notification-subscriptions` `{event, url, active: true}` once per
   event with the same URL **`/hooks/<org>/gofood/gofood_event`**. Subscribe at least `gofood.order.created`,
   `.awaiting_merchant_acceptance`, `.merchant_accepted`, `.placed`, `.completed`, `.cancelled`, `.webhook_error` and
   `payment.transaction.settlement`.
4. Push the menu with `update_catalog` using each item's SKU as `external_id`; an order item without a mapping raises
   `gofood.order.webhook_error` (`mapping_not_found`).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api.partner-sandbox.gobiz.co.id`; production uses `api.gobiz.co.id`. The token host is the `auth_host` field (step 2), because the kernel does not read `{env.x}` in `token_url` yet (contract 0079 phase 2): set it to match the environment. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Events and flags

One trigger, one shape (rule 12): `event`, `event_ref` (header `event_id`), `order_ref` (order number, or the order id of
a settlement), `order_type` (`delivery` / `pickup`, for the actions), `outlet_id`, `external_outlet_id`, `service_type`,
`status`, `pin`, `total`, `currency`, `takeaway_charges`, `ordered_at`, `lines` (the order items), `cutlery`, `scheduled`,
`cancel_reason`, `settled_amount`, `settled_at`, `payment_type`, `transaction_id`, `error_type`, and the flags:

| Flag | True for |
|---|---|
| `awaiting` | `awaiting_merchant_acceptance`: call `accept_order` / `reject_order` (the order-state page says a manual order is rejected after 3 minutes and an Auto Accept order accepted after 1 minute: **unverified**, not tried in the sandbox) |
| `sold` | `merchant_accepted` or any later step: stage the lines and start the kitchen ticket |
| `paid` | `placed`: the event text is "driver received the food and the transaction is settled"; the order-state how-to says to use it to confirm payment. `completed` does not prove payment and a cancelled order may be paid. Treat it as the order-level signal; the amount comes from `settled` |
| `completed`, `cancelled` | `completed`, `cancelled` |
| `settled` | `payment.transaction.settlement`: payment detail with the order id and `settled_amount` (gross). A flow that books money should key on `settled` and take the amount from it; `paid` alone carries no payment record |
| `mapping_error` | `webhook_error` |

Every notification carries `X-Go-Signature`, HMAC-SHA256 (hex) of the raw body with the notification secret; the kernel
checks it, so the flags above come straight from the body. Events can repeat: flows key on `order_ref + ':' + event`.
The payload is `{header, body}`; the emit expressions read `body.*` in a form that gives the same value in the kernel and in
`tests/check_fixtures.py` (see the connector header: the checker binds `body` to the whole payload, the kernel to the payload's
own `body`).

## Money

IDR whole rupiah as the docs show (`order_total` 40000, item `price` 15000). The docs do not say whether `order_total`
includes `takeaway_charges` or the customer's delivery fee; check the first sandbox order. **The GoFood commission is booked
at settlement, never at the order**: no event carries it, so it comes from the GoBiz payout report (the settlement event
has `gross_amount` only).

## Mapping to the cashier (rangka-apps `pos`, `kitchen`)

`sold` creates a **draft `pos_sale`** with `send_kitchen` checked (flow `kitchen_ticket_on_draft` sends the lines to the
stations); a person submits it. A flow never submits.

| GoFood (`lines[]`, event) | `pos_sale` / `pos_sale_item` | Note |
|---|---|---|
| `outlet_id` | `outlet` (+ the open `shift`) | owner maps outlet to outlet |
| `ordered_at` (`order.created_at`) | `sold_at`, `date` (WIB day) | |
| `order_ref` | `buyer` = `GoFood <order_ref>`; idempotency `gofood:<order_ref>:sold` | the ticket `heading` |
| (constant) | `order_type` = `online` | |
| `order_items[].external_id` | `item` = the item whose `sku` equals it | no match: unmapped |
| `order_items[].quantity` | `qty` | |
| `order_items[].price` (+ variant prices) | compare with the item's `rate`, difference as `discount_pct` | the POS prices from the item |
| `order_items[].notes`, variant names | `note` -> `kitchen_ticket_item.note` | |
| `pin` | `buyer` suffix or note | the cashier gives it to the driver or customer |
| `paid`, `total` | `payments` | gap: `pos_payment.method` has only `cash` and `qris` |
| `cancelled` | reverse the draft, or void the sale (`pos_sale_on_cancel`) on its day | |
| `status` ready in the kitchen | flow calls `mark_food_ready` | |

## Gaps in rangka-apps (not in this repository)

- `pos_payment.method` has only `cash` and `qris`: no "paid by platform" method.
- A sale line's price comes from the item's `rate`; a GoFood `price` that differs can only be matched with `discount_pct`, never set on the line.

## Needs from the kernel

- Setting the outlet open or closed (`PATCH .../v1/properties` `force_close`) needs an owner or manager
  authorization-code token (`experimental.actions.set_force_close`).
- Subscribing events (`notification-subscriptions`) is done once in the portal or with curl; there is no action for it yet.

Not in v0.1: outlet linking, promotions, reading an order back (no get-order endpoint is documented; notifications
can be re-read with `GET /integrations/partner/notifications?entity_id=<order id>`).

## Sources

- https://developer.gobiz.com/docs/api/intro, `/docs/api/event-list`, `/docs/api/webhooks/receiving-notifications`
- https://developer.gobiz.com/docs/docs/food-integration/how-to/order-state/, `/docs/docs/food-integration/direct-integration/`
- https://developer.gobiz.com/docs/api/food-integration/order-acceptance, `.../mark-food-ready`, `.../sync-menu`, `.../outlet-properties`
- https://developer.gobiz.com/docs/api/notification-subscriptions/general, `/docs/api/auth/direct-integration/`,
  `/docs/api/troubleshooting/get-notification-details/`
- Cashier models: `rangka-apps/modules/pos/models/pos_sale.rk`, `pos_sale_item.rk`, `pos_payment.rk`;
  `rangka-apps/modules/kitchen/models/kitchen_ticket.rk`, `kitchen_ticket_item.rk`, `flows/kitchen_ticket_on_draft.rk`.
