# google_cloud_storage

Google Cloud Storage JSON API: list objects, read an object's metadata, store a JSON document, upload a file, watch a prefix for new objects.
Category `other`. Docs: https://docs.cloud.google.com/storage/docs/json_api/v1

## Setup (owner)
1. Google Cloud Console: enable "Cloud Storage JSON API" (Cloud Storage), create an OAuth client, fill `client_id` and `client_secret`.
2. Get a refresh token once (OAuth Playground or a script) with `access_type=offline` and `prompt=consent`; paste `access_token` and `refresh_token`. The kernel refreshes before a call only when no
   access token is stored or a stored `expires_at` is near; it never refreshes on a 401. A pasted access token (1 hour) has no stored expiry, so it is
   used until Google refuses it; that call fails, and the owner reconnects by pasting a fresh pair.
3. `bucket`: bucket name without `gs://`. `watch_prefix`: the prefix to watch, e.g. `masuk/` (empty: the whole bucket).
4. Scopes: `list_objects`, `get_object`, `object_listed`: `https://www.googleapis.com/auth/devstorage.read_only`. `put_json_object`, `upload_object`:
   `https://www.googleapis.com/auth/devstorage.read_write` (or `cloud-platform`). The user also needs IAM `storage.objects.list`, `.get`, `.create`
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
- OAuth consent flow so the owner does not paste tokens.
- A readable `Location` response header for resumable uploads, for files over 50 MB (`experimental.resumable_upload`).
- RSA signing for V4 signed URLs and for the service account JWT (jwt-bearer token request): `experimental.signed_url`, `experimental.service_account`.
- RS256 JWT verification of the Pub/Sub push token.

## Contract 0077 (request signing): what closed, what remains

RSA signing now exists (`rsa-sha256`), which is not enough here: the service-account flow posts an RS256 JWT assertion
(`grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer`) to the token URL and uses the answer as the bearer. That is a
token-acquisition step with `base64url` JWT encoding, listed as a follow-up in contract 0077, so `experimental.service_account` stays.
GCS V4 signed URLs (`GOOG4-RSA-SHA256`) and inbound Pub/Sub JWT verification are also out of scope of 0077.

## Sources
- https://docs.cloud.google.com/storage/docs/json_api/v1/objects/list, `.../objects/get`, `.../objects/insert`
- https://docs.cloud.google.com/storage/docs/access-control/signing-urls-manually
- https://docs.cloud.google.com/storage/docs/pubsub-notifications
