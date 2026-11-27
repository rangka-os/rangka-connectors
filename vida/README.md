# VIDA

Digital signature, e-Meterai and e-KYC through VIDA. Category `other`. Four VIDA products, each with its own host:
the VSP OpenAPI (envelopes), Indonesia Verification (KYC), the standalone e-Meterai API, and the Sign Inline / POA
webhook.

## What it covers

| Action | Product | Does |
|---|---|---|
| `start_signature`, `get_status`, `download_signed` | VSP OpenAPI | Start an envelope, read status (`signed` = COMPLETED, `declined` = DECLINED), download the signed PDF |
| `vsp_emeterai_quota`, `vsp_emeterai_doc_types` | VSP OpenAPI | Quota (`data.available_quota`) and document types, `/core/external-api/rest/v1/emeterai/...` |
| `verify_identity` | Indonesia Verification (Sync API) | NIK + selfie + name + birth date + mobile + consent; `verified` = `data.certificateIssued == 200` |
| `get_kyc_status` | Indonesia Verification | Status by `eventId`: verified (200), in progress (440), failed (444, 443) |
| `emeterai_quota`, `emeterai_doc_types`, `emeterai_upload`, `emeterai_status` | e-Meterai API | Standalone stamping: quota (`data.quota`), types (`/api/v1/emeterai/doctype`), upload with `refNum`, status (`stamped` on "Signing Success") |

Status: `upload_document` and `create_envelope` are multipart (declared with `request.encoding: multipart`, rangka-os contract 0083) and still sit under `experimental.actions`: the precise remaining blocker is the OAuth2 `client_credentials` token (`experimental.token`; the 0.5 oauth2 type refreshes with a refresh token only), so no VIDA call runs without a pasted token. Two smaller points: the PDF must already be an attachment (`upload_document.file` is `type: file`), and VIDA does not say how `document_ids` (an array) is encoded, so `create_envelope` repeats the part (`arrays: repeat`), to confirm with VIDA. The other actions run (given a token), but `start_signature`, `get_status` and `download_signed` need an envelope id made
in the VIDA Sign dashboard until those two run.

The standalone e-Meterai API and the VSP e-Meterai calls are different products with different paths and answers
(`data.quota` vs `data.available_quota`); both are kept as documented. The Async KYC API (same request, answers only
`eventId`) and Verification Data were not written: use `verify_identity` and `get_kyc_status`.

## Webhook: one trigger, `event`

Register `/hooks/<org>/vida/event` as the receiving URL with VIDA's Solution Architect team (VIDA enables webhooks per
account). Choose Basic Auth and give VIDA a user:password; put the full header value `Basic <base64 user:password>` in
the auth field `webhook_authorization`. The kernel compares the `Authorization` header of every call with it (a shared
secret, so `signed` and `failed` may be set, rule 11). The trigger emits the documented Sign Inline / POA payload
(`code` 0 created, 1 certificate generated, 2 signing complete, 3 failed; `signedDocs`, `eventId`, `errorCode`,
`failureReason`) with nullable fields and `kind` (`sign_inline` or `other`). `verified` is always false here: the
Indonesia Verification webhook page gives no payload, so a flow reads the KYC outcome from `get_kyc_status`. Envelope
signing (VSP OpenAPI) is polled with `get_status`. OAuth2 client credentials for the webhook is not supported
(`experimental.webhook_oauth2`).

## Setup (owner)

1. Ask VIDA for a workspace, VSP OpenAPI, KYC and (optionally) e-Meterai access. VIDA gives the host names; the docs
   show only sandbox `services-sandbox.vida.id` (KYC) and `qa-sso.vida.id` (token).
2. In the VIDA Sign dashboard create a client: Client ID and Client secret.
3. Fill the auth fields: `environment_url` (VSP host), `sso_host`, `kyc_host`, `emeterai_host`, `client_id`,
   `client_secret`, `creator_email` (a workspace member), `webhook_authorization`.

## Needs from the kernel

- `experimental.token` and `token_sso`: OAuth2 `client_credentials` (the 0.5 oauth2 type refreshes with a refresh token
  only); tokens live 5 minutes in production.
- Multipart request bodies are covered by contract 0083 (`upload_document`, `create_envelope` declare them); the blocker for both is the token above. Rendering a print format into a PDF attachment inside a flow is a separate follow-up.
- Binary answer of `download_signed` (PDF/ZIP) stored as an attachment.
- A non-2xx documented answer (HTTP 440 in progress from `get_kyc_status`) read as an answer, not an error.
- Webhook OAuth2 client credentials.

## Sample (upload_document, create_envelope)

Answers from the VIDA pages, synthetic ids; not checked by the fixture checker because the actions are experimental.

`upload_document` -> `{"success": true, "data": {"id": "11111111-0000-0000-0000-000000000001"}}` (output `document_id`
= `data.id`).
`create_envelope` -> `{"success": true, "data": {"id": "22222222-0000-0000-0000-000000000002"}}` (output `envelope_id`
= `data.id`).

## UU PDP (personal data)

NIK, selfie, full name, birth date and mobile number are personal data (the selfie is biometric). The KYC call
requires the consent object: `consent_given` must be true and `consented_at` is when the person agreed, so collect
informed consent for this purpose first. Send only what VIDA needs, do not store the selfie or NIK after the call
(keep the `eventId` and the result), keep results only as long as the purpose requires, and delete envelopes you no
longer need. Signer names and emails are personal data as well. Fixtures use synthetic data only (contoh.test, no NIK).

## Sources

- https://docs.vida.id/identity-stack/llms.txt
- https://docs.vida.id/identity-stack/sign/digital-signature/vsp-openapi/api-reference (and sub-pages)
- https://docs.vida.id/identity-stack/verify/indonesia-verification/integration/api/api-reference/sync-api.md
- .../api-reference/async-api.md, .../verification-status.md, .../integration/webhook.md
- https://docs.vida.id/identity-stack/sign/e-meterai-stamp/api-integration/e-meterai-api/api-reference.md
- https://docs.vida.id/identity-stack/sign/other-services/sign-inline-api/webhook-notification.md
- https://docs.vida.id/identity-stack/sign/digital-signature/poa-sign-inline-api/api-reference/webhook-notification.md
