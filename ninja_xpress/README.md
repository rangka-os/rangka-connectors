# Ninja Xpress (Ninja Van Indonesia)

Direct shipper API of Ninja Van for Indonesia: estimate a price, create a delivery order (pickup or drop-off, COD,
insurance), cancel it, and receive every parcel status change as a webhook.

Status: Spec (public API reference; synthetic fixtures in `fixtures/`; no account used).

## Covers

- Trigger `order_status` (webhook, one URL for every event): emits `shipment_ref` and `waybill` (both the tracking number),
  `reference` (our `shipper_order_ref_no`), `status`, `event`, `timestamp`, `failure_reason`, and the flags `delivered`,
  `failed`, `on_the_way`.
- Actions: `get_rates` (price estimate, no auth), `create_order`, `cancel_order`.
- No tracking action: the public reference has no read endpoint, tracking is the webhook. The waybill PDF
  (`GET /{cc}/2.0/reports/waybill`) is not offered: Ninja Van opens it only on request after a separate audit.
- Not covered: Marketplace and Corporate order types (need a `marketplace{}` or `corporate{}` block), International and B2B
  bundles, PUDO (Ninja Point) APIs, pickup reservations, the plugin APIs.

## Setup (owner)

1. Agree the terms with your Ninja Van account manager (Postpaid Pro account). Ninja Van creates your Ninja Dashboard
   account in sandbox and production.
2. Ninja Dashboard > Settings > IT Settings > REGENERATE CLIENT ID & KEY. Put the Client ID in `client_id` and the Client
   Key in `client_secret`. Sandbox and production have separate pairs.
3. `api_host` = `api-sandbox.ninjavan.co` (test) or `api.ninjavan.co` (live). `country_code` = `id` for live; the docs say
   sandbox requests always go through `sg`. Leave `access_token` and `expires_at` empty: the kernel posts the JSON
   `{client_id, client_secret, grant_type: client_credentials}` to `https://<api_host>/<country_code>/2.0/oauth/access_token`
   and renews the token (minimum one hour) itself, also after a 401. Requires the rangka-os release carrying contract 0084
   (OAuth2 grants).
4. Pass Ninja Van's integration audit (three sandbox test orders sent by the integration) to get the live Order API.
5. Webhook: subscribe each event you want (at least Pending Pickup and every terminal event) in the Ninja Dashboard, or
   through `POST /{cc}/plugins/2.1/shippers/webhooks` with `version` `2.0`, all to one URL:
   `https://<your-rangka-host>/hooks/<org>/ninja_xpress/order_status`. Ninja Van signs each delivery with
   `X-Ninjavan-Hmac-Sha256` (base64 HMAC-SHA256 of the raw body, key = your Client Key), which the kernel checks.
   Answer 200 within 3 seconds; Ninja Van retries for up to 2 days and may deliver out of order.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-sandbox.ninjavan.co`; production uses `api.ninjavan.co`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Flow

`create_order` takes a short `tracking_number` (1 to 9 characters, alphanumeric and `-`, no account prefix) as
`requested_tracking_number`, Ninja Van builds the waybill from it, and our full `reference` as `merchant_order_number`. Its answer gives `tracking_number`, emitted as both `shipment_ref` and `waybill`. A flow then keys
on `shipment_ref` + `event` + `timestamp` from `order_status`. `delivered` is `status == "Delivered"`; `failed` covers
Delivery Exception (read `event`: "Pending Reschedule" is retryable, "Max Attempts Reached", "Parcel Lost" are not),
Pickup Exception, Returned to Sender and Cancelled.

Idempotency: a repeated `requested_tracking_number` is refused with error 109201 "Duplicate Tracking ID", so the action is
idempotent on `tracking_number`. `cash_on_delivery_currency` defaults to `IDR` (the 4.2 migration guide requires the currency with COD). Retry only timeouts and 5xx; never resend a 4xx unchanged (Ninja Van's rule).

## Needs from the kernel

Nothing beyond the release carrying contract 0084 (the token grant above).

## Sources

- https://api-docs.ninjavan.co/en (Order API 4.2 and cancel 2.2, Tariff API, OAuth API, Webhooks V2 and "Verify a webhook"; the
  Indonesian OpenAPI file is `.../static/media/orderapi-id.d40f2255cd873a27e1ba.yaml`, version 4.1.0)
- Developer support for Indonesia: id-devsupport@ninjavan.co
