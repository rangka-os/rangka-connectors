# Traveloka (hotel connectivity): research note

## Status
No connector. Docs are partner-gated and the connectivity API is XML, which the 0.5 kernel cannot send.

## What exists
- Traveloka Connect API Hub (https://developer.connect.traveloka.com/): OTA Standard Version 2017B (OpenTravel, XML) to sync
  inventory, rates and availability (ARI) and check room/rate before booking; a Hotel Descriptive Content API (push static
  hotel and rate plan content); a payment notification spec for hotel-collect payments.
- TERA is the hotel extranet (a login, not an API). Connectivity partners do not get extranet access.
- Separate products: Partners Network (LOKA) REST API for resellers, and Atlas (JSON spec hosted by suppliers). Neither is
  the hotel ARI route.

## How to get access
Interest form on the hub, then NDA and legal agreement, staging credentials, test hotels and test cases from
tera-cm@traveloka.com, certification (ARI tests first, then reservation tests), pilot, go live. Production credentials come
after certification. Endpoints and auth are only in the gated API documentation.

## What the connector would do
ARI push (availability, rates, restrictions per room/rate plan) from rangka-apps rental/appointments inventory, reservation
pull or notification into a booking (`rental_booking`), and payment notification intake. Blocked by: XML bodies, gated spec,
certification required. A vendor-hosted channel manager (such as SiteMinder) is the practical alternative.

## Sources
- https://developer.connect.traveloka.com/
- https://www.traveloka.com/en-id/partnership
