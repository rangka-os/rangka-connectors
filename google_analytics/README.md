# Google Analytics 4 (Measurement Protocol)

Server-side events: `send_purchase`, `send_lead` (`generate_lead`), `send_event` (any event), `validate_event` (debug endpoint). No triggers.

## Setup (owner)
GA4 Admin > Data streams > your web stream: copy the Measurement ID (`G-...`), then Measurement Protocol API secrets > Create and paste it as `api_secret`. `collect_host`: `www.google-analytics.com`, or `region1.google-analytics.com` for EU collection.
Keep the visitor's GA `client_id` (the `_ga` cookie) with the lead or order so the server event joins the session.

## Notes
- Google requires `measurement_id` and `api_secret` in the query string, hence `allow_secret_in: [query]` (the validator warns). The api_secret only writes events.
- `/mp/collect` answers 2xx even for malformed events. Use `validate_event` while building; `valid` is true when `validationMessages` is empty.
- Purchases are deduped by `transaction_id` (use the invoice number). Value in whole rupiah, currency IDR.

## Needs from the kernel
Nothing.

## Sources
- https://developers.google.com/analytics/devguides/collection/protocol/ga4/sending-events
- https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference
- https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference/events
- https://developers.google.com/analytics/devguides/collection/protocol/ga4/validating-events
