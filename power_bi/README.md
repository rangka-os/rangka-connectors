# Power BI

Pushes business data into Power BI push datasets: create a dataset, add rows (max 10,000 per request), clear a table, list
datasets, each for My workspace or a given workspace (`*_in_group`). `stream_rows` pushes to a streaming dataset by its push URL.
Microsoft will stop creating new real-time semantic models after 31 Oct 2027 (existing ones keep working).

Actions: `list_datasets`, `list_datasets_in_group`, `create_push_dataset`, `create_push_dataset_in_group`, `add_rows`,
`add_rows_in_group`, `clear_rows`, `clear_rows_in_group`, `stream_rows`.

## Auth setup (owner)
1. Entra admin center > App registrations > New registration, MULTI-TENANT (work or school accounts in any organizational directory; required, the token URL is fixed), add a client secret.
2. API permissions > Power BI Service (delegated): `Dataset.ReadWrite.All` (create, add rows, clear, list) or
   `Dataset.Read.All` (list only), and `offline_access`. In the Power BI admin portal allow service/app access to the REST API if required.
**Own token (important):** this connector needs its OWN refresh token, minted with only `https://analysis.windows.net/powerbi/api/Dataset.ReadWrite.All` and `offline_access`. The kernel's refresh sends no scope, so a Graph token fails with 401 here and mixed-resource tokens return only one resource's token. Never share tokens with `microsoft_teams`.
3. Make the first access and refresh token once (authorization-code flow) through the authorize endpoint
   (`https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize`, scopes
   `https://analysis.windows.net/powerbi/api/Dataset.ReadWrite.All offline_access`), POST the returned `code` to `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (`grant_type=authorization_code`, `client_id`, `client_secret`, `code`, `redirect_uri`, same `scope`), paste `access_token` and `refresh_token`.
4. Streaming dataset (optional, UNVERIFIED: the URL shape is from community posts and `stream_rows` is untested): in the Power BI service create a streaming dataset (API). From its push URL
   `https://api.powerbi.com/beta/<tenant>/datasets/<dataset>/rows?key=<key>` fill `stream_tenant_id`, `stream_dataset_id`, `stream_key`.
   One streaming dataset per connection; the key goes in the query (warning kept on purpose).

Limits (push): 75 tables/columns, 10,000 rows per request, 1,000,000 rows per hour, 5 pending and 120 requests per minute per
dataset, 4,000 characters per string. Streaming: 5 requests per second, 15 KB. Add rows has no request id: a retry may duplicate rows.

## Webhook URL
None: no triggers.

## Needs from the kernel
- Per-tenant token_url: `auth.token_url` cannot be templated (oauth.go), so the fixed `organizations` endpoint is used and a single-tenant registration will not work. Also client-credentials grant (experimental.client_credentials).
- The streaming push URL shape is from community posts, not Microsoft's page: confirm on a real tenant.

## Sources
- https://learn.microsoft.com/en-us/rest/api/power-bi/push-datasets (post-dataset, post-rows, delete-rows, and the in-group variants)
- https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/get-datasets and get-datasets-in-group
- https://learn.microsoft.com/en-us/power-bi/developer/embedded/push-datasets-limitations
- https://learn.microsoft.com/en-us/power-bi/connect-data/service-real-time-streaming
