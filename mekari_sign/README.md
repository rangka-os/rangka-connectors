# Mekari Sign

e-Signature, e-Meterai and e-KYC invitation through the Mekari eSign Open API v1 (HMAC flavour). Category `other`.

## What it covers

| Action | Does |
|---|---|
| `request_sign` | Upload a PDF (base64, from a Rangka print format) and request signatures from signers |
| `stamp_emeterai` | Stamp an e-Meterai on a PDF |
| `get_document` | Document status; `signed`, `declined`, `voided`, `stamped` from Mekari's own answer |
| `download_document` | Download the signed PDF |
| `void_document`, `resend_document` | Cancel a signing, resend invitations |
| `ekyc_invite` | Invite a person to do e-KYC on Mekari's page |

Triggers (a separate callback URL per kind, rule 12, because Mekari takes `callback_url` per request):
- `document_event` : register `/hooks/<org>/mekari_sign/document_event` as `callback_url` of `request_sign` and
  `stamp_emeterai`. Mekari's callback has no signature, so (rule 11) the trigger re-reads the document with
  `get_document` and takes `signed`, `declined`, `voided`, `stamped` from that answer.
- `kyc_event` : register `/hooks/<org>/mekari_sign/kyc_event` as `callback_url` of `ekyc_invite`. The success value of
  the KYC `status` is not in Mekari's collection (only `not_started` and `verifying`), so `verified` is constant false
  and the raw `status` and `tilaka_status` are emitted. Flows decide from the raw status once Mekari names the value.
There is no `expired` status in the documents read.

## Setup (owner)

1. Create HMAC credentials (client id + secret) in the Mekari Developer Center (`sandbox-developers.mekari.com` for
   test, `developers.mekari.com` for production). A Mekari Sign plan with API access is needed.
2. Fill `client_id`, `client_secret`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-api.mekari.com`; production uses `api.mekari.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

`experimental.sign`: Mekari's HMAC header is `Authorization: hmac username="<id>", algorithm="hmac-sha256",
headers="date request-line", signature="<base64>"` with an RFC 7231 `Date` header and, on bodies, a `Digest:
SHA-256=<base64>` header. Mekari HMAC facts, the same in `qontak_crm` and `jurnal`:
(a) the kernel has no RFC 7231 date placeholder and cannot put the signature inside the composed `hmac username=..., algorithm=...,
headers=..., signature=...` value, so signing stays experimental;
(b) `Digest: SHA-256={request.digest}` IS expressible through `auth.sign.headers` (it would also be sent on bodyless calls);
(c) the signed request line: Mekari's general HMAC page signs path plus query, and the kernel's `{request.target}` excludes the
query, so a query-carrying call would need a `{request.target_query}`; this product follows the general page;
(d) OAuth2: the Postman collection documents both an HMAC flavour (`/v2/esign-hmac/v1`, written here) and an OAuth2 authorization-code
flavour (`/v2/esign/v1`, not written). `experimental.verify`: the callback URL may carry a
self-chosen `?validation_key=` (the Postman samples do); the kernel would compare it. Binary answer of
`download_document` (PDF) stored as an attachment.

## UU PDP (personal data)

Signer names, emails and phone numbers go to Mekari: get consent, keep them only as long as the agreement needs. e-KYC
(NIK, face) runs on Mekari's own page, so Rangka never handles them; ask consent before `ekyc_invite`. Fixtures use
contoh.test addresses only.

## Sources

- https://documenter.getpostman.com/view/21582074/2s93K1oecc (Mekari eSign Open API v1 - Public; the collection JSON is
  at https://documenter.gw.postman.com/api/collections/21582074/2s93K1oecc)
- https://developers.mekari.com/docs/kb/hmac-authentication (maintenance page on 26-27 Nov 2026; read from the
  web.archive.org snapshot of 22 Apr 2026) and https://developers.mekari.com/docs/kb/product-api (does not list Mekari Sign)
- https://mekarisign.com/en/features/esignature-api, https://mekarisign.com/en/features/emeterai-api
