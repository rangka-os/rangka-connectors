# onedrive

OneDrive and SharePoint document libraries through Microsoft Graph drives: create a folder, list a folder, read an item,
create a sharing link, upload a file (up to 250 MB), read the change feed. Category `other`. Docs: https://learn.microsoft.com/en-us/graph/api/resources/onedrive

## Setup (owner)
1. Entra admin center > App registrations: register an app. The kernel refreshes at one fixed URL
   (`https://login.microsoftonline.com/common/oauth2/v2.0/token`), so the app MUST be multi-tenant: choose "Accounts in any
   organizational directory and personal Microsoft accounts" (a single-tenant app cannot refresh there). Add a client secret;
   fill `client_id`, `client_secret`.
2. The kernel's refresh sends no scope, so mint the refresh token for this connector's own resource (Graph Files/Sites scopes below, plus `offline_access`). Get a token once (authorization code flow, or Graph Explorer for a test) with scopes `Files.ReadWrite offline_access`
   and paste `access_token` and `refresh_token`. The kernel refreshes the access token itself.
3. `drive_id`: call `GET https://graph.microsoft.com/v1.0/me/drive` (OneDrive) or `GET /sites/{site-id}/drive` (SharePoint
   library) and paste the `id`.
4. Scopes per action: `create_folder`, `create_link`, `upload_file`: `Files.ReadWrite`. `list_children`, `get_item`, `list_changes`,
   `poll_changes`: `Files.Read` is enough (`Files.ReadWrite` covers all). SharePoint libraries may need `Sites.ReadWrite.All`.

## Uploading a file
`upload_file` sends the bytes of an attachment (`type: file`, an `att_...` id of the org) as a raw body with
`PUT /drives/{drive_id}/items/{parent_id}:/{file_name}:/content`: the file lands named and in its folder in one call, up to
250 MB, which is enough for a print PDF or an org backup archive. `conflict` is `replace` by default (Graph's own default
for this call), so a retry writes the same file again; `rename` keeps both. It requires the rangka-os release carrying
contract 0083. rangka-apps module `drive_export` calls it from a flow.

## Watching changes
Enable the poll trigger `item_changed` (every 5 minutes, `/me/drive/root/delta`). The first poll sends `token=latest`, so
existing files are not emitted; later polls send the token cut from the `@odata.deltaLink`, and `@odata.nextLink` pages are
followed. Each event has `item_ref` (id + lastModifiedDateTime, or id + `deleted`), `deleted`, `is_folder`, `name` (null for
deleted items). It covers the signed-in user's own OneDrive only. For a SharePoint library a flow calls `list_changes` with
its own token. The cut-out of the token assumes the documented link shapes (`delta?token=T`, `delta?(token='T')`); it has not
been run against a live tenant. CEL has no split or substring, so the trigger's cursor accepts only `/me/drive/delta` and
`/me/drive/root/delta` links in the shapes above, decodes the common percent escapes (%3D %2B %2F %3B %23 %25) and otherwise
keeps the old cursor (never a URL). An exotic escape would be double-encoded. `list_children` is truncated past one page
(`has_more`). The `fixtures/poll_changes_shape_*.json` files document the link shapes the cursor handles; `tests/check_fixtures.py`
reads only `<action>.json`, so they are samples, not checked.

## Webhook URL
`/hooks/<org>/onedrive/drive_notification` receives Microsoft Graph change notifications (OneDrive or SharePoint drive; a drive root subscription lives up to 42300 minutes). Requires the rangka-os release carrying
contract 0086.

- Set the `client_state` field to a random secret string (up to 128 characters), then create the Graph subscription (POST
  `https://graph.microsoft.com/v1.0/subscriptions`) with that same value as `clientState` and the hook URL as `notificationUrl`.
  The kernel refuses a secret in a request body, so create the subscription outside Rangka.
- Graph validates the URL with a POST carrying `?validationToken=`; the kernel answers it with the token as `text/plain` and
  starts nothing (it must happen within 10 seconds, so the site must be reachable when you create the subscription).
- Every notification is accepted only when each item in `value` carries the `clientState` (constant-time compare); Graph offers
  no signature. The notification only says that something changed; read the item or use the poll.
- Subscriptions expire and must be renewed with PATCH before then; Graph reports it in lifecycle notifications.

## Needs from the kernel
- OAuth consent flow (authorization code): not run by the kernel; the owner pastes a refresh token.
- **Delegated only, on purpose (contract 0084).** Client credentials with a tenant in the token URL now exist in the rangka-os release carrying that
  contract, but this connector keeps the delegated refresh_token grant: `poll_changes` (the `item_changed` trigger) reads `/me/drive`, an app-only token
  has no `/me`, and app-only tokens cannot read a personal Microsoft account's OneDrive, which this connector supports. An app-only OneDrive/SharePoint
  connector would use `/drives/{drive_id}` for everything and need work or school accounts.
- 
- Upload sessions for files over 250 MB: chunk PUTs with a Content-Range header, no Authorization on the pre-authenticated
  `uploadUrl`, and a call to a URL taken from an answer. Under `experimental`. Files up to 250 MB go through `upload_file`
  (raw body, rangka-os contract 0083).
- Answering the Graph subscription validation POST (`validationToken` in the query, echoed as text/plain) and checking
  `clientState` inside the JSON body.
- A poll cursor that can hold a full deltaLink (or a poll action URL that accepts one), to poll any drive.
- The token URL stays the multi-tenant `common` endpoint (a tenant placeholder in `auth.token_url` is possible now, but would break personal accounts).
- A path placeholder that keeps `/`, so `me/drive` or `sites/{id}/drive` could be one field (now `drive_id`).

## Sources
- https://learn.microsoft.com/en-us/graph/api/driveitem-post-children
- https://learn.microsoft.com/en-us/graph/api/driveitem-list-children, `.../driveitem-get`
- https://learn.microsoft.com/en-us/graph/api/driveitem-createlink
- https://learn.microsoft.com/en-us/graph/api/driveitem-delta
- https://learn.microsoft.com/en-us/graph/api/driveitem-put-content
- https://learn.microsoft.com/en-us/graph/api/driveitem-createuploadsession
