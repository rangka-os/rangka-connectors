# google_sheets

Google Sheets API v4: read a range, append rows, update a range, add a tab, create a spreadsheet. Category `operations`.
Docs: https://developers.google.com/sheets/api/reference/rest

## Setup (owner)
1. Google Cloud Console: enable "Google Sheets API", create an OAuth client, fill `client_id` and `client_secret`.
2. Get a refresh token once (`access_type=offline`, `prompt=consent`) and paste `access_token` and `refresh_token`.
3. Scopes: `https://www.googleapis.com/auth/drive.file` (spreadsheets this app created or the owner opened with it),
   `https://www.googleapis.com/auth/spreadsheets` (any spreadsheet), `.../spreadsheets.readonly` (only `get_values`).
   `drive.file` is the narrowest; use `spreadsheets` only for a sheet the owner already has.

## Keeping a list or report in sync with a sheet
- Out (flow to sheet): after a document is posted, call `append_values` with `range` = the tab name, `values` =
  `[[number, date, customer, total, status]]`, `value_input` `USER_ENTERED`, `insert_data` `INSERT_ROWS`, and `row_key` =
  the document number. The key only stops the same flow step from being queued twice for one `row_key`; it does not prevent a duplicate when Google applied the request but answered with an error. The connector retries `append_values` on 429 only, never on 5xx: after a 5xx, look at the sheet before appending again. To correct a row later, `update_values` with
  its range (keep the row number from `updated_range` in the answer).
- In (sheet to import): `get_values` with `Sheet1!A2:F`, one flow run per row. Keep the number of the last imported row
  (or a "done" column written back with `update_values`) in the flow, so a rerun skips rows already imported.
- Reports: `create_spreadsheet` once per period, `add_sheet` for a new tab, then `update_values` to fill it.

## Polling, no push
Sheets has no change notification. A flow reads on a schedule (`get_values` every few minutes). Google Drive's
`changes.watch` (see `google_drive`) only says that the file changed, not which cells. The connector has no triggers.

## Needs from the kernel
- OAuth consent flow (authorization code); the kernel only refreshes a pasted token.
- Nothing else: all five actions are JSON requests.

## Sources
- https://developers.google.com/sheets/api/reference/rest/v4/spreadsheets.values/get, `.../append`, `.../update`
- https://developers.google.com/sheets/api/reference/rest/v4/spreadsheets/batchUpdate, `.../request`, `.../create`
