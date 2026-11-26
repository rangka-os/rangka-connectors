# Google Data Manager (offline conversions)

`ingest_conversion`: POST `https://datamanager.googleapis.com/v1/events:ingest` with a gclid, value in whole rupiah (currency IDR), time and a transaction id. This is the path for NEW Google Ads offline-conversion integrations (Google: since 15 June 2026 they must use the Data Manager API). Spec.

## Setup (owner)
1. Google Cloud: enable the Data Manager API, OAuth client with scope `https://www.googleapis.com/auth/datamanager`. Paste `client_id`, `client_secret`, `access_token`, `refresh_token`. No developer token.
2. `customer_id` = the Google Ads account that owns the conversion action; `login_customer_id` = the manager you sign in as (same id when there is no manager); digits only.
3. `conversion_action_id`: numeric id of an "Import from clicks" conversion action.
4. Test with `validate_only` checked first. The `accountType` value `GOOGLE_ADS` comes from secondary guides (the docs page shows a placeholder): confirm with the validate call.

Take the gclid from the `lead_form` trigger of `google_ads` (`gclid`) or from the landing-page URL. `transaction_id` dedupes: a repeat is an adjustment.

## Needs from the kernel
Consent flow for oauth2 (tokens are pasted today). Enhanced conversions for leads (hashed user data) is not covered.

## Sources
- https://developers.google.com/data-manager/api/devguides/events/google-ads/offline/send-events
- https://developers.google.com/data-manager/api/reference/rest/v1/events/ingest
- https://developers.google.com/data-manager/api/reference/rest/v1/Destination
