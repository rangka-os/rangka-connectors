# Google BigQuery

Export Rangka rows to a warehouse and read them back: `insert_rows` (tabledata.insertAll), `run_query` (jobs.query), `get_query_results` (next pages). No triggers.

## Setup (owner)
1. Create the dataset and table (schema matches the row `json`). Streaming insert needs a billing account on the project.
2. Create a service account, give it `roles/bigquery.dataEditor` on the dataset and `roles/bigquery.jobUser` on the project, and add a JSON key
   (IAM > Service Accounts > Keys). Paste the whole key file as downloaded into `service_account_key` (the kernel reads its `client_email` and
   key id), plus `project_id`; leave `access_token` and `expires_at` empty. The kernel signs a JWT with the key, posts it to
   `https://oauth2.googleapis.com/token` (`grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer`, scope `https://www.googleapis.com/auth/bigquery`)
   and renews the token (1 hour) itself. Requires the rangka-os release carrying contract 0084. A connector holds one grant, so the user
   OAuth token route is no longer offered here. Set `location` for a single-region dataset (for example `asia-southeast2`).

## Notes
- `insertId` is best-effort dedupe only (Google does not recommend relying on it): use the document name and keep a unique key in the table.
- insertAll answers 200 even when rows are rejected: a flow must check `failed` / `insert_errors`.
- Query rows come back as `{f: [{v}]}` aligned with `schema.fields`, values as strings. Use query parameters, never string-pasted user input. `request_id` makes a retried query safe.

## Needs from the kernel
- The exactly-once Storage Write API is gRPC: not expressible.

## Contract 0077 (request signing): what closed, what remains

The service-account token (an RS256 JWT assertion posted to the token URL) is run by the kernel since contract 0084
(`auth.grant: jwt_bearer`); nothing of 0077 remains open for this connector.

## Sources
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/tabledata/insertAll
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/query
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/getQueryResults
