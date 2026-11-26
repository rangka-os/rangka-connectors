# Peruri (e-Meterai and Peruri Sign): research note

## Status
Research note only, no `connector.rk`. Public API documentation for Peruri e-Meterai or Peruri Sign is UNCONFIRMED: none was
found by search, and the first lead, Peruri's own user guide page https://peruridigit.co.id/userguideemeterai (which
has an "API Documentation" heading), could not be opened in two fix rounds (DNS lookup for peruridigit.co.id failed from
this machine and for the reviewer). No endpoint, header or field is written down (rule 3: no invented API).

## What exists
- e-Meterai (electronic stamp duty) is issued by PT Peruri Digital Security (Peruri). Companies buy and affix stamps
  through the Peruri portal (e-meterai.co.id, which refused automated access with HTTP 403 during this research) or
  through appointed distributors, each with its own portal: Pajakku (pajakku.e-meterai.co.id), Pos Indonesia
  (posind.e-meterai.co.id), Finnet (finnet.e-meterai.co.id) and others (per a BCA Sekuritas news item and the
  26 March 2026 Okezone list of official distributors).
- API integration is offered by distributors and Peruri partners under their own contracts and their own API shape:
  Mekari Sign (e-Meterai API, bearer token after developer registration), Pajakku (API integration through its
  marketing team), VIDA (public docs at docs.vida.id, "e-Meterai API", with quota, upload and stamping calls).
  These describe the partner's API, not Peruri's, and differ from one another.
- Peruri Sign ("Sign It") is Peruri's e-signature product; no public developer docs were found. EMsigner documents only
  the signer's OTP flow.

## How to get access
0. First lead: open https://peruridigit.co.id/userguideemeterai from a machine that resolves it, read the "API Documentation"
   heading and its linked guide. If it documents upload, stamp and status calls, write `peruri/connector.rk` from it.
1. Ask Peruri Digital Security (helpdesk@peruridigit.co.id, as listed by BCA Sekuritas) whether a direct integration
   contract and sandbox are open to the company, and for the API documentation and a Postman collection.
2. Or sign up with an official distributor that sells an API (Pajakku, Mekari Sign, VIDA, Finnet) and use that
   distributor's documentation. A connector would then be named after the distributor (for example `mekari_sign`),
   not after Peruri.

## What the connector would do
Upload a PDF, stamp it with an e-Meterai (document type code and stamp position as inputs), poll or receive the stamped
status, download the stamped PDF, and check remaining stamp quota. Outcome flag `stamped`. For Peruri Sign: request a
signature from a signer, status (`signed`, `declined`, `expired`), download the signed file. Webhook verification is
unknown until the documentation is seen; until then no trigger may emit `stamped` or `signed` unless the kernel can
verify it (rule 11), and flows would read them from a status action.

## UU PDP
Documents sent for stamping or signing and signer identity data (name, NIK, e-mail) are personal data under UU 27/2022
(UU PDP): keep a legal basis and a processor agreement with the distributor, send only what the signing needs, and do
not store the NIK in flow data.

## Sources
- https://peruridigit.co.id/userguideemeterai (first lead, not fetched: DNS failure)
- https://e-meterai.co.id (Peruri portal, blocked to automated access)
- https://mekarisign.com/en/features/emeterai-api
- https://pajakku.com/artikel/siapa-sajakah-distributor-e-meterai
- https://bcasekuritas.co.id/en/latest-news/news/peruri-pastikan-distribusi-e-meterai-aman-melalui-mitra-resmi
- https://economy.okezone.com/read/2026/03/26/622/3208904/ini-daftar-distributor-resmi-e-meterai-di-indonesia
- https://docs.vida.id/identity-stack/sign/e-meterai-stamp/api-integration/e-meterai-api
- https://support.emsigner.com/types-of-esignatures/indonesia/peruri
