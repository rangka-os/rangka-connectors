# SiCepat: research note

## Status

Research note, no `connector.rk`. No official SiCepat API documentation is public.

## What exists

- SiCepat offers partner integrations (pickup request, airway bill, tracking) but publishes no developer portal. Third-party guides say the partner API and a "pickup request key" come from a SiCepat branch or business team after onboarding.
- Aggregators (Biteship, ClickPost, KiriminAja) integrate it under their own contract.

## How to get access

Direct: ask a SiCepat branch or the business team for the partner API documentation and keys. Without a contract: use `biteship/` (courier code `sicepat`), which already covers rates, order, cancel, tracking and status webhooks.

## What the connector would do

`get_rates`, `create_order` (pickup request returning the resi, idempotent on the Rangka reference), `get_tracking`, and a status trigger with `shipment_ref`, `waybill` and flags `delivered`, `failed`, `on_the_way`, if SiCepat offers a push.

## Sources

- https://clickpost.ai/carrier-integration/sicepat
- https://help.bigseller.pro/en_US/detail/4786
- https://biteship.com/en/produk/api/sicepat
