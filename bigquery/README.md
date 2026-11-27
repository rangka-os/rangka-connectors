# Google BigQuery

Export Rangka rows to a warehouse and read them back: `insert_rows` (tabledata.insertAll), `run_query` (jobs.query), `get_query_results` (next pages). No triggers.

## Setup (owner)
1. Create the dataset and table (schema matches the row `json`). Streaming insert needs a billing account on the project.
2. OAuth client with scopes `https://www.googleapis.com/auth/bigquery.insertdata` (insert_rows) and `https://www.googleapis.com/auth/bigquery.readonly` (queries); or the broader `bigquery`. Paste the tokens and the `project_id`. Set `location` for a single-region dataset (for example `asia-southeast2`).

## Notes
- `insertId` is best-effort dedupe only (Google does not recommend relying on it): use the document name and keep a unique key in the table.
- insertAll answers 200 even when rows are rejected: a flow must check `failed` / `insert_errors`.
- Query rows come back as `{f: [{v}]}` aligned with `schema.fields`, values as strings. Use query parameters, never string-pasted user input. `request_id` makes a retried query safe.

## Needs from the kernel
- Service-account JWT bearer (RS256-signed assertion at `https://oauth2.googleapis.com/token`): `experimental.service_account`. Until then the owner pastes a user OAuth token.
- The exactly-once Storage Write API is gRPC: not expressible.

## Contract 0077 (request signing): what closed, what remains

RSA signing now exists (`rsa-sha256`), which is not enough here: the service-account flow posts an RS256 JWT assertion
(`grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer`) to the token URL and uses the answer as the bearer. That is a
token-acquisition step with `base64url` JWT encoding, listed as a follow-up in contract 0077, so `experimental.service_account` stays.

## Sources
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/tabledata/insertAll
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/query
- https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/getQueryResults
