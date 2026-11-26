# google_places

Address autocomplete, place details, text search (Places API (New)) and geocoding / reverse geocoding (Geocoding API).
Category `operations`. Status: spec, not run against a live key.

This is the **optional paid alternative**. rangka-os builds its own maps on OpenStreetMap and Nominatim (contract 0072),
which is free. Use this connector only when a business wants Google's data and accepts the billing. Pricing (per SKU,
with a monthly free allowance): https://developers.google.com/maps/billing-and-pricing/pricing

## Setup (owner)

1. Google Cloud Console: create a project, turn on billing, enable "Places API (New)" and "Geocoding API".
2. Credentials > create an API key; restrict it to those two APIs (and to the server IP).
3. Paste the key as `api_key`. `region_code` and `language_code` are fixed defaults (`id`); a flow overrides them per call with the action inputs of the same name.

No OAuth scopes: an API key only. No webhook, so no URL to register.

## Notes

- Places (New) sends the key in `X-Goog-Api-Key`; search and details also need `X-Goog-FieldMask`. The `fields` input
  sets it: the answer holds only those fields, and the billing tier follows the fields (Essentials: id,
  formattedAddress, location; higher tiers: displayName, rating, phone, website, opening hours).
- For autocomplete, give the same `session_token` to the `autocomplete` calls and to the closing `get_place`; Google then
  bills the session once.
- The Geocoding API documents only the `key` query parameter, so `geocode` and `reverse_geocode` carry the key in the
  query (`allow_secret_in: [query]`, validator warning accepted).
- Geocoding errors come as HTTP 200 with `status` (`ZERO_RESULTS`, `OVER_QUERY_LIMIT`, `REQUEST_DENIED` ...): flows read
  `status`.
- `autocomplete` uses ccTLD region codes (`uk`, not `gb`); text search uses CLDR codes.

## Needs from the kernel

Nothing.

## Sources

- https://developers.google.com/maps/documentation/places/web-service/place-autocomplete
- https://developers.google.com/maps/documentation/places/web-service/place-details
- https://developers.google.com/maps/documentation/places/web-service/text-search
- https://developers.google.com/maps/documentation/geocoding/requests-geocoding
- https://developers.google.com/maps/documentation/geocoding/requests-reverse-geocoding
- https://developers.google.com/maps/billing-and-pricing/pricing
