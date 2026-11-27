# excel_online

Excel workbooks stored in OneDrive or SharePoint, through the Graph workbook API: list worksheets, read a range, write a range,
add table rows, open a workbook session. Category `operations`. Docs: https://learn.microsoft.com/en-us/graph/api/resources/excel

## Setup (owner)
The Entra app registration MUST be multi-tenant ("Accounts in any organizational directory"): the kernel refreshes at the fixed
`https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (work or school accounts; the table-row and session calls do
not work on personal accounts anyway), and a single-tenant app cannot refresh there. The kernel's refresh sends no scope, so mint
the refresh token for this connector's own resource (Graph `Files.ReadWrite`, `offline_access`); do not reuse the `onedrive`
connector's token. Tokens: scope `Files.ReadWrite offline_access`, `drive_id` from
`GET /me/drive` or `GET /sites/{site-id}/drive`). The workbook API accepts delegated tokens only. Get a file's `item_id` with the
`onedrive` connector (`list_children`, `get_item`).
- `list_worksheets`, `get_range`, `update_range`: Files.ReadWrite (work, school or personal account).
- `add_table_rows`, `create_session`: Files.ReadWrite, work or school accounts only.

## Notes
- Ranges are A1 addresses (`A1:C10`); `values`, `text` and `formulas` are 2-dimensional arrays, and `update_range` needs an array
  of exactly the range size (null leaves a cell alone).
- `add_table_rows` appends and is not idempotent; put many rows in one call (Graph recommends batching).
- Session: call `create_session`, pass its `session_id` to later calls (header `workbook-session-id`). Optional; without it every
  edit is saved at once.
- No trigger: Graph has no change notification for workbook content. Poll with `get_range`, or watch the file's
  `lastModifiedDateTime` with the `onedrive` poll.

## Needs from the kernel
- OAuth consent flow (authorization code): not run by the kernel. App-only access is not an option: Microsoft Graph's workbook API lists Application permissions as "Not supported" (learn.microsoft.com/en-us/graph/api/workbook-list-worksheets, read 28 Nov 2026), so this connector stays on the delegated refresh_token grant (contract 0084 changes nothing for it). The token URL stays the multi-tenant `organizations` endpoint.
- A path placeholder that keeps `/` (one `drive` field instead of `drive_id`).
- Long-running operations (`Prefer: respond-async`, 202 with a `Location` to poll) are not used.

## Sources
- https://learn.microsoft.com/en-us/graph/api/workbook-list-worksheets
- https://learn.microsoft.com/en-us/graph/api/range-get, `.../range-update`
- https://learn.microsoft.com/en-us/graph/api/table-post-rows
- https://learn.microsoft.com/en-us/graph/api/workbook-createsession
