# AnterAja

Status: **Spec**, checked against synthetic fixtures only. BLOCKED for live use until the kernel accepts an owner-declared host (see Needs from the kernel).

Direct partner API v2.1.0. Biteship (`biteship/`) also covers AnterAja without a partner contract.

## What it covers

| | Name | AnterAja |
| --- | --- | --- |
| Action | `get_rates` | `POST {base_path}/serviceRates` |
| Action | `create_order` (waybill and pickup in one call; idempotent on `reference`) | `POST {base_path}/order` |
| Action | `cancel_order` | `POST {base_path}/cancelOrder` |
| Action | `get_tracking` | `POST {base_path}/tracking` |
| Trigger | `anteraja_status`: `event_ref`, `shipment_ref` (booking_id), `waybill`, `tracking_code`, flags `delivered`, `failed`, `on_the_way` | push webhook |

`preorder`, `requestPickup` and `insurance` exist in the API and are left out (the one-step `order` is enough).

## Setup for the owner

1. Ask AnterAja (Business Integration Team; COD needs them too) for the base path, access-key-id, secret-access-key, the booking_id prefix, and sandbox access.
2. Fill the auth fields: `base_host` (host of the base path, no https://), `base_path` (path part, no leading slash), `access_key_id`, `secret_access_key`, `booking_prefix`.
3. Ask AnterAja to push to `https://<rangka-host>/hooks/<org>/anteraja/anteraja_status`. AnterAja sends the header `authorization: <key>`; put that value in `push_authorization`. The kernel compares it as a static secret. One URL carries every event, so there is one trigger.

Flows key their work on `shipment_ref` + `tracking_code`; `event_ref` is `waybill:timestamp`.

## Needs from the kernel

- Owner-declared host: the base path is per partner and the kernel drops templated hosts, so `hosts:` is left out (`experimental.hosts_needed`).

## Open points

- The docs have no `tracking_code` list. Known from samples: 100 pickup requested, 150 courier assigned, 160 pickup task taken, 200 picked up, 210 to hub, 220 at destination hub, 230 at delivery sorting, 240 out for delivery, 250 delivered, 300 at hub, 330 to staging. No return or failed code is documented, so `failed` is constant false.
- The docs do not say who issues the webhook `authorization` key, nor whether a repeated `booking_id` is refused (hence no retry on `create_order`).
- Some errors answer HTTP 200 with a non-200 `status` in the body; flows check `status`.

## Sources

- https://developer.anteraja.id/ (public page, credentials from AnterAja), read 27 Nov 2026.
