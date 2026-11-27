# snowflake: Snowflake SQL API

`hosts:` carries the pattern `<account>.snowflakecomputing.com` (up to 3 labels), so the token goes only to the account entered in `account`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). The three actions can run with a programmatic access token or a pasted OAuth token once it is in; key-pair JWT stays experimental. Status: **Spec**, checked against nothing live (no Snowflake account).

## What it covers
Export Rangka data (sales, invoices, stock moves) into Snowflake for BI, and run read queries.

| | Name | Snowflake API |
| --- | --- | --- |
| Action | `run_statement {statement, bindings, request_id, async, retry, timeout}` | `POST /api/v2/statements`, 200 with the result or 202 with a `statement_handle` |
| Action | `get_statement {statement_handle, partition}` | `GET /api/v2/statements/{handle}[?partition=n]` |
| Action | `cancel_statement {statement_handle}` | `POST /api/v2/statements/{handle}/cancel` |
| No trigger | | |

**Never build SQL by joining input into the text** (SQL injection). Write `?` placeholders in `statement` and put every value in
`bindings`: `{"1": {"type": "TEXT", "value": "INV-2026-00001"}, "2": {"type": "FIXED", "value": "750000"}}` (values are strings; DATE is
epoch milliseconds, TIME/TIMESTAMP epoch nanoseconds). Bindings are not supported in multi-statement requests.

Export pattern: one `INSERT INTO sales (invoice, total_idr) VALUES (?, ?)` per row, or `MERGE` on the invoice number so a replay does
not duplicate. Money as `NUMBER(18,0)` whole rupiah, never REAL.

Idempotency: `request_id` is a UUID. After a timeout, send the same `request_id` with `retry` checked: Snowflake does not run a
statement that already succeeded. Results arrive as strings: convert with `columns` (`rowType`). Large results come in partitions:
the first is in the answer, read the others with `get_statement partition=n`.

## Setup (owner)
1. Create a service user, a role limited to the export schema, and a warehouse.
2. Programmatic access token: `ALTER USER <user> ADD PROGRAMMATIC ACCESS TOKEN <name> ROLE_RESTRICTION = '<role>' DAYS_TO_EXPIRY = 30;`
   The secret appears once in `token_secret`. Per the docs a service user needs a network policy and a role restriction by default;
   default expiry is 15 days (max 365), so renew it. Paste it as `access_token` and set `token_type` to `PROGRAMMATIC_ACCESS_TOKEN`.
   An OAuth access token also works (`token_type` `OAUTH`) but is not refreshed by the kernel.
3. Fill `account` first (a key cannot be saved before it is set): `orgname-account` with a hyphen, for example `myorg-myaccount` (Snowsight > Account details; `_` is not accepted in a host, so write `-`), or the legacy `locator.region.cloud`. No `https://`, no `.snowflakecomputing.com`. Changing `account` later deletes the stored keys (they belong to the account they were entered for), so paste the token again. Keys are saved for the account shown in the form. Then optionally `warehouse`, `database`, `schema`, `role` (case-sensitive, as in SHOW output).

Hosts on `.snowflakecomputing.cn` (Snowflake China) are not covered: the suffix is fixed to `.snowflakecomputing.com`.

## Needs from the kernel
- **Key-pair JWT** (RS256, `KEYPAIR_JWT`), the usual service-account route: an RSA signer (`experimental.key_pair_jwt`).
- OAuth token refresh: a per-account token URL is expressible now, but the connector uses a pasted token (`auth.type: token`), not `oauth2`.

## Contract 0077 (request signing): what closed, what remains

RSA signing now exists (`rsa-sha256`), which is not enough here: Snowflake key-pair authentication sends an RS256 JWT as the bearer (`KEYPAIR_JWT`). The JWT is built from claims with `base64url` encoding, which `auth.sign` does not produce (JWT assertions are a follow-up in
contract 0077), so `experimental.key_pair_jwt` stays. The per-account host block above is a separate, unchanged gap.

## Sources
- https://docs.snowflake.com/en/developer-guide/sql-api/submitting-requests
- https://docs.snowflake.com/en/developer-guide/sql-api/handling-responses
- https://docs.snowflake.com/en/developer-guide/sql-api/authenticating
- https://docs.snowflake.com/en/user-guide/programmatic-access-tokens
