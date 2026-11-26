# Blibli (research note)

## Status

Research note, no `connector.rk`. Blibli's Seller API reference is not public: it is a Postman documentation space
issued to sellers (an older merchant API PDF says "API contract moved to Postman online documentation"). No endpoint,
field or status value could be read from an official page, so none is written here.

## What exists

- A Seller API with "Get Order List", "Get Order Detail" and product/stock calls (listed in an old third-party copy of a Blibli merchant
  API PDF; versions 1 and 2 in use per integrator pages).
- Credentials: Merchant Code (store code) and a Seller API Key from Seller Center > profile menu > "Seller API
  manager". Integrators (Ginee, Anchanto) use these, so access works for sellers; it is just not documented in public.

## How to get access

1. Log in to Blibli Seller Center as the store owner, open "Seller API manager", copy the Merchant Code and API key.
2. Ask Blibli seller support for the Postman documentation workspace and sandbox details (not public).

## What the connector would do

The shared contract of `marketplace/README.md`: `order_changed`, `order_settled`, `update_stock` (absolute quantity
with `revision`), `get_tracking`, no buyer data. Blibli's auth scheme (looks like a Basic/key header plus a store
code, unconfirmed) and any signing must be read from the Postman docs first; if they need a computed signature, it
goes under `experimental:` like `shopee`.

## Sources

- https://www.scribd.com/document/431492328/blibli (an old third-party copy of a Blibli merchant API PDF, uploaded by someone else; dated and unverified, not an official source)
- https://ginee.com/id/help/how-to-integrate-blibli-stores-into-ginee-oms/ (where the keys are found)
- https://support.anchanto.com/hc/en-us/articles/33752352455441-Anchanto-OMS-Blibli-Integration-Guide (versions; not readable by tool)
