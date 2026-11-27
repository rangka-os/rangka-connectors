# dropbox

Dropbox API v2: make folders, list a folder, read metadata, create or find a share link, and watch one drop folder for new files.
Category `other`. Docs: https://www.dropbox.com/developers/documentation/http/documentation

## Setup (owner)
1. Dropbox App Console: create an app (scoped access). Permissions: `files.metadata.read`, `files.content.write`, `sharing.write`, `sharing.read`.
   Fill `client_id` (App key) and `client_secret` (App secret).
2. Get tokens once with `token_access_type=offline` (authorization code flow, then POST to `https://api.dropboxapi.com/oauth2/token`), and paste
   `access_token` and `refresh_token`. The kernel refreshes before a call only when no access token is stored or a stored `expires_at` is near (it saves
   one after each refresh); it never refreshes on a 401. A pasted access token has no stored expiry, so it is used until Dropbox refuses it (these tokens
   last about 4 hours); that call fails, and the owner reconnects by pasting a fresh pair. Dropbox refresh tokens do not expire. **Unverified:** that
   Dropbox accepts `client_id` and `client_secret` in the refresh form body (taken from Dropbox's published refresh examples, not tested).
3. `watch_path`: the folder to watch, e.g. `/Rangka/Masuk`. It is a required field, so the poll cannot watch the root: Dropbox names the root with an empty
   string, and a blank `watch_path` gives needs_auth. (I did not find Dropbox docs saying `/` is accepted, so it is not used.) The kernel does keep an
   empty string in a request body, so a flow can pass `path: ""` to `list_folder` or `get_latest_cursor` to list the root. Root support in `get_metadata` is unconfirmed.
4. Scopes per action: `create_folder`: `files.content.write`. `list_folder`, `list_folder_continue`, `get_latest_cursor`, `get_metadata`: `files.metadata.read`.
   `create_shared_link`: `sharing.write`. `list_shared_links`: `sharing.read`.

## Watching a folder
Enable the poll trigger `file_listed` (every 5 minutes). It lists `watch_path` (not recursive) and the kernel emits one event per
file id + `rev`, so a new file or a new revision fires once. Subfolders are listed too: their events have `is_folder: true`, `file_ref` `<id>:folder` and null
`rev` and `size`, so flows should skip them. The poll reads one `list_folder` page (`limit` 2000, the maximum) and does not follow `has_more`, so entries
beyond the first 2000 in the folder (folders count) are never seen: keep the drop folder small or move processed files out. The first poll emits all files already in the folder. The kernel forgets seen events after 30
days, so a file left in the folder fires again then: make flows idempotent on `file_ref`, or move processed files out. 

Upload: `upload` sends the bytes of an attachment (`type: file`, an `att_...` id) to `content.dropboxapi.com/2/files/upload` as a raw `application/octet-stream` body, with `path`, `mode`, `autorename` as JSON in the `Dropbox-API-Arg` header (built by the kernel, non-ASCII escaped). It **requires the rangka-os release carrying contract 0083**. Up to 50 MB per request (Dropbox allows 150 MiB; upload sessions are not covered). `autorename` makes `name (1)` on a conflict, so a repeat would duplicate the file and only a 429 is retried. Scope `files.content.write`.

Share links: `create_shared_link` returns `url`, `file_id` (the file's id, not a link id), `name`, `expires`. It answers 409 `shared_link_already_exists` when a link exists; call `list_shared_links` with the path then.

## Webhook URL
`/hooks/<org>/dropbox/push_received`, registered in App Console > Webhooks (Dropbox then sends a GET with `?challenge=`; the
kernel echoes it as `text/plain` with `nosniff`). Requires the rangka-os release carrying contract 0086.
Every POST is checked with `X-Dropbox-Signature` (hex HMAC-SHA256 of the body, keyed with the app secret: put it in the
`client_secret` field). Dropbox sends no timestamp, so there is no freshness window. The notification only names the accounts
that changed and carries no file data; each delivery emits `account_id` plus `at` (the receive time), so a retry is a second
event and a flow that then calls `list_folder_continue` with its cursor must be idempotent.

## Needs from the kernel
- OAuth consent flow (authorization code) so the owner does not paste tokens.
- Upload sessions (chunked bodies) for files over 50 MB (`experimental.upload_session`).
- Seeding a poll cursor (`get_latest_cursor` when the cursor is null) for the real change feed (`experimental.cursor_poll`).

## Sources
- https://www.dropbox.com/developers/documentation/http/documentation
- https://docs.dropboxapi.com/dropbox-api/docs/webhooks
- https://github.com/dropbox/dropbox-api-spec (files.stone, sharing.stone)
