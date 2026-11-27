# zoho_crm: Zoho CRM

Status: **Spec** (no Zoho account used; checked against synthetic fixtures). Category `sales`. API v8.

**Limitation: the token refresh works for the US data center only** (`accounts.zoho.com`). See "Needs from the kernel".

## What it covers

| | Name | Zoho API |
| --- | --- | --- |
| Trigger (poll, 5m) | `lead_modified`, `contact_modified`, `deal_modified` | `POST /crm/v8/coql`, `where Modified_Time > '<cursor>' order by Modified_Time asc limit 200` |
| Action | `upsert_records {module, records, duplicate_check_fields, trigger, change_ref}` | `POST /crm/v8/{module}/upsert`, up to 100 records |
| Action | `coql_query {select_query}` | `POST /crm/v8/coql` |
| Action | `get_record {module, record_id}` | `GET /crm/v8/{module}/{id}` |

`*_ref` is `<id>:<Modified_Time>`. Zoho answers a COQL query with no match as 204 and no body: the poll must treat that as an
empty page. Verified in the kernel: an empty body gives no events and no error and the cursor is kept. (204 itself is reported by Zoho users; the COQL page does not mention it.) Records changed in the same second as the cursor edge can be missed (strict `>`).

## Setup for the owner

1. https://api-console.zoho.com > Add Client > Self Client. Note client id and secret.
2. Generate a grant code with scope `ZohoCRM.modules.ALL,ZohoCRM.coql.READ` and exchange it for an access token and a refresh
   token (POST `https://accounts.zoho.<dc>/oauth/v2/token`). Paste client id, client secret, access token, refresh token.
3. Data center: set `api_domain` to the `api_domain` Zoho returned (`www.zohoapis.com`, `.eu`, `.in`, `.com.au`, `.jp`,
   `.com.cn`, `.ca`; the multi-DC page does not list a `.sa` data center). All of these hosts are declared in `hosts:`.
4. For upsert, add a unique custom field (for example `Rangka_Code`) to each module and send it in `duplicate_check_fields`.
5. Scopes by action: `ZohoCRM.modules.{module}.CREATE/UPDATE/READ` (or `ALL`), `ZohoCRM.coql.READ`.

## Mapping to the pipeline module

| Zoho | Rangka |
| --- | --- |
| Leads `First_Name` + `Last_Name` | `lead.lead_name` |
| Leads `Company`, `Phone`/`Mobile`, `Email`, `City` | `lead.company_name`, `phone`, `email`, `city` |
| Leads `Lead_Source` | `lead.source` (map Zoho values to whatsapp, instagram, referral, walk_in, website, marketplace) |
| Leads `Lead_Status` | `lead.status` (Contacted to `contacted`, Qualified to `qualified`, Lost Lead and Junk Lead to `lost`, others to `new`) |
| `Owner` ({id, name}) | `lead.owner`, `deal.owner` (emitted as the whole object) |
| Contacts (and Accounts) | `customer` |
| Deals `Deal_Name` | `deal.deal_name` |
| Deals `Amount` | `deal.value` |
| Deals `Stage` | `deal.stage` (Closed Won to `won`, Closed Lost to `lost`, the rest by order) |
| Deals `Probability` | not written: `deal.probability` is computed from the stage in Rangka; map `Stage` to `deal.stage` and treat this value as informational |
| Deals `Closing_Date` | `deal.expected_close` |
| Deals `Account_Name`, `Contact_Name` | `deal.customer`, `deal.contact_person` |
| Activities (Tasks, Calls, Events) | `activity`: not covered in this version |

A 207 (partial failure) on upsert is a 2xx, so the call succeeds: flows must read each record's `status` / `code` in `results`; `first_id` and `first_action` only describe the first record and hide later failures.

Outbound: `change_ref` is the Rangka code + revision (for example `DEAL-00007:2`).

Ready-made mapping file (contract 0081): `rangka-apps/modules/pipeline/mappings/zoho_lead.rk` (trigger `lead_modified`, keyed on `phone`). Deals are not mapped yet: `deal.customer` is required and a mapping cannot resolve a link.

## Notifications (webhook)

`record_changed` receives the push of `POST /crm/v8/actions/watch` (requires the rangka-os release carrying contract 0086).
Register `https://<your site>/hooks/<org>/zoho_crm/record_changed` as `notify_url` and put the same random text (up to 50
characters) in the `token` of the watch call and in the `channel_token` field. The kernel compares the body `token` with
`channel_token` in constant time; Zoho signs nothing and sends no timestamp, so this shared token is the only check. The
notification is thin (module, ids, operation): a flow reads the records. The callback content type is not documented
(JSON assumed). A channel lives one hour by default (one week at most) and must be renewed; the watch call carries the
secret token in its request body, which the kernel refuses, so enable and renew the channel outside Rangka. The polls remain
the dependable route.

## Needs from the kernel

- A per-data-center `token_url` (`accounts.zoho.eu`, `.in`, `.com.au`, `.jp`, `.com.cn`, `accounts.zohocloud.ca`): the refresh is
  fixed to `accounts.zoho.com`. Until then, an organization outside the US pastes a fresh access token every hour, and worse: a failed refresh at `accounts.zoho.com` deletes the stored access token and marks the connector `needs_auth`.
- A secret in a request body for the watch call and a scheduled renewal of the watch channel.

## To confirm in a Zoho org

Standard field API names (Leads, Contacts, Deals) are Zoho's defaults and were not fetched from the field metadata API; the
shape of `Owner` and lookup fields in a COQL answer.

## Sources

- https://www.zoho.com/crm/developer/docs/api/v8/upsert-records.html
- https://www.zoho.com/crm/developer/docs/api/v8/COQL-Overview.html
- https://www.zoho.com/crm/developer/docs/api/v8/get-records.html
- https://www.zoho.com/crm/developer/docs/api/v8/oauth-overview.html
- https://www.zoho.com/crm/developer/docs/api/v8/multi-dc.html
- https://www.zoho.com/crm/developer/docs/api/v8/notifications/enable.html
