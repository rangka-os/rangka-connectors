# SiteMinder (pmsXchange)

Hotel channel manager. This connector covers only the JSON part of pmsXchange (the PMS-side API). SiteConnect (the
channel-side API) is SOAP/XML only and is not covered.

## What it covers
Actions (no triggers):
- `get_room_rates`: GET room types and rate plan codes of a hotel (`/core-api/pmses/{pmsCode}/hotels/{hotelCode}/room-rates`).
  Use it to map SiteMinder codes to rental/appointment items in rangka-apps (`rental_item`, or an appointments service per
  room type).
- `import_reservations`: POST `.../reservation-import`, starts the import of active reservations (202, no body). Needs
  Reservations Upload access and certification for Reservations PUSH or PULL.

## Notes
- `get_room_rates` declares no `output:` because the answer is a bare JSON array; the kernel then returns
  `{response: <array>}` (call.go mapOutput), so flows read `output.response[0].roomTypeCode`. `fixtures/get_room_rates.json`
  is a sample only: check_fixtures.py cannot check it.
- SiteMinder's API overview lists "GET Reservation Import", but the specification (reservations/import.md) defines POST
  `.../reservation-import`; the connector follows the spec.
- Mapping to rangka-apps is loose: the rental module models equipment rental (`rental_item`, `rental_booking`), not hotel
  stays. Room type codes can map to a `rental_item` per room type or an appointments service; nights and occupancy have no
  exact field.

## Setup for the owner
1. Become a SiteMinder pmsXchange partner (developer.siteminder.com); SiteMinder gives PMS-level username and password,
   `pmsCode`, `hotelCode` and the host. Test data on preprod: host `tpi-pmsx.preprod.siteminderlabs.com`, PMS `PMSXTEST`,
   hotels `PMSXTEST1..3`. The production host is not published.
2. Make the Basic value without leaving the password in shell history:
   `read -rs U; read -rs P; printf '%s:%s' "$U" "$P" | base64 -w0; unset U P` (then clear the terminal), or build it in a
   password manager. Paste it as "Kredensial Basic". (SiteMinder's docs write `Authorization: Basic username:password`;
   the real header carries the base64.)
3. Each call needs an `X-SM-TRACE-TOKEN` (any text); it is an action input.
No webhooks: SiteMinder pushes reservations to the PMS as SOAP/XML, or the PMS pulls them as SOAP/XML.

## Needs from the kernel
- SOAP/XML bodies with WS-Security UsernameToken: availability, restrictions and rates push (PMS to SM), reservation
  push/pull/upload, payment transaction records. Listed under `experimental.soap_xml_needed`.
- Owner-declared host (`auth.api_host`; the production host is per partner): `experimental.hosts_needed`, as `anteraja`.
- HTTP Basic with a password (kernel `basic` sends an empty password); worked around with a pasted base64 value.
- Actions that return a bare JSON array cannot be mapped with `output:`; the answer is kept whole.
- SiteMinder's REST Restrictions/Rates (SM to PMS) are calls SiteMinder makes to a PMS-hosted endpoint: out of scope for a connector.

## Sources
- https://developer.siteminder.com/pmsxchange-api/guides/api-overview
- https://developer.siteminder.com/pmsxchange-api/guides/quick-start
- https://developer.siteminder.com/pmsxchange-api/reference/rooms-and-rates/sm-to-pms.md
- https://developer.siteminder.com/pmsxchange-api/reference/reservations/import.md
- https://developer.siteminder.com/siteconnect-api/guides/api-overview
