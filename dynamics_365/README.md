# dynamics_365: Microsoft Dynamics 365 (Dataverse Web API v9.2)

**BLOCKED until the kernel supports a per-account host (see Needs from the kernel).** Status: **Spec**, checked against synthetic fixtures only (no Dataverse environment yet). Category sales, icon `building-line`. Rangka is the outlet layer: it pushes customers and leads to the head-office CRM and reads changes back.

## What it covers

| | Name | Dataverse call |
| --- | --- | --- |
| Action | `upsert_account {key_name, key_value, name, email, phone, ...}` | `PATCH /accounts(<alt key>='<value>')`, If-None-Match: null, return=representation |
| Action | `upsert_contact {key_name, key_value, first_name, last_name, parent_account_id, ...}` | `PATCH /contacts(<alt key>='<value>')` |
| Action | `create_lead {subject, last_name, company_name, lead_source_code, ...}` | `POST /leads` |
| Action | `list_accounts`, `list_contacts`, `list_leads {filter}` | `GET` with `$select`, `$filter`, `Prefer: odata.maxpagesize=500` |
| Trigger | `account_changed`, `contact_changed`, `lead_changed` (poll 5m, `modifiedon ge <cursor>`) | `GET` list actions, `@odata.nextLink` followed |

Money: `revenue` is a plain decimal in the record's currency, emitted as `revenue_raw`, never converted.
Upsert needs an **alternate key** defined on the table (Power Apps > table > Keys); key columns are not repeated in the body. Key values are text (double a single quote); numeric keys are not supported by this input. Only text-valued keys.

## Setup for the owner

1. Entra admin center > App registrations: register an app, **account type: multi-tenant** ("Accounts in any organizational directory"). This is required because the kernel refreshes tokens at the fixed endpoint `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (it cannot put your tenant id in the URL). A single-tenant app is refused there.
2. API permissions: Dynamics CRM > Delegated `user_impersonation`. Make a client secret (optional).
3. Do the authorization-code consent once with scopes `https://<org_host>/user_impersonation offline_access`, copy the `refresh_token`.
4. Fill the connector fields: `org_host` (e.g. `contoh.crm.dynamics.com`), `client_id`, `client_secret`, `refresh_token`.

Permissions (Dataverse security role of the signed-in user): Create/Write/Read on Account, Contact and Lead.

## Notes

- The refresh token is bound to one resource (`https://<org_host>/user_impersonation`); it is not interchangeable with the Business Central one.
- First poll of a table larger than 50 pages x page size (500 rows each) is cut at MaxPollPages, the cursor does not move and the same window is re-read forever. Pass an initial filter or seed the cursor.
- A row with null `modifiedon` stalls the cursor.

## Webhook URL

None. Dataverse webhooks are service-endpoint registrations (Plug-in Registration Tool) and are not covered; use the poll triggers.

## Needs from the kernel

- **Per-account host (blocks the connector).** Each environment has its own host (`<org>.crm.dynamics.com`, regions crm4, crm5 ...). `hosts:` is left out; wildcard or an auth-derived host is needed.
- **Per-tenant `token_url`.** `auth.token_url` cannot be templated with a tenant (oauth.go), so the multi-tenant `organizations` endpoint is used and the app registration must be multi-tenant.
- Consent flow and client credentials (application user) are not run by the kernel.
- **Delta tracking.** `Prefer: odata.track-changes` returns `@odata.deltaLink` (`...&$deltatoken=...`); deletions come as `$deletedEntity`. The kernel cannot cut the `$deltatoken` out of the link nor reuse a stored link, so polling uses `modifiedon` and never sees deletions.
- Scope is not sent on refresh; Entra returns the originally granted scopes.
- `parentcustomerid_account@odata.bind` follows the documented `<lookup>_<table>` convention; confirm in `$metadata`.

## Sources

- https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/update-delete-table-rows
- https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/create-table-row
- https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/query/filter-rows
- https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/query/page-results
- https://learn.microsoft.com/en-us/power-apps/developer/data-platform/use-change-tracking-synchronize-data-external-systems
- https://learn.microsoft.com/en-us/dynamics365/developer/reference/entities/lead
