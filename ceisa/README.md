# CEISA 4.0 (Bea Cukai), research note

## Status
Research note only. An official Open API / host-to-host (H2H) exists with public docs (the "PIA CEISA 4.0" GitBook). Its page bodies are JS-rendered, so direct fetching shows only a shell; the content is reachable through web search snippets or a browser. What was gathered is enough to describe the shape but not to write a Spec: the token request/response and the document payload schemas are unconfirmed (see "What is missing"). No `connector.rk` was written, to avoid guessing.

## What exists
- DJBC offers the CEISA 4.0 Open API to any user with a CEISA 4.0 account, as an alternative to the web portal (portal.beacukai.go.id) and third-party platforms.
- Coverage per DJBC publications: send customs documents (Impor BC 2.0, Ekspor BC 3.0, TPB BC 2.3 to BC 4.1, PLB, FTZ, courier/barang kiriman CN import and export, cukai), retrieve status and responses, reference lookups (kurs, larangan/pembatasan, tarif, manifest).
- Facts from the official GitBook (https://ceisa40.gitbook.io/pia-ceisa40), as seen via search:
  - Auth is OAuth 2.0: `Authorization: Bearer <token>` plus a `Beacukai-Api-Key` header. The `nle-api-key` is the key CEISA 4.0 generates for the account. `id_platform` may be omitted for host-to-host.
  - Development host: `https://apisdev-gw.beacukai.go.id` (seen on the CN PIBK pages). Production host `apis-gw.beacukai.go.id` appears on the same pages (single source; confirm).
  - `GET /openapi/status` exists; `POST {API_URL}/openapi/document` sends a document and returns an `idHeader`.
  - Pages: `/authentication`, `/headers`, `/api-services-pabean/kirim-dokumen-impor`, `/api-services-pabean/kirim-dokumen-tpb`, `/api-services-pabean/kirim-dokumen-ftz`, `/api-services-barang-kiriman/daftar-service-impor-barang-kiriman/{kirim-dokumen-barang-kiriman, tarik-respon-cn-pibk, tarik-respon-cn-pibk-by-status, update-bc-1.1}`, `/api-service-cukai/pelunasan`, `/sitemap.md`.
- Token endpoint, from third-party integration guides and a mirror (not the official page): `POST {API_URL}/nle-oauth/v1/user/login` (username and password), refresh at `/nle-oauth/v1/user/update-token`, access token life reportedly 5 minutes (one source). Unconfirmed.

## How access is obtained
An active CEISA 4.0 account for the importer, exporter, PPJK or bonded-zone company, then an API key generated in CEISA 4.0 (guides call it "Cara Mendapatkan API Key CEISA 4.0"; the steps were not read). Each Rangka org supplies its own credentials. Confirm H2H enablement with the KPPBC office.

## What is missing before a Spec
- Official `/authentication` page body: the exact token URL, request fields and response fields (third-party sources only so far).
- Confirmed production host.
- Response shape of `GET /openapi/status`.
- Payload schemas per form (PIB, PEB, TPB, FTZ) and the response/status pull endpoints for pabean documents.
- Whether any webhook or push exists: unverified. Nothing was found, but the pages were not fully readable, so assume polling.

## What the connector would do
- `get_token` (login and refresh), `get_status`, `send_document` (store the `idHeader`), `get_document_status` / pull responses (SPPB, notifications), reference lookups.
- Triggers by polling responses.

## What Rangka can do today
- Hold shipment, HS code, value and BL data in rangka-apps and export it as a spreadsheet/JSON for the broker or PPJK to load into CEISA.
- Record the PIB/PEB number, SPPB date and duty paid on the shipment manually.

## Sources
- https://ceisa40.gitbook.io/pia-ceisa40
- https://ceisa40.gitbook.io/pia-ceisa40/api-services-pabean/kirim-dokumen-impor
- https://ceisa40.gitbook.io/pia-ceisa40/api-services-pabean/kirim-dokumen-tpb
- https://ceisa40.gitbook.io/pia-ceisa40/api-services-barang-kiriman/daftar-service-impor-barang-kiriman/tarik-respon-cn-pibk
- https://onewebfile.beacukai.go.id/cdn/download/file/685a4669846e515ab1d90c72 (DJBC paper "CEISA 4.0 Open API", June 2025)
- https://infopublik.id/kategori/layanan-publik/944107/ini-cara-akses-ceisa-bagi-pengguna-jasa-kepabeanan
- https://bzone.id/en/news/integrasi-ceisa-4-0-host-to-host/381/ (third-party)
- https://nleceisa.gitbook.io/docs/apis/sp2-online/oauth-version/api (older NLE doc)
