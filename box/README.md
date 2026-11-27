# box

Box Platform API: make folders, upload a file, list a folder, read a file, create a shared link, and watch the service account's file events.
`upload_file` posts multipart form data to `upload.box.com` (an `attributes` JSON part, then the `file` part taken from an attachment id) and **requires the rangka-os release carrying contract 0083**. Up to 50 MB; chunked upload sessions are not covered. Box answers 409 when the name exists in the folder, so only a 429 is retried.
Category `other`. Docs: https://developer.box.com/reference/

## Setup (owner)
Requires the rangka-os release carrying contract 0084 (OAuth2 grants).
1. Box Developer Console: create a Custom App with "Server Authentication (Client Credentials Grant)". Application scopes: read and write all
   files and folders. Submit the app for authorization by a Box admin (Admin Console > Integrations > Platform Apps Manager) and re-authorize
   after any scope change.
2. Fill `client_id`, `client_secret` and `enterprise_id` (Developer Console > General Settings). Leave `access_token` and `expires_at` empty: the
   kernel posts `grant_type=client_credentials` with `box_subject_type=enterprise` and `box_subject_id=<enterprise_id>` to
   `https://api.box.com/oauth2/token` and renews the 60 minute token itself (Box issues no refresh token). The app then acts as its **Service
   Account**: it sees only folders shared with it, so invite the service account's login email (Developer Console > General Settings > Service
   Account Info) as a collaborator on the folders you want to read or watch. JWT app auth is the other server route (a decrypted private key,
   `assertion` in the kernel); a connector holds one grant, so this connector uses client credentials.
3. Scopes per action: `create_folder`, `upload_file`, `create_shared_link`: read and write all files and folders. `list_items`, `get_file`, `list_events`: read all files and folders.

## Watching events
Enable the poll trigger `event_occurred` (every 5 minutes, `GET /events?stream_type=changes`). The first poll sends `stream_position=now`, so no backlog is
emitted; the cursor is `next_stream_position`. Each event has `event_ref` (Box's `event_id`), `event_type` (for example `ITEM_UPLOAD`, `ITEM_CREATE`),
`item_id`, `item_type`, `name`, `created_by_id`. Flows filter on `event_type` and `item_type`. It sees the Service Account's own tree (folders shared with it
included), not the whole enterprise (that needs admin log streams). `list_items` then reads a folder.

Share link: `create_shared_link` sets `access` (`open`, `company`, `collaborators`) and returns `url` and `download_url`. `company` and `unshared_at` need a paid account.

## Webhook URL
Not enabled. When the kernel supports it the URL would be `/hooks/<org>/box/<trigger>` as the `address` of a webhook created with `POST /webhooks`.

## Needs from the kernel
- Webhook v2 signature: HMAC-SHA256 over the body bytes followed by the `BOX-DELIVERY-TIMESTAMP` bytes (base64), two keys (primary or secondary may
  match) and a 10 minute freshness check. Signature `lines` join with a newline, so this message cannot be written (`experimental.webhook`).
- Chunked upload sessions for files over 50 MB (not covered by contract 0083).

## Sources
- https://developer.box.com/reference/post-folders/, `.../get-folders-id-items/`, `.../put-files-id--add-shared-link/`, `.../get-events/`
- https://developer.box.com/guides/authentication/client-credentials/, https://developer.box.com/guides/authentication/jwt/without-sdk/
- https://developer.box.com/guides/webhooks/v2/ and `.../signatures-v2/`
