# ID Express (IDE)

Research note: no `connector.rk`. ID Express has no public developer documentation.

## Status

Research note (27 Nov 2026). No spec: the only API document found is an unofficial upload, and the catalogue does not guess
endpoints.

## What exists

- ID Express (iDexpress, PT IDE Cipta Nusantara-linked parcel network in Indonesia) offers shipping and tracking to shippers
  and marketplaces. A search of the public web found no developer portal or API reference on its own site.
- A document titled "ID Express API Documentation V2.4.0" circulates as an upload on a document-sharing site. It describes a
  REST order API (create and modify a waybill) authenticated with an `appId` and a `securityKey`. It is not from an official
  ID Express page, may be out of date, and was not used to write anything here.
- Third parties integrate ID Express on their side: Biteship ("ID Express API Integration", rates, payment and real-time
  tracking) and AfterShip (tracking).

## How to get access

Ask ID Express's merchant or corporate sales for the current API documentation and an `appId` / `securityKey` under a
shipper agreement (AfterShip's carrier page also points to contacting ID Express for the REST docs). The partner route is the
only one that gives credentials.

## What the connector would do

`get_rates` (if the API offers a quote), `create_order` (idempotent on Rangka's reference), `cancel_order`, `get_tracking` and a
status webhook with flags `delivered`, `failed`, `on_the_way`, `shipment_ref` and `waybill`, the same shape as `biteship/`.

## Today: use Biteship

`biteship/` already covers ID Express: Biteship lists it among its couriers, with rates, orders and tracking behind one API key
and one webhook. Add the ID Express courier code to the `couriers` list of a rates and create-order call (look the exact code
up in Biteship's courier list; it is not guessed here).

## Sources

- https://biteship.com/en/product/api/idexpress (Biteship's ID Express integration)
- https://www.aftership.com/carriers/idexpress-id/api (tracking only, third party)
