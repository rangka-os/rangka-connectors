# Power BI

Pushes business data into Power BI push datasets: create a dataset, add rows (max 10,000 per request), clear a table, list
datasets, each for My workspace or a given workspace (`*_in_group`). `stream_rows` pushes to a streaming dataset by its push URL.
Microsoft will stop creating new real-time semantic models after 31 Oct 2027 (existing ones keep working).

Actions: `list_datasets`, `list_datasets_in_group`, `create_push_dataset`, `create_push_dataset_in_group`, `add_rows`,
`add_rows_in_group`, `clear_rows`, `clear_rows_in_group`, `stream_rows`.

## Auth setup (owner)
Requires the rangka-os release carrying contract 0084 (OAuth2 grants). The connector uses app-only access (a service principal, client
credentials); the earlier delegated route with a pasted refresh token (and My workspace) is no longer offered, because a connector holds one grant.
1. Entra admin center > App registrations > New registration (single tenant is fine: the tenant is in the token URL), add a client secret.
   Do **not** add API permissions for Power BI to the app: Microsoft says a service principal needs none and extra ones can break it.
2. Power BI admin portal > Tenant settings > Developer settings: enable **Allow service principals to use Power BI APIs** (for a security group
   that holds the app). Add the app (its service principal) to each workspace as a **Member** or **Admin**.
3. Fill `tenant` (domain or tenant id), `client_id`, `client_secret`; leave `access_token` and `expires_at` empty: the kernel posts
   `grant_type=client_credentials` with scope `https://analysis.windows.net/powerbi/api/.default` and renews the token itself.
   **My workspace is not supported for a service principal**: use the `*_in_group` actions with a workspace `group_id`; `list_datasets`,
   `create_push_dataset`, `add_rows` and `clear_rows` (no workspace) fail under app-only access.
4. Streaming dataset (optional, UNVERIFIED: the URL shape is from community posts and `stream_rows` is untested): in the Power BI service create a streaming dataset (API). From its push URL
   `https://api.powerbi.com/beta/<tenant>/datasets/<dataset>/rows?key=<key>` fill `stream_tenant_id`, `stream_dataset_id`, `stream_key`.
   One streaming dataset per connection; the key goes in the query (warning kept on purpose).

Limits (push): 75 tables/columns, 10,000 rows per request, 1,000,000 rows per hour, 5 pending and 120 requests per minute per
dataset, 4,000 characters per string. Streaming: 5 requests per second, 15 KB. Add rows has no request id: a retry may duplicate rows.

## Webhook URL
None: no triggers.

## Needs from the kernel
- The scope value `https://analysis.windows.net/powerbi/api/.default` comes from community and vendor guides, not a Microsoft page: confirm on a real tenant.
- The streaming push URL shape is from community posts, not Microsoft's page: confirm on a real tenant.

## Sources
- https://learn.microsoft.com/en-us/rest/api/power-bi/push-datasets (post-dataset, post-rows, delete-rows, and the in-group variants)
- https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/get-datasets and get-datasets-in-group
- https://learn.microsoft.com/en-us/power-bi/developer/embedded/push-datasets-limitations
- https://learn.microsoft.com/en-us/power-bi/connect-data/service-real-time-streaming
