# qontak_crm: Mekari Qontak CRM

**Requires the rangka-os release that carries contracts 0077 and 0085 (request signing, composed signatures); an older kernel cannot sign the request.** Status: **Spec**, no Qontak account used, synthetic fixtures trimmed from the Postman sample answers. Separate from `qontak/` (the WhatsApp and omnichannel API).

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

## Signing

`auth.sign` (HMAC-SHA256): `Authorization: hmac username="<client id>", algorithm="hmac-sha256", headers="date request-line", signature="<base64>"`,
a `Date` header (`{request.date_rfc7231}`) and a `Digest: SHA-256=<base64>` header. The signed text is `date: <Date>` and the request
line `<METHOD> <path?query> HTTP/1.1` (`{request.target_query}`, `{request.http_version}`, which sends the call over HTTP/1.1 only).
`client_id` is a plain field, `client_secret` is secret. The call goes out on `api.mekari.com` as in Mekari's guide.

Sandbox checks before relying on it (no Mekari account was used):
1. Path only or path plus query: the signed line uses `{request.target_query}` (Mekari's guide and its published example sign the query).
   Qontak's Postman script signs `url.getPath()` only. The two differ on the `list_*` calls only; if the gateway accepts only the
   path there, change the line in `auth.sign.lines` to `{request.target}`.
2. Digest on GET: sent on every call (the hash of nothing without a body); Mekari asks for it on POST/PUT/PATCH/DELETE only and
   Qontak's script sends none. If a GET is refused, remove the `Digest` entry from `auth.sign.headers`.
3. OAuth2 for Qontak CRM was not checked (the public collection documents HMAC only).
Every call also carries `X-Crm-User-Sso-Id` (the `sso_id` field), set in each action's headers.

## Needs from the kernel

- Webhooks (for example `qontak.crm.deal.create`) are documented at developers.mekari.com but the payload and signature sections
  were not readable, so no trigger is declared.

## Sources

- https://documenter.getpostman.com/view/22728681/2sAXxV6A5V (JSON: https://documenter.gw.postman.com/api/collections/22728681/2sAXxV6A5V)
- https://developers.mekari.com/docs/kb/webhooks/qontak/qontak-crm-deal-create
