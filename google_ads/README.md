# Google Ads

Offline click conversions (`upload_click_conversion`) and the lead form webhook (`lead_form`). Spec, API v26.

## Setup (owner)
1. Google Cloud Console: create an OAuth client, enable the Google Ads API, consent with scope `https://www.googleapis.com/auth/adwords`. Paste `client_id`, `client_secret`, `access_token`, `refresh_token`.
2. Google Ads manager account > Admin > API Center: copy the developer token (`developer_token`).
3. `customer_id`: the account that owns the conversion action (digits only). If you reach it through a manager account, fill `login_customer_id` with the manager's id.
4. Create a conversion action of type "Import from clicks" (UPLOAD_CLICKS) and note its numeric id: paste it as `conversion_action_id`.

## Webhook
Lead form extension > Webhook integration: URL `/hooks/<org>/google_ads/lead_form`, Key = the `google_key` field. Use "Send test data" to check delivery (`is_test` true; flows skip it).
The key travels in the JSON body, which the kernel cannot verify yet, so `authentic` is always false: create leads as unconfirmed drafts, dedupe on `lead_ref`, and look up email/phone in `columns` by `column_id`.
Click the lead's `gclid` through to `upload_click_conversion` when the lead becomes a sale (value in whole rupiah, currency IDR, `order_id` = invoice number).

## Needs from the kernel
- A webhook `verify` that compares a JSON body field (`google_key`) with an auth secret in constant time (`experimental.lead_form`).
- Consent flow for oauth2 (the owner pastes tokens today).

## New integrations: use google_data_manager
Google says that since 15 June 2026 new offline-conversion implementations must use the Data Manager API. `upload_click_conversion` is only for accounts already on the Google Ads API path. For anything new, use the `google_data_manager` connector (`ingest_conversion`); the `lead_form` trigger here is unaffected.

## Sources
- https://developers.google.com/google-ads/api/docs/conversions/upload-offline
- https://developers.google.com/google-ads/webhook/docs/implementation
- https://developers.google.com/google-ads/webhook/docs/samples
- https://developers.google.com/google-ads/api/rest/auth
- https://developers.google.com/google-ads/api/docs/sunset-dates
