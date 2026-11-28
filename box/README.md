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
`/hooks/<org>/box/file_event`, as the `address` of a webhook created with `POST /webhooks` (target folder, triggers such as
`FILE.UPLOADED`). Requires the rangka-os release carrying contract 0086.

The signature is checked: `BOX-SIGNATURE-PRIMARY` is base64 HMAC-SHA256 of the body followed by `BOX-DELIVERY-TIMESTAMP`, and
a delivery more than 10 minutes old is refused. Set `primary_key` to the primary key from Developer Console > your app >
Webhooks > Manage signature keys. The secondary signature is not checked: when you rotate, paste the new primary key (the kernel
accepts the old one for a day). The delivery timestamp is read as RFC 3339 and Box's page gives no format: this is an assumption, so confirm it with one real
delivery. A wrong guess refuses every delivery (fails closed, 401); if so, drop `timestamp` and `max_age`.

**Regenerating the primary key:** between regenerating it at Box and pasting the new value into `primary_key`, deliveries signed with the new key are refused (401, Box retries). Paste it straight away; the previous value stays accepted for a day only as a key version in Rangka, which does not help here because Box already signs with the new key. A notice names a file; read the file with `get_file` before
acting on it.

## Needs from the kernel
- Chunked upload sessions for files over 50 MB (not covered by contract 0083).

## Sources
- https://developer.box.com/reference/post-folders/, `.../get-folders-id-items/`, `.../put-files-id--add-shared-link/`, `.../get-events/`
- https://developer.box.com/guides/authentication/client-credentials/, https://developer.box.com/guides/authentication/jwt/without-sdk/
- https://developer.box.com/guides/webhooks/v2/ and `.../signatures-v2/`
