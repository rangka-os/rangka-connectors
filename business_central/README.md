# business_central: Microsoft Dynamics 365 Business Central (API v2.0)

Status: **Spec**, checked against synthetic fixtures only (no BC tenant yet). Category finance, icon `building-line`. Rangka is the outlet/POS layer feeding head-office books.

## What it covers

| | Name | BC call (`.../v2.0/<tenant>/<environment>/api/v2.0/companies(<id>)/...`) |
| --- | --- | --- |
| Action | `list_companies` | `GET /companies` |
| Action | `list_customers`, `list_items`, `list_vendors`, `list_sales_invoices {filter, top}` | `GET` with `$filter`, `$top` |
| Action | `create_customer`, `create_item`, `create_vendor` | `POST` 201 |
| Action | `create_sales_invoice {customer_number, external_document_number, lines}` | `POST /salesInvoices` deep insert, **Draft** |
| Action | `get_sales_invoice {invoice_id}` | `GET /salesInvoices(<id>)`, read `status` |
| Action | `post_sales_invoice {invoice_id}` | `POST /salesInvoices(<id>)/Microsoft.NAV.post`, 204 |
| Action | `create_purchase_invoice` | `POST /purchaseInvoices`, **Draft** |
| Action | `list_journals`, `create_journal_line`, `post_journal` | `journals(<id>)/journalLines`, `Microsoft.NAV.post` 204 |
| Trigger | `customer_changed`, `item_changed`, `sales_invoice_changed` (poll 5m, `lastModifiedDateTime ge <cursor>`) | list actions |

Money: BC amounts are decimals in the company/document currency; all emitted as `*_raw`, never converted.

**Posting.** Creating a sales invoice or journal line does not post anything. A 204 from `post_*` means BC accepted the request only. After `post_sales_invoice`, call `get_sales_invoice`: status `Open` or `Paid` means posted; `Draft` and `In Review` mean not posted; `Canceled` and `Corrective` need a separate check (do not read them as posted). `post_journal` has no read-back here: say "accepted by BC" only. Idempotency: BC has none, so list with `$filter` on `externalDocumentNumber` / `number` before retrying a create.

## Setup for the owner

Requires the rangka-os release carrying contract 0084 (OAuth2 grants). The connector uses app-only access (client credentials);
the earlier delegated route with a pasted refresh token is no longer offered (a connector holds one grant).

1. Entra admin center: register an app (single tenant is fine now: the tenant id is in the token URL). Create a client secret.
2. API permissions: Dynamics 365 Business Central > **Application** permissions `API.ReadWrite.All` (and `Automation.ReadWrite.All` if you use
   automation APIs); grant admin consent.
3. In Business Central, open **Microsoft Entra Applications**, add the app's client id, set it enabled, and give it the permission sets that
   let it create and post the documents.
4. Fill `tenant` (domain or tenant id: letters, digits, `.`, `-`, `_` only), `environment` (`production`), `client_id`, `client_secret`; leave
   `access_token` and `expires_at` empty (the kernel posts `grant_type=client_credentials` with scope
   `https://api.businesscentral.dynamics.com/.default` and renews the token). Run `list_companies` and copy the `id` into `company_id`.

## Notes

- The app-only token is bound to one resource (`https://api.businesscentral.dynamics.com/.default`): it cannot be used for Dataverse (`dynamics_365`) and the reverse. Make one per connector.
- First poll of a table larger than 50 pages x page size is cut at MaxPollPages, the cursor does not move and the same window is re-read forever. Pass an initial filter (for example a `lastModifiedDateTime ge` start date) in the first poll or seed the cursor.
- A row with null `lastModifiedDateTime` stalls the cursor (the max is taken over non-null strings only in practice, so check the data).
- `create_sales_invoice` and `create_purchase_invoice` retry only on 429: with no idempotency key a timeout retry could duplicate a Draft.

## Webhook URL

None supported (see below). Polling is the supported route.

## Needs from the kernel

- **Webhook subscriptions** (`POST /subscriptions`, expire after 3 days, renew by PATCH): BC calls the `notificationUrl` with `validationToken` in the query and wants it echoed in the body with 200, on create and every renewal (the docs do not state the HTTP method); `clientState`, the shared secret, is inside the JSON body. The kernel answers challenges only on GET and cannot compare a body value, so no webhook trigger. Needs a POST handshake and a body-value verify.
- No deletion events from polling.

## Sources

- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/endpoints-apis-for-dynamics
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/dynamics-subscriptions
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/resources/dynamics_salesinvoice
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/resources/dynamics_journal
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/administration/automation-apis-using-s2s-authentication
- https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/administration/operational-limits-online
