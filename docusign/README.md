# DocuSign (eSignature)

Send a document for signature, check the envelope status, download the result, and get DocuSign Connect notifications.

## Covers
- Trigger `envelope_event`: every Connect event on one URL (`kind` is the event name). Flags `signed` (envelope-completed,
  all signers done), `declined` (also set by `recipient-declined`: one signer declining marks the whole envelope declined), `voided`; `envelope_ref` and `event_ref` are the idempotency references.
- Actions `create_envelope` (one PDF, one signer, sign-here box at an anchor text such as `/sig1/`), `get_envelope`,
  `download_document`.
- No `expired` flag: DocuSign's public status list (completed, created, declined, delivered, sent, signed, voided) and
  event list have no expiry state or event, so it is not invented. `get_envelope` returns `expires_at`.

## Setup for the owner
1. DocuSign Admin > Apps and Keys: add an app, copy the integration key and secret key, add the redirect URL Rangka shows.
2. Approve access once (scope `signature`) so Rangka gets the access and refresh tokens. Copy the API account ID, and the
   host of the base URI from `/oauth/userinfo` (`demo.docusign.net`, `www.docusign.net`, `na2.docusign.net` ...) into
   "Server akun". The sandbox signs in at account-d.docusign.com; the connector's `token_url` is the production
   account.docusign.com (a sandbox account needs the demo token URL).
3. Connect: Settings > Connect > Add configuration > Custom. URL to call:
   `/hooks/<org>/docusign/envelope_event`. Data format JSON (SIM), include envelope data, events envelope-sent,
   envelope-completed, envelope-declined, envelope-voided. Turn on HMAC, generate a key, paste it in
   "Kunci HMAC Connect". The kernel checks `X-DocuSign-Signature-1` (HMAC-SHA256 of the raw body, base64).

## Needs from the kernel
- `download_document` returns a PDF byte stream (or ZIP), not JSON; no output is mapped until the kernel can store a
  binary answer as a file. A second HMAC key (`X-DocuSign-Signature-2`, key rotation) is not checked: use one key.
- The sandbox token URL differs from production; `auth.token_url` is a fixed text.

## UU PDP
Signer names, e-mail addresses and the signed documents are personal data (UU 27/2022). DocuSign processes them abroad:
get the signer's consent, state the cross-border transfer, send only what the signature needs, keep the signed PDF only
as long as the contract needs it, and do not copy signer data into flow logs.

## Sources
- https://github.com/docusign/OpenAPI-Specifications (esignature.rest.swagger-v2.1.json: signer, signHere, document, envelopeDefinition)
- https://developers.docusign.com/docs/esign-rest-api/reference/envelopes/envelopes/create/
- https://developers.docusign.com/docs/esign-rest-api/reference/envelopes/envelopes/get/
- https://developers.docusign.com/docs/esign-rest-api/reference/envelopes/envelopedocuments/get/
- https://developers.docusign.com/platform/webhooks/connect/
- https://developers.docusign.com/platform/webhooks/connect/validate/
- https://developers.docusign.com/platform/webhooks/connect/json-sim-event-model/
- https://developers.docusign.com/platform/auth/authcode/
