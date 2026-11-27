# box

Box Platform API: make folders, upload a file, list a folder, read a file, create a shared link, and watch the user's file events.

`upload_file` posts multipart form data to `upload.box.com` (an `attributes` JSON part, then the `file` part taken from an attachment id) and **requires the rangka-os release carrying contract 0083**. Up to 50 MB; chunked upload sessions are not covered. Box answers 409 when the name exists in the folder, so only a 429 is retried.
Category `other`. Docs: https://developer.box.com/reference/

## Setup (owner)
1. Box Developer Console: create a Custom App with "User Authentication (OAuth 2.0)". Application scopes: read and write all files and folders.
   Fill `client_id`, `client_secret`.
2. Get tokens once (authorization code flow) and paste `access_token` and `refresh_token`. The kernel refreshes before a call only when no access token is stored or a stored `expires_at` is near; it
   never refreshes on a 401. A pasted access token (1 hour) has no stored expiry, so it is used until Box refuses it; that call fails, and the owner
   reconnects by pasting a fresh pair. After the kernel has refreshed once it stores an expiry and refreshes on time. **Unverified:** Box refresh tokens
   are believed to be single use (every refresh returns a new one, which the kernel saves), but the refresh page I read does not say so. If the connector sits idle so long that the refresh token
   lapses (Box expires unused refresh tokens), repeat step 2.
3. Scopes per action: `create_folder`, `upload_file`, `create_shared_link`: read and write all files and folders. `list_items`, `get_file`, `list_events`: read all files and folders.

## Watching events
Enable the poll trigger `event_occurred` (every 5 minutes, `GET /events?stream_type=changes`). The first poll sends `stream_position=now`, so no backlog is
emitted; the cursor is `next_stream_position`. Each event has `event_ref` (Box's `event_id`), `event_type` (for example `ITEM_UPLOAD`, `ITEM_CREATE`),
`item_id`, `item_type`, `name`, `created_by_id`. Flows filter on `event_type` and `item_type`. It sees the connected user's own tree (shared folders the user
collaborates on included), not the whole enterprise (that needs admin log streams). `list_items` then reads a folder.

Share link: `create_shared_link` sets `access` (`open`, `company`, `collaborators`) and returns `url` and `download_url`. `company` and `unshared_at` need a paid account.

## Webhook URL
Not enabled. When the kernel supports it the URL would be `/hooks/<org>/box/<trigger>` as the `address` of a webhook created with `POST /webhooks`.

## Needs from the kernel
- OAuth consent flow so the owner does not paste tokens.
- Webhook v2 signature: HMAC-SHA256 over the body bytes followed by the `BOX-DELIVERY-TIMESTAMP` bytes (base64), two keys (primary or secondary may
  match) and a 10 minute freshness check. Signature `lines` join with a newline, so this message cannot be written (`experimental.webhook`).
- Chunked upload sessions for files over 50 MB (not covered by contract 0083).
- JWT app auth and client credentials (service account) are not supported by the kernel.

## Sources
- https://developer.box.com/reference/post-folders/, `.../get-folders-id-items/`, `.../put-files-id--add-shared-link/`, `.../get-events/`
- https://developer.box.com/reference/post-oauth2-token--refresh/
- https://developer.box.com/guides/webhooks/v2/ and `.../signatures-v2/`
