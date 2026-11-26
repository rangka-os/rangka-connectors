# Pos Indonesia

Research note: no `connector.rk`. Pos Indonesia has no public developer API documentation that this catalogue can build on.

## Status

Research note (27 Nov 2026). No spec: no official public API reference was found, and the catalogue does not guess endpoints.

## What exists

- Pos Indonesia (PT Pos Indonesia, Persero) runs shipping products (Pos Reguler, Pos Kilat Khusus, Pos Express, Pos Sameday and
  others), a tracking page and corporate (kerja sama) accounts. A search of the public web (posindonesia.co.id and general
  searches) found no developer portal, OpenAPI file or API reference from the company itself.
- Third parties that integrate it say so on their own pages: Biteship ("POS Indonesia API Integration", rates, payment and
  real-time tracking), KiriminAja (check rate, waybill, tracking) and AfterShip (tracking). These are their APIs, not Pos
  Indonesia's.

## How to get access

Direct API access, if offered, is a corporate-partner arrangement: ask Pos Indonesia's business or corporate sales
(posindonesia.co.id) for the integration documentation and credentials under a kerja sama agreement. Nothing public says what
it contains or whether it exists for small shippers. For most businesses the route is an aggregator.

## What the connector would do

`get_rates`, `create_order` (idempotent on Rangka's reference), `cancel_order`, `get_tracking` and a status webhook with flags
`delivered`, `failed`, `on_the_way`, `shipment_ref` and `waybill`, the same shape as `biteship/`.

## Today: use Biteship

`biteship/` already ships through Pos Indonesia: Biteship lists Pos Indonesia among its couriers and offers rates, orders and
tracking behind one API key and one webhook. Add the Pos Indonesia courier code to the `couriers` list of a rates and create-order
call (look the exact code up in Biteship's courier list; it is not guessed here).

## Sources

- https://biteship.com/en/product/api/pos (Biteship's Pos Indonesia integration)
- https://kiriminaja.com/integration/posindonesia (aggregator)
- https://www.aftership.com/carriers/pos-indonesia/api (tracking only, third party)
