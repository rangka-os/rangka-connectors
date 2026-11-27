# google_drive

Google Drive API v3: make folders and empty files, upload a file, list a folder, read metadata, share a file, and watch changes.
Category `other`. Docs: https://developers.google.com/drive/api/reference/rest/v3

## Setup (owner)
1. Google Cloud Console: create a project, enable "Google Drive API", create an OAuth client (type Web or Desktop), fill
   `client_id` and `client_secret`.
2. Get a refresh token once (OAuth Playground or a one-off script) with `access_type=offline` and `prompt=consent`, and
   paste `access_token` and `refresh_token`. The kernel refreshes the access token itself.
3. Scopes, per action:
   - `create_folder`, `create_file`, `upload_file`, `update_file_metadata`, `share_file`: `https://www.googleapis.com/auth/drive.file`
   - `list_files`, `get_file`, `list_changes`, `get_start_page_token`, `watch_changes`: `drive.file` sees only files this app
     created or the owner opened with it; `https://www.googleapis.com/auth/drive.readonly` (or `drive`) to see other files.
   Prefer `drive.file`; `drive` and `drive.readonly` are restricted scopes (Google may require a security review).

## Uploading a file
`upload_file` sends the bytes of an attachment (`type: file`, an `att_...` id) as a raw body with `uploadType=media`, up to 5 MB, and
the file takes the attachment's Content-Type. It **requires the rangka-os release carrying contract 0083**. A simple upload carries no
metadata, so the file arrives named `Untitled` in My Drive; the flow then calls `update_file_metadata` with the returned `file_id`
(`name`, `add_parents` = the target folder id, `remove_parents: root`). Drive has no idempotency key and each call creates a
file, so `upload_file` is retried on 429 only.

## Keeping a folder in sync
Enable the poll trigger `files_modified` (every 5 minutes, `files.list` ordered by `modifiedTime`). Nothing needs seeding:
the first poll starts at 00:00 UTC of the day it is enabled, then the cursor is the newest `modifiedTime` seen. It emits one
event per new or edited file with `file_ref` (file id + modifiedTime, the flow's idempotency key), `trashed`, `name`,
`mime_type`. Limits: it does not report deletions or lost access, and reads at most 1000 files per poll. A flow that files
an upload by folder calls `list_files` with `folder_id`.

The changes feed (deletions, shared drives) is NOT enabled: do not declare it as a trigger until the kernel can seed a
cursor (see `experimental.changes_poll`). `get_start_page_token` and `list_changes` work as actions for a flow that keeps
its own token.

## Webhook URL
`watch_changes` can open a push channel, but its notification has no body and the kernel cannot read headers yet, so
there is no live webhook trigger (see below). Use the poll. When the kernel supports it, register
`/hooks/<org>/google_drive/push_received` as the channel address (https only), with `channel_token` as the token.

## Needs from the kernel
- OAuth consent flow (authorization code) so the owner does not paste tokens; the kernel only refreshes.
- `multipart/related` request bodies (`uploadType=multipart`), and for `uploadType=resumable` reading the `Location` response header and chunked bodies. Uploads up to 5 MB go through `upload_file` plus `update_file_metadata`; the rest is under `experimental.upload`.
- Request headers available to `emit` (`X-Goog-Message-Number`, `X-Goog-Resource-State`, `X-Goog-Changed`). The channel
  token check (`verify: header X-Goog-Channel-Token equals auth.channel_token`) already works, but without header emit every
  push would look identical and be dropped as a duplicate. Declared in `experimental.push_received`.
- A channel lives at most one week (changes) and is not renewed by Google: a scheduled flow calls `watch_changes` again.
- Seeding a poll cursor (call `get_start_page_token` when the cursor is null, or read an owner value in a poll input) to enable the changes poll.
- Auth secrets cannot be placed in a request body, so `watch_changes` takes the channel token as an input.

## Sources
- https://developers.google.com/drive/api/reference/rest/v3/files/create, `.../files/list`, `.../files/get`
- https://developers.google.com/drive/api/reference/rest/v3/permissions/create
- https://developers.google.com/drive/api/reference/rest/v3/changes/list, `.../changes/watch`
- https://developers.google.com/drive/api/guides/push
- https://developers.google.com/drive/api/guides/manage-uploads

## Channel token (watch_changes)
The token travels in the flow definition and Google echoes it in `X-Goog-Channel-Token`. It must equal the connector's
`auth.channel_token`, be random and used for this channel only, and is never the OAuth token or any other credential.
