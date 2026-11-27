# KiriminAja

Multi-courier express shipping through the KiriminAja Mitra API.

## What it covers

Actions: `search_areas`, `get_rates`, `get_schedules`, `create_order` (idempotent on `order_id`, our reference; COD in whole rupiah), `get_tracking`, `cancel_order`, `set_callback`.
Trigger: `shipment_event` (one callback URL per account, so one trigger with `type`; flags `awb_assigned`, `on_the_way`, `delivered`, `failed`, `problem`; `shipment_ref`, `waybill`). GoSend and Grab use a separate instant API that is not covered.

## Setup for the owner

1. Register at sandbox.kiriminaja.com, wait for approval, copy the API key from Integrasi. Servers: `tdev.kiriminaja.com` (sandbox), `client.kiriminaja.com` (production).
2. Enter the key and the server. Callback header: type `Bearer ` followed by the same API key (KiriminAja sends it as `Authorization`).
3. Register the callback with the `set_callback` action, URL `/hooks/<org>/kiriminaja/shipment_event`, or ask KiriminAja. The new URL replaces any old one; it needs an A or AAAA record.
   The docs say the callback header is `Authorization: Bearer {your_token}`. Which token that is (the API key, assumed here) is to be confirmed on a sandbox callback; until the value you entered matches it exactly, every callback is answered 401.
4. Ask for the complete callback format (the short one has no timestamps or payment).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `tdev.kiriminaja.com`; production uses `client.kiriminaja.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Events

Source: `docs/6.webhook/1.event.md` of https://github.com/kiriminaja/docs (commit 4d19ac2).
- `processed_packages` (`awb_assigned`), `shipped_packages` (`on_the_way`), `finished_packages` (`delivered`), `canceled_packages` and `returned_packages` (`failed`), `problem_packages` (`problem`, not final).
- `return_finished_packages` (deprecated; body has only `order_id` and `date`) sets `failed`.
- To confirm on a sandbox: `problem_packages` and the express `canceled_packages` payload (an older copy of the docs lacked them; the instant page `2.event-instant.md` has `canceled_packages`).
- `rejected_packages` appears in no page read. If it arrives, it is received with its `type` and no flag; a flow can filter on `type`.

## Needs from the kernel

Nothing: the callback carries a static Authorization header the kernel compares.

## To confirm on the sandbox

- The v6.2 create-order page documents no answer; the output follows the earlier request_pickup page.

## Sources

- https://developer.kiriminaja.com/docs (pages from https://github.com/kiriminaja/docs: pricing, order, tracking, cancel, status mapping, webhook)
