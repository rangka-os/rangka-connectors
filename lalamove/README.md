# Lalamove

Requires the rangka-os release that carries contracts 0077, 0085 and 0087 (request signing with `value`, `{request.epoch_ms}` and `{request.body}`).

Instant and same-day delivery in Indonesia (market ID: Jakarta, Bandung, Surabaya). Actions: check cities and service
types, get a quotation, place an order, read an order, read the driver, cancel. One trigger, `order_event`.

## Auth setup (owner)
1. Ask Lalamove for API access, then open the Partner Portal (partnerportal.lalamove.com) > Developers.
2. Copy the API key (`pk_test...` for sandbox, `pk_prod...` for live) and the API secret (`sk_test...` / `sk_prod...`).
   Live keys need a topped-up Lalamove wallet.
3. Server: `rest.sandbox.lalamove.com` for tests, `rest.lalamove.com` for live.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `rest.sandbox.lalamove.com`; production uses `rest.lalamove.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Webhook
The connection test Lalamove makes when the URL is saved (an empty POST) is answered with 200 by the trigger's `handshake` and starts nothing (requires the rangka-os release carrying contract 0086). The push signature is still not checked, so `confirm` stays.

Register one URL (Partner Portal > Developers, Webhook Version 3, or `PATCH /v3/webhook`):
`/hooks/<org>/lalamove/order_event`. It carries every event type; flows filter on `event` (`ORDER_STATUS_CHANGED`,
`DRIVER_ASSIGNED`, `ORDER_AMOUNT_CHANGED`, ...). Flags `delivered`, `failed`, `picked_up` and `status` come from a
re-read of the order (`confirm: get_order`), not from the pushed body, because the kernel cannot check Lalamove's
payload signature. Keep work keyed on `shipment_ref` + `status`: pushes repeat and can arrive out of order. The first
connection test from Lalamove has an empty body and must be answered 200. Driver name and plate are not in the status
push: call `get_driver` with `driver_id` (available from 1 hour before pickup time; plate is partly masked).

## Needs from the kernel
- Nothing for request signing: `auth.sign` (contracts 0077, 0085, 0087) builds `Authorization: hmac KEY:TIMESTAMP:SIGNATURE`,
  signature = lowercase hex HMAC-SHA256 (API secret) of `TIMESTAMP\r\nMETHOD\r\nPATH\r\n\r\nBODY` (TIMESTAMP in Unix
  milliseconds, checked against https://developers.lalamove.com/ on 28 Nov 2026), plus a unique `Request-ID` header. One thing to
  check on the sandbox: PATH is signed as `{request.target}` (the path without a query string); no action here sends a query.
- Webhook signature check (payload fields `apiKey`, `signature`; built from the API secret and the URL path, exact base
  string not in the public text). See `experimental.webhook_verify`.

## Unconfirmed
Webhook payload field names (`data.order.orderId`, `status`, `previousStatus`, `driverId`, `shareLink`, `data.updatedAt`)
come from the webhook deck, whose examples are images; check on a sandbox. Indonesia service types are not listed in
the public text: read them with `get_cities`.

## Sources
- https://developers.lalamove.com/
- https://developers.lalamove.com/files/v3_Webhook_v1.4.pdf
