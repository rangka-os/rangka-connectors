# SIRCLO: research note

## Status

No connector. No public documentation for an order-and-stock API of SIRCLO's omnichannel product (SIRCLO OMS /
Channels) was found on 27 Nov 2026.

## What exists

- SIRCLO Store (storefront builder) has a public GraphQL API, documented in github.com/sirclo-solution/graphql
  (README only names it "SIRCLO Store Public API"). It serves the seller's own web store, not marketplaces. The
  kernel does not run GraphQL (global constraint 5), so it would be `experimental`.
- A third-party generated Go client of a "SIRCLO Open API v1.0.0" lists `POST /orders/upsert/{channelCode}`: that is
  the direction channels push orders into SIRCLO, not a way to read the marketplaces' orders out. Unconfirmed, and
  the spec was not found.
- "SIRCLO MP Adapter" (mp-adapter.srcli.xyz) shows an Open API channel configured with a shop id and shop secret.
  Its documentation is not public.
- An older REST API with an admin-panel access token is described in an undated document (outdated risk).

## How to get access

Through SIRCLO's account team (Open API credentials per brand/channel) or the SIRCLO Store admin for the store API.

## What the connector would do

If a read API for channel orders exists: `order_changed` poll with `sold/shipped/completed/cancelled` flags,
stock push with `revision`, settlement where exposed, as in `ginee/`.

Do not connect the same marketplace both directly (`shopee/`) and through SIRCLO: stock and orders would double-count.

## Sources

- https://github.com/sirclo-solution/graphql
- https://pkg.go.dev/github.com/dhimas-sirclo/apiclient/sirclo
- https://mp-adapter.srcli.xyz/
- https://api2cart.com/supported-platforms/sirclo-integration/
