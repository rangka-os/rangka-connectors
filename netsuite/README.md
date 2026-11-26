# netsuite: Oracle NetSuite (REST Web Services)

**BLOCKED until the kernel supports a per-account host (`<accountID>.suitetalk.api.netsuite.com`) and a NetSuite credential: OAuth 1.0a HMAC (Token-Based Auth) and the OAuth 2.0 JWT assertion (PS256/ES256) are not expressible.**

Status: **Spec, BLOCKED on host and auth.** Four actions are declared and one has a fixture; none can run until the kernel supports a per-account host and a NetSuite-compatible token route. Category finance, icon `building-4-line`. Use case: Rangka is the outlet/POS layer feeding the head-office books.

## What it covers (once unblocked)

| | Name | Call (`https://<account_host>/services/rest/...`) |
| --- | --- | --- |
| Action | `suiteql_query {query, limit, offset}` | `POST query/v1/suiteql`, `Prefer: transient`, body `{"q": ...}` |
| Action | `upsert_customer {external_id, company_name, ...}` | `PUT record/v1/customer/eid:<id>` |
| Action | `upsert_journal_entry {external_id, subsidiary, tran_date, lines}` | `PUT record/v1/journalentry/eid:<id>` (the daily sales summary; lines balanced) |
| Action | `upsert_invoice {external_id, customer, lines}` | `PUT record/v1/invoice/eid:<id>` |

Reading items, business partners and the chart of accounts is `suiteql_query` (`SELECT id, acctnumber, accountsearchdisplayname FROM account`). POST create answers `204` with the new internal id in `Location` (documented); the answer to a PUT upsert is UNVERIFIED (confirm status and body): upserts by external id are idempotent, so the outlet's own reference is the key; read the record back with `suiteql_query ... WHERE externalid = '<id>'`. REST has no bulk create. The `eid:` upsert form and the invoice/customer field names come from Oracle's create-record page and a search summary; I could not read the "Using External IDs" and "Using the Upsert Operation" pages: confirm in the REST API Browser of your account. Tax fields are not supported in REST journal entries.

## Needs from the kernel (why it is blocked)

- **Per-account host** `<accountID>.suitetalk.api.netsuite.com` (auth field `account_host`); `hosts:` is left out.
- **Auth.** Token-Based Authentication is OAuth 1.0a with a per-request HMAC-SHA256 signature (nonce, timestamp, sorted parameters): not expressible. OAuth 2.0 client credentials needs a JWT assertion signed with PS256/ES256 (asymmetric) sent as a form body to a per-account token URL: not expressible. OAuth 2.0 authorization code (owner consents once, pastes a refresh token) is the only fit for the kernel's `oauth2`, but its token URL contains the account id, `auth.token_url` is fixed, and the access token lives 1 hour, so it cannot refresh. `token_url` is therefore omitted.
- Form-encoded token requests (the NetSuite token endpoint takes `application/x-www-form-urlencoded`).

## Setup for the owner (when supported)

Integration record (Setup > Integration > Manage Integrations) with OAuth 2.0 enabled and scope REST Web Services; for the authorization code grant, consent once and keep the refresh token. Sandbox accounts have a different account id; use the host your account's NetSuite admin gives you.

## Sources

- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/chapter_1540809676.html (authentication for REST)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_157780312610.html (OAuth 2.0 for REST)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_0602033701.html (base URL, token URL, scope `rest_webservices`)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_162755359851.html (client credentials token request)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_1545141395.html (create a record)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_0223040947.html and .../section_159886587653.html (journal entry)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_157909186990.html (SuiteQL over REST)
