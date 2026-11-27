# PrivyID (KYC)

Identity verification through PrivyID. Category `people`. No e-sign actions: see "E-signature" below.

## What it covers

| Action | Does |
|---|---|
| `verify_user` | User Verification v2: NIK + name + birth date + selfie (+ KTP photo); `verified` is `userStatus == 'verified'` from Privy's answer |
| `create_session` | Digital ID: a hosted verification session (`session_url` for an iframe or WebView) |
| `exchange_code` | Digital ID: trade the single-use exchange code for the Privy-signed result JWT; `verified` is `event == 'identity.verified'` |

No trigger: Digital ID's server callback payload is not on the pages read, and its EdDSA JWT cannot be checked by the
0.5 `verify:` block (`experimental.jwt` says what the kernel would do). Flows call `exchange_code` instead.

## Setup (owner)

1. Ask PrivyID (https://privy.id/contact, helpdesk@privy.id) for an enterprise account. Privy issues the Merchant-Key,
   the Basic credentials, the Privy-Version constant (User Verification v2) and the X-API-Key (Digital ID).
2. Fill the auth fields. Hosts: staging `stg-b2b-api.privy.id` / `stg-api-digitalid.privy.id`, production
   `b2b-api.privy.id` / `api-digitalid.privy.id`. For Digital ID the web origin must be on Privy's allowlist.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `stg-b2b-api.privy.id`, `stg-api-digitalid.privy.id`; production uses `b2b-api.privy.id`, `api-digitalid.privy.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## E-signature: leads tried (27 Nov 2026)

The PrivyID document-signing API (upload, request signatures, signing webhook, download) was not found:
- https://docs.privy.id/ is PrivyID's developer site (not the privy.io wallet docs) but its sections are Digital ID,
  PrivyHub, B2B Digital Certificate Issuance (+ Support) and B2B Telco; none documents document signing.
- https://privy.id/api-suite: product page, no API reference link. https://privy.id/digital-signature-api: 404.
- https://console.privy.id and https://developer.privy.id: did not resolve from here. apitracker.io/a/privy-id lists
  console.privy.id as the developer portal, with no OpenAPI.
- docs.privy.io (wallets) is a different company. The unofficial PHP wrapper's `api-sandbox.privy.id/v3/merchant` base
  was not used.
Ask PrivyID for the e-sign API spec; a connector would add upload, request signature, status webhook (`signed`,
`declined`, `expired`, rule 11) and download.

## UU PDP (personal data)

NIK, name, birth date, selfie and KTP image are personal data: collect explicit consent for this purpose, send only the
fields needed, do not keep the images after the call, and keep the result only as long as the purpose requires.
Fixtures hold no real NIK (zeros-style only).

## Sources

- https://docs.privy.id/b2b-digital-certificate/api/user-verification
- https://docs.privy.id/digital-id/get-started/overview
- https://docs.privy.id/digital-id/api (OpenAPI: /digital-id/api/1.0.0/digital-id.yaml)
