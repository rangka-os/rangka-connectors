# tiket.com (hotel connectivity): research note

## Status
No connector for supply-side hotel connectivity: there is no public spec. Demand-side APIs are public (below) but are not
what a homestay/hotel owner needs for ARI push and reservations.

## What exists
- Hotel API v2 (current, demand side, for affiliates/resellers): multi hotel search, prebook, create order, get order,
  cancel order. v1 is deprecated.
  https://affiliate.tiket.com/docs/hotel-api/8rhv45ikn2nq6-introduction
  (An older redoc copy, https://aff-hotel-tiketcom.redoc.ly, is login-walled and says it is no longer maintained.)
- Corporate API: https://developers.tiket.com/
- Supply side: hotels connect inventory through certified channel managers (SiteMinder, RateGain, Channex, Beds24 and
  others); tiket.com's help center describes the channel manager dashboard. No public supplier ARI/reservation spec found.

## How to get access
Affiliate/B2B API: partner@tiket.com (legal entity, kickoff, then documentation and sandbox credentials). Hotel
connectivity or channel manager changes: hotelconnectivity@tiket.com or the Market Manager.

## What a connector would do
Demand side (a possible later connector, to read from the v2 docs): search, prebook, create/get/cancel order for a
business that resells tiket.com hotel stock. Supply side (ARI push, reservation pull into `rental_booking`): not possible
until tiket.com shares a spec; route through a channel manager and the `siteminder` connector.

## Sources
- https://affiliate.tiket.com/docs/hotel-api/8rhv45ikn2nq6-introduction
- https://developers.tiket.com/
- https://aff-hotel-tiketcom.redoc.ly
- https://www.tiket.com/affiliate
- https://tix.tiket.com/en/help-center/property-details/channel-manager
