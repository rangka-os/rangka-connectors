# hubspot: HubSpot CRM

Status: **Spec** (no HubSpot account used; checked against synthetic fixtures). Category `sales`.

## What it covers

| | Name | HubSpot API |
| --- | --- | --- |
| Trigger (poll, 5m) | `contact_modified`, `company_modified`, `deal_modified` | `POST /crm/v3/objects/{type}/search`, filter `lastmodifieddate` (contacts) or `hs_lastmodifieddate` >= cursor in epoch ms, oldest first, 100 per poll |
| Action | `upsert_objects {object_type, records, change_ref}` | `POST /crm/v3/objects/{type}/batch/upsert`, up to 100 `{id, idProperty, properties}` |
| Action | `search_objects {object_type, query, filter_groups, properties, limit, after}` | `POST /crm/v3/objects/{type}/search` |
| Action | `get_object {object_type, object_id, id_property, properties}` | `GET /crm/v3/objects/{type}/{id}` |
| Action | `associate_objects {from_type, from_id, to_type, to_id}` | `PUT /crm/v4/objects/{from}/{id}/associations/default/{to}/{id}` |
| Action | `search_modified` | the poll action of the three triggers |

Triggers re-emit the last record of the previous poll (`>=`); the kernel drops it because every emitted value is unchanged.
`*_ref` is `<id>:<updatedAt>`, so each change is a new event.

Limit: the search sorts by the modified date only and the cursor is floored to a whole second, so if more than 100 records (the poll's `limit`) share the cursor's second the poll reads the same window again and stalls. Mitigation (a connector edit, not an owner setting): set `limit: 200` (the search maximum) in the poll body; beyond that, a flow must read the overflow with `search_objects` and `after`.

## Setup for the owner

1. HubSpot > Settings > Integrations > Private Apps > Create a private app. Scopes: `crm.objects.contacts.read/write`,
   `crm.objects.companies.read/write`, `crm.objects.deals.read/write`.
2. Copy the access token into the connector field `access_token`.
3. For upsert, make a unique property on each object (Settings > Properties > "Unique value only"), for example `rangka_code`.
   `email` works as `idProperty` for contacts but then partial upserts are refused by HubSpot: send the whole record.

## Mapping to the pipeline module (rangka-apps/modules/pipeline)

| HubSpot | Rangka |
| --- | --- |
| contact `firstname` + `lastname` | `lead.lead_name` (or `customer` once converted) |
| contact `company`, `phone`, `email`, `city` | `lead.company_name`, `phone`, `email`, `city` |
| contact `hs_analytics_source` | `lead.source` (OFFLINE and others to `referral` or `website` in the flow) |
| contact `hs_lead_status` | `lead.status`: NEW to `new`; ATTEMPTED_TO_CONTACT, CONNECTED, IN_PROGRESS to `contacted`; OPEN_DEAL to `qualified`; UNQUALIFIED, BAD_TIMING to `lost` |
| contact `hubspot_owner_id` | `lead.owner` (map owner ids to users in the flow) |
| company `name`, `domain`, `phone` | `customer` |
| deal `dealname` | `deal.deal_name` |
| deal `amount` | `deal.value` |
| deal `dealstage` | `deal.stage`: stage ids are per pipeline, map them in the flow; closedwon to `won`, closedlost to `lost` |
| deal `hs_deal_stage_probability` (0..1) | not written: `deal.probability` is computed from the stage in Rangka; map the vendor stage to `deal.stage` and treat this value as informational |
| deal `closedate` | `deal.expected_close` |
| deal `closed_lost_reason` | `deal.lost_reason` |
| contact/company associated to deal | `deal.customer`, `deal.contact_person` (use `associate_objects`) |
| activities (calls, meetings, notes) | `activity`: not covered (engagement objects not in this version) |

Outbound to HubSpot: put the Rangka code in the unique property (`rangka_code`) and use it as `idProperty`; `change_ref` is
the Rangka code + revision (for example `LEAD-00012:3`), so a later edit is not answered from the first call.

Ready-made mapping file (contract 0081): `rangka-apps/modules/pipeline/mappings/hubspot_lead.rk` (trigger `contact_modified`, keyed on `phone`). Deals are not mapped yet: `deal.customer` is required and a mapping cannot resolve a link (rangka-apps gap).

## Webhooks

No webhook trigger is declared. A private app cannot subscribe to CRM webhooks (that needs a public app or a workflow "Send a
webhook" action), and `X-HubSpot-Signature-v3` cannot be verified by the 0.5 kernel (see below). The poll triggers are the
supported route; the usual delay is up to 5 minutes.

## Needs from the kernel

- Webhook signature v3: base64 HMAC-SHA256 over `method + decoded request URI + body + X-HubSpot-Request-Timestamp`, no separator,
  URI with scheme and host, a 5 minute timestamp check. `verify.signature.lines` joins with newlines and `{request.target}` is the
  path only. Written under `experimental.webhook`.

## To confirm in a sandbox portal

- The batch upsert answer (`status`, `results[].id`, `results[].new`): the doc page shows only the request.
- The search filter value for dates in milliseconds is from the search guide; the poll relies on it.

## Sources

- https://developers.hubspot.com/docs/api/crm/contacts
- https://developers.hubspot.com/docs/api-reference/search/guide
- https://developers.hubspot.com/docs/api/crm/search
- https://developers.hubspot.com/docs/api/crm/associations
- https://developers.hubspot.com/docs/api/webhooks/validating-requests
- https://developers.hubspot.com/docs/api/overview
