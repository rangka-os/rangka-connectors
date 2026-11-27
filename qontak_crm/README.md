# qontak_crm: Mekari Qontak CRM

**CANNOT AUTHENTICATE until the kernel signs Mekari's HMAC header.** Status: **Spec**, no Qontak account used, synthetic fixtures trimmed from the Postman sample answers. Separate from `qontak/` (the WhatsApp and omnichannel API).

## Environment

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api.mekari.io`; production uses `api.mekari.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## What exists

The Qontak CRM Open API is documented publicly in a Postman collection ("Qontak CRM OpenAPI - MAG", 
https://documenter.getpostman.com/view/22728681/2sAXxV6A5V). Access needs HMAC credentials from the Mekari Developer
Center (company owner only; ask your Mekari representative or Support Center to enable it). Base URL
`https://api.mekari.com/qontak/crm` (production) or `https://api.mekari.io/qontak/crm` (staging).

## What it covers

| | Name | Qontak API |
| --- | --- | --- |
| Action | `list_contacts`, `create_contact {fields, change_ref}`, `update_contact {contact_id, fields, change_ref}` | `GET/POST /contacts`, `PUT /contacts/{id}` |
| Action | `list_deals`, `get_deal`, `create_deal`, `update_deal` | `GET/POST /deals`, `GET/PUT /deals/{id}` |
| Action | `list_pipelines`, `list_stages {pipeline_id}` | `GET /pipelines`, `GET /pipelines/{id}/stages` |
| Action | `list_tasks`, `create_task` | `GET/POST /tasks` |
| Trigger | none | deals have no modified-since filter, contacts only `created_after` by day |

Answers are `{meta, response, page, total_page}`. In `output:` the top-level `response` key replaces the whole-answer binding,
so `response` is the inner object or list (the checker mirrors this). Outputs: `list_*` give the list plus `status` and
(`list_contacts`, `list_deals`, `list_tasks`) `page` and `total_page`; `create_*` give `contact_id` / `deal_id` / `task_id`;
`get_deal` gives `deal_id`, `deal_name`, `stage_id`, `stage_name`, `size`, `closed_date`, `lost_reason`, `updated_at`; updates give
`status` only (their answer has just `meta`).
Every request also needs the header `X-Crm-User-Sso-Id` (the `sso_id` auth field).

## Mapping to the pipeline module

| Qontak | Rangka |
| --- | --- |
| contact `first_name` + `last_name`, `telephone`, `email`, `city` | `lead.lead_name`, `phone`, `email`, `city`; `customer` once converted |
| contact `crm_source_name` | `lead.source` |
| contact `crm_status_name` | `lead.status` (map the account's statuses in the flow) |
| deal `name`, `size` (text amount), `closed_date` | `deal.deal_name`, `deal.value`, `deal.expected_close` |
| deal `crm_stage_name` / `crm_stage_id` | `deal.stage` (map per pipeline; use `list_stages`) |
| deal `crm_lost_reason_name` | `deal.lost_reason` |
| deal `crm_lead_ids`, `crm_company_id` | `deal.contact_person`, `deal.customer` |
| task `name`, `due_date`, `detail`, `crm_task_status_id` | `activity.subject`, `due_date`, `notes`, `done` |

## Needs from the kernel

- Mekari HMAC facts (same in `jurnal` and `mekari_sign`): (a) no RFC 7231 date placeholder and no way to put the signature inside
  the composed `hmac ...` value, so signing stays experimental; (b) `Digest: SHA-256={request.digest}` IS expressible through
  `auth.sign.headers` (Mekari's general HMAC page requires it on POST/PUT/PATCH/DELETE; Qontak's Postman script sends none, so
  which the server enforces is unconfirmed); (c) signed request line: Mekari's general HMAC page signs path plus query, Qontak's
  Postman script signs the path only, `{request.target}` excludes the query: here the Postman script is copied, confirm with a
  sandbox, and `list_*` calls would need `{request.target_query}` if the general page wins; (d) OAuth2: the public Qontak CRM
  collection documents HMAC only, OAuth2 for Qontak CRM was not checked.
- Mekari HMAC: `Authorization: hmac username="<id>", algorithm="hmac-sha256", headers="date request-line", signature="<s>"` with
  `s = base64(HMAC-SHA256(secret, "date: <Date>\n<METHOD> <path> HTTP/1.1"))` and a matching RFC 7231 `Date` header. Needed: an RFC
  7231 date placeholder shared by the header and the signed line, and a signature placeholder inside a templated header value
  (`auth.sign.prefix` only goes before). Written under `experimental.sign`.
- Webhooks (for example `qontak.crm.deal.create`) are documented at developers.mekari.com but the payload and signature sections
  were not readable, so no trigger is declared.

## Sources

- https://documenter.getpostman.com/view/22728681/2sAXxV6A5V (JSON: https://documenter.gw.postman.com/api/collections/22728681/2sAXxV6A5V)
- https://developers.mekari.com/docs/kb/webhooks/qontak/qontak-crm-deal-create
