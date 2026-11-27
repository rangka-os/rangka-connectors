# Shipper

Multi-courier shipping through Shipper's Logistics API v3 (JNE, J&T, SiCepat, AnterAja, GoSend, Grab, Lalamove and more).

## What it covers

Actions: `search_locations`, `get_rates`, `create_order` (idempotent on our reference, sent as `external_id`, COD with a whole-rupiah `cod_amount`), `request_pickup`, `get_order`, `get_order_by_reference`, `cancel_order`.
Trigger: `order_status` (flags `delivered`, `failed`, `on_the_way`; `shipment_ref` = Shipper order id, `reference` = our reference, `waybill`).

## Setup for the owner

1. Register at the Shipper sandbox dashboard (bos.sandbox.shipper.id) and ask Shipper (cs@shipper.id) for API access. Production needs the UAT, the onboarding call and the Letter of Agreement. COD needs a whitelist by Shipper.
2. Dashboard > API menu: copy the API key. Enter it with the server (`merchant-api-sandbox.shipper.id` or `merchant-api.shipper.id`).
3. Dashboard > API > Set Webhook: type JSON, URL `/hooks/<org>/shipper/order_status`.
4. An order stays inactive until `request_pickup` is called for it. A cancelled order id cannot be reused.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `merchant-api-sandbox.shipper.id`; production uses `merchant-api.shipper.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Status flags

`failed` covers 999, 1340, 1370, 1380, 1410 and 1420. Codes 1410 and 1420 (return in transit, arrived at the sender's city) count as `failed` by our choice: the parcel is coming back. `request_pickup` also takes the documented optional `address_id`, `agent_id` and `pickup_time`.

## Needs from the kernel

- Webhook authentication: Shipper puts `auth = md5(api_key + endpoint_url + "json")` in the body. The kernel's body-field signature supports sha1, sha256 and sha512 only, so the callback cannot be verified (see `experimental.verify`). The trigger therefore confirms each callback with `get_order` (a GET) and takes the status code and every flag from Shipper's own answer; the callback body only names the order.

## Sources

- https://logistics-docs.shipper.id/ (API v3.0.2: Location, Pricing, Order, Pickup, Shipper Status codes, Webhook Configuration)
