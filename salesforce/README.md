# salesforce: Salesforce

**BLOCKED until the kernel supports a per-org host.** Every Salesforce org has its own host (`<my-domain>.my.salesforce.com`,
the `instance_url` of the token answer) and the kernel refuses to send a token to a host it cannot match against `hosts:`. The
connector declares no `hosts:` and takes the host from the auth field `instance_host`; none of its actions work until `hosts:`
accepts a wildcard or an auth-derived host. Status: **Spec**, checked only against synthetic fixtures.

The developer.salesforce.com pages answered HTTP 403 to the research tool, so paths and answer shapes come from search-indexed
doc pages and the stable REST API; confirm in a Developer Edition org.

## What it covers

| | Name | Salesforce API |
| --- | --- | --- |
| Trigger (poll, 5m) | `lead_modified`, `contact_modified`, `opportunity_modified` | SOQL `WHERE SystemModstamp > <cursor> ORDER BY SystemModstamp ASC LIMIT 200` |
| Action | `upsert_record {sobject, external_id_field, external_id, fields, change_ref}` | `PATCH /services/data/{v}/sobjects/{sObject}/{externalIdField}/{value}` (201 created with `{id, success}`, 204 updated) |
| Action | `soql_query {soql}` | `GET /services/data/{v}/query?q=`; outputs `locator` (last path segment of `nextRecordsUrl`, for example `01gD0000002HU6KIAW-2000`; null when `done`) |
| Action | `soql_query_more {locator}` | `GET /services/data/{v}/query/{locator}` (same `{v}` as the connector's API version); outputs the next `locator` |
| Action | `get_record {sobject, record_id}` | `GET /services/data/{v}/sobjects/{sObject}/{id}` |

`upsert_record` outputs `created` true on a 201 and false on a 204 (empty body, so `salesforce_id` is null; the id is the one you sent). The kernel path-escapes placeholders, so a whole `nextRecordsUrl` cannot be passed on: the locator is cut from it by removing the `/services/data/vNN.0/query/` prefix for v55.0 to v70.0 (output expressions cannot read the connector's API version); for another version the full path comes back in `locator` and `soql_query_more` fails.

Outbound Messages (SOAP/XML) are experimental, and so is the sObject Collections upsert (200 records per call).

## Setup for the owner (once unblocked)

1. Setup > App Manager > New Connected App, OAuth scopes `api` and `refresh_token`. Note consumer key (and secret).
2. Get an access token and refresh token with your own consent flow (the kernel does not run it). Paste both.
3. `instance_host`: the `instance_url` without `https://`. `api_version`: for example `v62.0`.
4. For upsert, add a custom field marked External ID (for example `Rangka_Code__c`) on Lead, Contact and Opportunity.

## Mapping to the pipeline module

| Salesforce | Rangka |
| --- | --- |
| Lead `FirstName` + `LastName`, `Company`, `Phone`, `Email`, `City` | `lead.lead_name`, `company_name`, `phone`, `email`, `city` |
| Lead `LeadSource` | `lead.source` |
| Lead `Status`, `IsConverted` | `lead.status` (Working to `contacted`, Qualified or `IsConverted` to `qualified`, Unqualified to `lost`, Open to `new`) |
| `OwnerId` | `lead.owner`, `deal.owner` (map ids to users) |
| Contact, Account | `customer` |
| Opportunity `Name`, `Amount` | `deal.deal_name`, `deal.value` |
| Opportunity `StageName`, `IsClosed`, `IsWon` | `deal.stage` (`IsClosed` and `IsWon` to `won`, `IsClosed` only to `lost`) |
| Opportunity `CloseDate` | `deal.expected_close` |
| Opportunity `Probability` | not written: `deal.probability` is computed from the stage in Rangka; map `StageName` to `deal.stage` instead and treat the vendor value as informational |
| Task, Event | `activity`: not covered |

Ready-made mapping file (contract 0081): `rangka-apps/modules/pipeline/mappings/salesforce_lead.rk` (trigger `lead_modified`, keyed on `phone`). Opportunities are not mapped yet: `deal.customer` is required and a mapping cannot resolve a link.

## Needs from the kernel

- A wildcard or auth-derived host (`*.my.salesforce.com`) so the token may be sent to the org host.
- A per-org `token_url` (`login.salesforce.com`, `test.salesforce.com` for sandboxes, a My Domain) and storing `instance_url`.
- Outbound Messages: XML request bodies, an XML SOAP Ack answer, and a check of a value inside the body.

## Sources

- https://developer.salesforce.com/docs/platform/api-rest/guide/resources-sobject-upsert-patch.html
- https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_res/resources_composite_sobjects_collections_upsert.htm
- https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/dome_query.htm
- https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api/resources_query_more_results.htm
- https://developer.salesforce.com/docs/atlas.en-us.188.0.api_rest.meta/api_rest/intro_understanding_refresh_token_oauth.htm
