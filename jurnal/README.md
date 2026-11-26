# Mekari Jurnal (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. The endpoint documentation could not be read. Whether the kernel
can authenticate depends on a question that is still open: OAuth2 or HMAC (see "Auth: open question").

## What was tried (27 Nov 2026)
Mekari's developer portal has been on a maintenance page ("We'll be right back") since at least 26 Nov 2026 (the `klikpajak/`
note saw the same). Fetched with curl and WebFetch on 27 Nov:
- https://developers.mekari.com/docs/kb/hmac-authentication , `/node` , `/php` : maintenance page.
- https://developers.mekari.com/docs/kb/product-api : maintenance page.
- https://api-doc.jurnal.id/ : no connection (and `/index.html`).
- https://api-jurnal.api-docs.io/ : 200 but only the generic api-docs.io landing page, no Jurnal spec.
- https://jurnal-mekari.stoplight.io/docs/jurnal-api : 404.
- https://web.archive.org/web/*/api-doc.jurnal.id/swagger.json : no snapshot (404).
- Postman collection https://www.postman.com/qbl-playground/public/collection/b5e7lzc/jurnal-new : 200 but a JavaScript shell with no
  requests in it; the Postman API for the collection id answered "instanceNotFound".
- https://help-center.jurnal.id/hc/id/articles/43466098873241-... : 403 bot check.
- https://developers.mekari.com/docs/kb/authentication/oauth2 : seen as a search hit title only, not fetched (maintenance).

## Auth: open question
The HMAC scheme below comes from a third-party example repo (IqbalMind/jurnal-api-example, which claims Mekari engineering
ties), not from Mekari's own page. Other third-party sources (API2Cart's Jurnal page and an Indonesian API list) say Jurnal
runs on Mekari's OAuth 2.0 authorization-code platform. If that holds, the kernel's `auth.type: oauth2` would cover auth and the
HMAC blocker falls away. **OAuth2 not ruled out; HMAC-only is from a third-party example repo.** Mekari's own text says some
product endpoints are not reachable by HMAC, and it publishes an OAuth2 authentication page, so both may exist.

## Next step
1. When the maintenance page is gone, re-read developers.mekari.com (`kb/authentication/oauth2`, `kb/hmac-authentication`,
   `kb/product-api`) and decide OAuth2 versus HMAC for the Jurnal endpoints.
2. Read the Jurnal endpoint reference (api-doc.jurnal.id or the Mekari portal's Jurnal section, or the public Postman collection once it renders).
3. Write the spec as `mekari_sign/` was written from its Postman collection: journal entries, customers, vendors, products, accounts;
   fixtures per action. If it is OAuth2, no kernel change is needed; if HMAC only, the gaps below apply.

## What exists
Jurnal (Mekari) has a public REST API behind the Mekari API gateway: sandbox `https://sandbox-api.mekari.com`,
production `https://api.mekari.com`, paths under `/public/jurnal/api/v1/` (for example `sales_invoices`, `sales_invoices/{id}`
with `page` and `page_size` for lists). A Jurnal notice about data-type changes also names `/public/jurnal/api/v1/journal_entries`.
Credentials are a Client ID and Client Secret made in the Mekari Developer Center (sandbox-developers.mekari.com for tests,
developers.mekari.com for live; Owner or Admin role; scopes chosen per application). Sandbox quota quoted by a Mekari
engineer's example repo: 2,000 hits per month, 40 requests per minute.

Authentication is HMAC-SHA256 on every request, per the same repo (whose README states the formula; the official page
developers.mekari.com/docs/kb/hmac-authentication answered with a "We'll be right back" maintenance page on 27 Nov 2026):
- `Date` header: HTTP-date in GMT, e.g. `Thu, 15 Oct 2026 04:09:20 GMT`.
- Request line: `METHOD /public/jurnal/api/v1/path?query HTTP/1.1` (the query string is part of the signed text).
- String to sign: `date: <Date header>` + `\n` + `<request line>`.
- Signature: base64(HMAC-SHA256(string to sign, Client Secret)).
- `Authorization: hmac username="<Client ID>", algorithm="hmac-sha256", headers="date request-line", signature="<signature>"`.

## Why there is no connector yet
1. **Field-level docs unreadable (see "What was tried").** The reference (api-doc.jurnal.id, a Swagger UI; the Stoplight copy at
   jurnal-mekari.stoplight.io and the Postman collection) could not be fetched. Without it the journal entry, customer, vendor,
   product and account bodies and answers would be guessed, which the catalogue rules forbid. Only the paths above are confirmed.
2. **If HMAC is the only route, signing is not expressible in 0.5.** `auth.sign` (sign.go) joins lines with a newline, which fits the string to sign, but:
   the `Date` header must be an RFC 7231 date and the kernel only offers `{request.timestamp}` as ISO `...Z`; `{request.target}`
   leaves out the query string, which Mekari signs; the signature must sit inside a longer `Authorization` value that ends with
   a closing quote, and `prefix` can only come before the signature, is not templated, and nothing can come after it.
   Mekari HMAC facts, the same in `qontak_crm` and `mekari_sign`: (a) no RFC 7231 date placeholder and no way to put the signature
   inside the composed `hmac username=..., algorithm=..., headers=..., signature=...` value, so signing stays experimental;
   (b) `Digest: SHA-256={request.digest}` IS expressible through `auth.sign.headers` (Mekari's HMAC page requires it on
   POST/PUT/PATCH/DELETE; it would also go out on bodyless calls); (c) signed request line: Mekari's general HMAC page signs path
   plus query (the third-party repo above agrees); Qontak's Postman script signs the path only, and `{request.target}` excludes
   the query; for Jurnal the general page applies, unconfirmed against a sandbox; (d) OAuth2: Mekari's pages for Jurnal were not
   readable, so what Mekari documents for Jurnal is unknown; the OAuth2 claim is third-party only.
   Needs from the kernel: an HTTP-date placeholder (`{request.date_rfc7231}`), the query in a target placeholder (`{request.target_query}`),
   a `suffix`, and a templated `prefix` (or a whole-header template with `{signature}`).

## How to get access
Create an application in the Mekari Developer Center (Owner/Admin), pick scopes, copy Client ID and Client Secret. Sandbox
company: sandbox.jurnal.id. Enable the Jurnal API key per the Jurnal help centre article "Bagaimana Cara Mengaktifkan API Key Jurnal".

## What the connector would do
Push journal entries (daily sales summary, purchases, payroll; whole rupiah, debit equal to credit on every entry), create
customers, vendors and products, and read the chart of accounts for mapping. Rangka would only treat an entry as recorded
when Jurnal's own answer returns it; never from the request alone.

## Sources
- https://developers.mekari.com/docs/kb/hmac-authentication (maintenance page on 27 Nov 2026)
- https://github.com/IqbalMind/jurnal-api-example (README and python/postman folders: HMAC formula, hosts, sample paths)
- https://api-doc.jurnal.id/ (Swagger UI; unreachable from the research host)
- https://help-center.jurnal.id/hc/id/articles/43466098873241-Pemberitahuan-Perubahan-Dokumentasi-API-Jurnal (names journal_entries; behind a bot check)
- https://help-center.jurnal.id/hc/id/articles/34140091433497-Bagaimana-Cara-Mengaktifkan-API-Key-Jurnal
