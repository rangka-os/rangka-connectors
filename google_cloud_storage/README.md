# google_cloud_storage

Google Cloud Storage JSON API: list objects, read an object's metadata, store a JSON document, upload a file, watch a prefix for new objects.
Category `other`. Docs: https://docs.cloud.google.com/storage/docs/json_api/v1

## Setup (owner)
1. Google Cloud Console: enable "Cloud Storage JSON API", create a service account and give it the roles it needs on the bucket
   (for example `roles/storage.objectAdmin`, or `objectViewer` for read-only use).
2. IAM > Service Accounts > Keys > Add key (JSON). Paste the whole key file as downloaded into `service_account_key` (the kernel reads its
   `client_email` and key id); leave `access_token` and `expires_at` empty. The kernel signs a JWT with the key, posts it to
   `https://oauth2.googleapis.com/token` (`grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer`, scope
   `https://www.googleapis.com/auth/devstorage.read_write`) and renews the token (1 hour) itself. Requires the rangka-os release carrying
   contract 0084 (OAuth2 grants). A connector holds one grant, so the user refresh-token route is no longer offered here.
3. `bucket`: bucket name without `gs://`. `watch_prefix`: the prefix to watch, e.g. `masuk/` (empty: the whole bucket).
4. Scope: the connector requests `https://www.googleapis.com/auth/devstorage.read_write` for every action (the token is shared; `list_objects`, `get_object`, `object_listed` would need only `read_only`). The service account needs IAM `storage.objects.list`, `.get`, `.create`
   (and `.delete` to overwrite an object).

## What it does
- GCS has no folders: a folder is a name prefix ending in `/`. `list_objects` with `delimiter: /` lists one level and returns the sub-folders in `prefixes`.
- `put_json_object` stores a JSON document (an export, receipt data) as an `application/json` object. A PDF or image goes through `upload_object`.
  `if_generation_match: 0` makes it create-only.
- `upload_object` stores any file from an attachment id (a PDF or image) with `uploadType=media`: the attachment's bytes are the raw request body and the object takes the attachment's Content-Type. It **requires the rangka-os release carrying contract 0083**. Up to 50 MB per request; `if_generation_match: 0` makes it create-only. Only a 429 is retried: with `if_generation_match: 0`, a retry after a write that did commit answers 412, and a flow should treat a 412 on such a call as "already uploaded".
- `get_object` returns metadata and `media_link` (Google's own URL-encoded download link; it needs an `Authorization` header, so it is not a link to hand out; a link for others needs a signed URL, see below). There is no `public_url` field: the kernel's CEL has no URL-encoding, so a link built from the object name would break on spaces or special characters.

## Watching a prefix
`objects.list` has no "updated after" filter and orders by name, so the poll trigger `object_listed` (every 5 minutes) lists `watch_prefix` in full
(pages of 1000, `nextPageToken` followed) and the kernel's dedupe emits one event per `bucket/name#generation`: a new or overwritten object fires once.
The first poll emits every object already there; the kernel forgets seen events after 30 days. Each poll runs one database insert per object already present (the dedupe check), and the list stops after 50 pages (50,000 objects), so objects past that are never seen. Keep the prefix small (a per-month prefix such as
`masuk/2026-11/`, or move or delete processed objects) and make flows idempotent on `object_ref`. `size` is a string, as GCS sends it.

## Webhook URL
None. Cloud Storage notifications go through Pub/Sub; a push subscription authenticates with an OIDC JWT bearer token (RS256) that the kernel cannot verify
(`experimental.pubsub_push`).

## Needs from the kernel
- A readable `Location` response header for resumable uploads, for files over 50 MB (`experimental.resumable_upload`).
- RSA signing for V4 signed URLs (the service account key is kernel-only, so an action cannot sign with it): `experimental.signed_url`.
- RS256 JWT verification of the Pub/Sub push token.

## Contract 0077 (request signing): what closed, what remains

The service-account token (an RS256 JWT assertion posted to the token URL) is run by the kernel since contract 0084.
GCS V4 signed URLs (`GOOG4-RSA-SHA256`) and inbound Pub/Sub JWT verification are still out of scope of 0077.

## Sources
- https://docs.cloud.google.com/storage/docs/json_api/v1/objects/list, `.../objects/get`, `.../objects/insert`
- https://docs.cloud.google.com/storage/docs/access-control/signing-urls-manually
- https://docs.cloud.google.com/storage/docs/pubsub-notifications
