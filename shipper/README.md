# Shipper

Multi-courier shipping through Shipper's Logistics API v3 (JNE, J&T, SiCepat, AnterAja, GoSend, Grab, Lalamove and more).

## What it covers

Actions: `search_locations`, `get_rates`, `create_order` (idempotent on our reference, sent as `external_id`, COD with a whole-rupiah `cod_amount`), `request_pickup`, `get_order`, `get_order_by_reference`, `cancel_order`.
Trigger: `order_status` (flags `delivered`, `failed`, `on_the_way`; `shipment_ref` = Shipper order id, `reference` = our reference, `waybill`).

## Setup for the owner

1. Register at the Shipper sandbox dashboard (bos.sandbox.shipper.id) and ask Shipper (cs@shipper.id) for API access. Production needs the UAT, the onboarding call and the Letter of Agreement. COD needs a whitelist by Shipper.
2. Dashboard > API menu: copy the API key. Enter it with the server (`merchant-api-sandbox.shipper.id` or `merchant-api.shipper.id`).
3. Dashboard > API > Set Webhook: type JSON, URL `https://<your site>/hooks/<org>/shipper/order_status`; enter the exact same URL in the `webhook_url` field (Shipper's `auth` hash includes it). Requires the rangka-os release carrying contract 0086.
4. An order stays inactive until `request_pickup` is called for it. A cancelled order id cannot be reused.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `merchant-api-sandbox.shipper.id`; production uses `merchant-api.shipper.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Status flags

`failed` covers 999, 1340, 1370, 1380, 1410 and 1420. Codes 1410 and 1420 (return in transit, arrived at the sender's city) count as `failed` by our choice: the parcel is coming back. `request_pickup` also takes the documented optional `address_id`, `agent_id` and `pickup_time`.

## Needs from the kernel

- Nothing beyond contract 0086. Webhook authentication: Shipper puts `auth = md5(api_key + endpoint_url + "json")` in the body and the kernel
  checks it (md5 as a plain body-field hash). That value is a per-organisation constant with no timestamp, so it is only as strong as a shared
  token: the trigger still confirms every callback with `get_order` (a GET), and the flags come from Shipper's answer.

## Sources

- https://logistics-docs.shipper.id/ (API v3.0.2: Location, Pricing, Order, Pickup, Shipper Status codes, Webhook Configuration)
