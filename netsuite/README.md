# netsuite: Oracle NetSuite (REST Web Services)

**The per-account host is supported; the NetSuite credential is not fully solved: OAuth 1.0a HMAC (Token-Based Auth) and the OAuth 2.0 JWT assertion (PS256/ES256) are not expressible, and the refresh of an authorization-code token is unconfirmed.** `hosts:` carries the pattern `<account_id>.suitetalk.api.netsuite.com`, so the token goes only to the account entered in `account_id`. **Requires the rangka-os release carrying contract 0082** (per-account hosts).

Status: **Spec**, partly blocked on auth. Four actions are declared and one has a fixture; they run with an owner-pasted access token (valid 1 hour) once the release is in. Category finance, icon `building-4-line`. Use case: Rangka is the outlet/POS layer feeding the head-office books.

## What it covers

| | Name | Call (`https://<account_id>.suitetalk.api.netsuite.com/services/rest/...`) |
| --- | --- | --- |
| Action | `suiteql_query {query, limit, offset}` | `POST query/v1/suiteql`, `Prefer: transient`, body `{"q": ...}` |
| Action | `upsert_customer {external_id, company_name, ...}` | `PUT record/v1/customer/eid:<id>` |
| Action | `upsert_journal_entry {external_id, subsidiary, tran_date, lines}` | `PUT record/v1/journalentry/eid:<id>` (the daily sales summary; lines balanced) |
| Action | `upsert_invoice {external_id, customer, lines}` | `PUT record/v1/invoice/eid:<id>` |

Reading items, business partners and the chart of accounts is `suiteql_query` (`SELECT id, acctnumber, accountsearchdisplayname FROM account`). POST create answers `204` with the new internal id in `Location` (documented); the answer to a PUT upsert is UNVERIFIED (confirm status and body): upserts by external id are idempotent, so the outlet's own reference is the key; read the record back with `suiteql_query ... WHERE externalid = '<id>'`. REST has no bulk create. The `eid:` upsert form and the invoice/customer field names come from Oracle's create-record page and a search summary; I could not read the "Using External IDs" and "Using the Upsert Operation" pages: confirm in the REST API Browser of your account. Tax fields are not supported in REST journal entries.

## Needs from the kernel (what remains blocked)

- **Auth.** Token-Based Authentication is OAuth 1.0a with a per-request HMAC-SHA256 signature (nonce, timestamp, sorted parameters): not expressible. OAuth 2.0 client credentials needs a JWT assertion signed with PS256/ES256 (asymmetric) sent as a form body: not expressible. OAuth 2.0 authorization code (owner consents once, pastes a refresh token) is the only fit for the kernel's `oauth2`. Its token URL contains the account id and is written as a pattern on the declared host (`auth.token_url`), but Oracle documents Basic client authentication at that endpoint and form-encoded requests, so the refresh is unconfirmed on a live account. The access token lives 1 hour.
- Form-encoded token requests (the NetSuite token endpoint takes `application/x-www-form-urlencoded`).

## Setup for the owner

Integration record (Setup > Integration > Manage Integrations) with OAuth 2.0 enabled and scope REST Web Services; for the authorization code grant, consent once and keep the refresh token. Fill `account_id` first: the account id in lower case with `_` written as `-` (`1234567`, or `1234567-sb1` for a sandbox; the lower case and `_` to `-` mapping of a sandbox id such as `1234567_SB1` follows the usual NetSuite host convention and is unconfirmed, Oracle's pages cited here do not state it, so check the host in your account's REST service URL), without `.suitetalk.api.netsuite.com`. A key cannot be saved before it is set. Changing `account_id` later deletes the stored keys (they belong to the account they were entered for), so enter them again. Keys are saved for the account shown in the form.

## Sources

- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/chapter_1540809676.html (authentication for REST)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_157780312610.html (OAuth 2.0 for REST)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_0602033701.html (base URL, token URL, scope `rest_webservices`)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_162755359851.html (client credentials token request)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_1545141395.html (create a record)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_0223040947.html and .../section_159886587653.html (journal entry)
- https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_157909186990.html (SuiteQL over REST)
