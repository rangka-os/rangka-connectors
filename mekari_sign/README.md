# Mekari Sign

e-Signature, e-Meterai and e-KYC invitation through the Mekari eSign Open API v1 (HMAC flavour). Category `other`.

**Requires the rangka-os release that carries contracts 0077 and 0085 (request signing, composed signatures); an older kernel cannot sign the request.**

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

## Signing

`auth.sign` (HMAC-SHA256): `Authorization: hmac username="<client id>", algorithm="hmac-sha256", headers="date request-line", signature="<base64>"`,
a `Date` header (`{request.date_rfc7231}`) and a `Digest: SHA-256=<base64>` header. The signed text is `date: <Date>` and the request
line `<METHOD> <path?query> HTTP/1.1` (`{request.target_query}`, `{request.http_version}`, which sends the call over HTTP/1.1 only).
`client_id` is a plain field, `client_secret` is secret. This product follows Mekari's general HMAC page; the Postman collection documents an OAuth2 authorization-code flavour (`/v2/esign/v1`) too, not written here.

Sandbox checks before relying on it (no Mekari account was used):
1. Digest on GET: sent on every call (`get_document`, `download_document` are GETs and carry the hash of nothing); Mekari asks for it on bodies.
   If the gateway refuses it on a GET, remove the `Digest` entry from `auth.sign.headers`.
2. Path plus query: the signed line uses `{request.target_query}` as Mekari's guide does (not compared with a Mekari Sign script).

## Needs from the kernel

`experimental.verify`: the callback URL may carry a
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
