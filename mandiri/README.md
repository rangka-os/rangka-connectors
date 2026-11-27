# Bank Mandiri (SNAP) : research note

## Status
No connector.rk. The public pages do not expose the API reference.

## What exists
Checked 27 Nov 2026: developer.bankmandiri.co.id is JavaScript-rendered and login-gated for the API reference.
Bank Mandiri runs the Mandiri API portal at developer.bankmandiri.co.id (a script-rendered site; the public fetch
returned no readable documentation). Bank Mandiri's pages (https://www.bankmandiri.co.id/mandiri-api) say its transfer
services (intrabank, interbank, SKN, RTGS, BI-FAST) follow the SNAP standard, and that balance, history and
host-to-host services exist (Kopra, H2H Payment). Its terms mention an API sandbox with dummy data and a "Get Started"
menu with the procedures. No paths, service codes, base URLs or field names could be read, so none are guessed.

## How to get access
Apply through developer.bankmandiri.co.id (Get Started) as a corporate customer; see the Mandiri API terms.

## What the connector would do
If the portal confirms SNAP paths: balance inquiry, bank statement, intrabank and interbank transfer, transfer status,
and the inbound VA payment notification, all with the standard in `../snap_bi/README.md` (same five kernel gaps and
the RSA B2B token; inbound notifications unverifiable, so money flags false and raw amounts `*_raw`).

## Contract 0077 (request signing): what closed, what remains

rangka-os contract 0077 (needs the release that carries it) changed the picture for SNAP BI, but this connector's behaviour
is unchanged: it stays under `experimental:` and no action is promoted.

Closed by 0077:
- The B2B token signature is expressible: `auth.sign` with `alg: rsa-sha256`, `key: private_key`, `encoding: base64`,
  `header: X-SIGNATURE`, `timestamp_offset: '+07:00'`, `lines: ['{auth.client_id}|{request.timestamp}']`.
- Gaps 1 to 4 of the transaction signature (`snap_bi/README.md` section 5): one line with `:` literals replaces the newline
  join, `{request.digest_hex}` is the lowercase hex SHA-256, the body the kernel sends is already compact JSON (the "minified
  body"), and `timestamp_offset` gives the `+07:00` timestamp.

Remaining:
- **Token fetch and store**: the B2B token must be requested with that RSA signature, kept as a secret and refreshed before
  `expiresIn` (an `auth.token` step, its own contract), and the transaction signature needs a placeholder for the stored token
  (gap 5).
- **Per-action signing**: `auth.sign` signs every action of the connector; SNAP signs the token request with RSA and the
  transaction calls with HMAC-SHA512, so an action-level `sign:` is needed.
- The query string is not part of `{request.target}` (matters where a call has a query).
- Inbound notification verification (RSA/HMAC over the callback) is still missing; money flags stay `false == true` (rule 11).

## Sources
https://www.bankmandiri.co.id/mandiri-api, https://www.bankmandiri.co.id/mandiri-api/syarat-dan-ketentuan,
https://developer.bankmandiri.co.id, https://www.bi.go.id/id/layanan/Standar/SNAP
