# Meta Commerce (catalogue, Conversions API, Lead Ads)

Requires the rangka-os release that carries contract 0087 (`sha256()` for the flow that hashes email and phone).

Covers: syncing Rangka items to a Meta catalogue (`items_batch`), sending Purchase/Lead conversions to the Conversions
API, and receiving Lead Ads leads.

## Setup
1. Business Settings > Users > System users: create a system user, assign the catalogue, dataset (pixel) and Page, and
   generate a never-expiring token with `catalog_management`, `ads_management`, `leads_retrieval`, `pages_show_list`,
   `pages_read_engagement`, `pages_manage_metadata`. Paste it as the access token.
2. Fill the catalogue ID and the dataset/pixel ID (Events Manager).
3. App settings > Basic: copy the App secret (the kernel checks `X-Hub-Signature-256`).
4. Webhooks > Page: callback URL `/hooks/<org>/meta_commerce/lead_received`, verify token = the generated one, subscribe
   the Page to `leadgen` ONLY (any other field would reach the same URL with no lead id and be refused). Install the app on
   the Page.

## Personal data and hashing
`send_event` has no plain email or phone input on purpose. Meta needs SHA-256 hashes (email trimmed and lowercased;
phone digits only with country code). Callers pass `email_sha256` / `phone_sha256` already hashed; at least one of the two
is required for Meta to match the event. Never send unhashed email or phone to Meta.

The flow does the hashing with the kernel's `sha256()` (contract 0087; it gives lower-case hex, and null for null or an empty
text, so a missing email stays missing instead of becoming a hash that matches every other empty one):

```yaml
input:
  email_sha256: "sha256(customer_email.trim().lowerAscii())"
  phone_sha256: "sha256(phone.replace('+', '').replace(' ', '').replace('-', ''))"   # digits, country code first (62...)
```
`sha256()` runs in the kernel only, not in a field a paired device computes.

## Lead Ads
The leadgen webhook gives only `leadgen_id`, `form_id`, `page_id`, `ad_id`, `created_time`. The trigger `confirm`s with
`get_lead` (GET `/{leadgen_id}`), so `field_data` (the form answers) comes from Meta's own answer, and a delivery Meta
cannot confirm starts no flow (Meta retries).

## Needs from the kernel
- `confirm` per `for_each` item: a delivery that batches several leads in `entry[]`/`changes[]` currently reports only
  the first one.
- A trigger-level filter on `changes[].field == 'leadgen'`.

## Notes
- Price is sent as `"<rupiah> IDR"` (items_batch format). `allow_upsert` is on, so `UPDATE` creates a missing item.
- `check_batch` (GET `/{catalog_id}/check_batch_request_status?handle=`) reads the handle from `upsert_item`; its answer shape
  was not pinned from the docs, so it has no `output`.
- Response shape of the Conversions API (`events_received`, `fbtrace_id`) was not on the docs page read, so `send_event` has
  no `output`.

## Sources
- https://developers.facebook.com/docs/marketing-api/reference/product-catalog/items_batch/
- https://developers.facebook.com/documentation/ads-commerce/catalog/guides/manage-catalog-items/catalog-batch-api/migrate-to-items-batch
- https://developers.facebook.com/docs/marketing-api/conversions-api/using-the-api
- https://developers.facebook.com/docs/marketing-api/conversions-api/parameters/customer-information-parameters
- https://developers.facebook.com/docs/marketing-api/guides/lead-ads/retrieving
