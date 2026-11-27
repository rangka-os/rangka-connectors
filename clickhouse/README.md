# clickhouse: ClickHouse HTTP interface

`hosts:` carries the pattern `<service>.clickhouse.cloud` (up to 3 labels), so the password goes only to the service entered in
`service`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). Status: **Spec**, checked against nothing
live (no ClickHouse account). A ClickHouse Cloud service has its own host (`<id>.<region>.<provider>.clickhouse.cloud`, HTTPS port 8443). The port is fixed at 8443 in the connector; a self-hosted server listens on 8123 (HTTP) or 8443 (HTTPS)
by default; a self-hosted server is not covered (its domain is the owner's, which needs a separate `any_domain` variant). Table names: `insert_row` puts `table` into the SQL text, so a flow must
pass a fixed name, never user input; ClickHouse's `{t:Identifier}` query parameter could bind it, but the docs do not say
INSERT accepts it (test on a live server before switching).

## What it covers
Export Rangka data into ClickHouse for BI, and run read queries.

| | Name | ClickHouse API |
| --- | --- | --- |
| Action | `run_query {sql, p1..p6, query_id, wait_end_of_query}` | `GET https://<service>.clickhouse.cloud:8443/?query=...&default_format=JSON` (GET is read-only) |
| Action | `insert_row {table, row, dedup_token}` | `POST /?query=INSERT INTO <table> FORMAT JSONEachRow`, body is one row |
| No trigger | | |

**Never build SQL by joining input into the text** (SQL injection). Write `{name:Type}` placeholders in `sql` and pass values in
`p1..p6`, so `WHERE invoice = {p1:String} AND total > {p2:Int64}` gets `param_p1` and `param_p2`. The six slots exist because the kernel
cannot render dynamic query keys. The one unavoidable exception is the `table` of `insert_row` (an identifier cannot be a parameter):
the flow must give a fixed table name, never user input.

`insert_row` loads one row per call: the kernel JSON-marshals the body, and one JSON object is exactly one JSONEachRow line.
Multi-row batches (newline-separated objects) need a raw text body: `experimental.actions.insert_rows`. Dedup: `insert_deduplication_token`
(document name) is honoured only if the table keeps a deduplication log (ReplicatedMergeTree by default; plain MergeTree needs
`non_replicated_deduplication_window` above 0, default 0), and only within that window. Keep a unique key in the table.
64-bit integers come back as strings in JSON. Money: Int64 or Decimal, not Float. The insert answers an empty body: confirm with `run_query`.

## Setup (owner)
1. Create two users: read-only (queries) and insert-only on the export table (loading). Use their name as `username`.
2. Enter `service` first: the part before `.clickhouse.cloud`, for example `abc123.ap-southeast-1.aws` (Cloud console > Connect; no
   scheme, no port). Then paste `password`. Auth is sent as `X-ClickHouse-User` / `X-ClickHouse-Key` headers, not
   as Basic (the kernel's basic type sends an empty password) and not in the URL (URLs are logged).
3. Changing `service` later deletes the stored keys (they belong to the service they were entered for), so enter the password
   again. Keys are saved for the service shown in the form.

The control-plane API (`https://api.clickhouse.cloud/v1`: organizations, services, API keys) is a fixed host that manages services and
does not run SQL; it is not part of this connector.

Private-link hosts (`<id>.<region>.vpce.<provider>.clickhouse.cloud`, 4 labels) are not covered: the pattern takes at most 3 labels.

## Needs from the kernel
- **Self-hosted ClickHouse**: a separate variant with an `any_domain` host (`experimental.self_hosted`).
- Raw text request bodies (multi-row JSONEachRow, SQL as body) and dynamic query keys (`param_<name>`).

## Sources
- https://clickhouse.com/docs/interfaces/http
- https://clickhouse.com/docs/interfaces/formats/JSON
- https://clickhouse.com/docs/guides/developer/deduplicating-inserts-on-retries
- https://clickhouse.com/docs/cloud/manage/api/api-overview
