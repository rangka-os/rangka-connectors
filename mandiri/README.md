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

## Sources
https://www.bankmandiri.co.id/mandiri-api, https://www.bankmandiri.co.id/mandiri-api/syarat-dan-ketentuan,
https://developer.bankmandiri.co.id, https://www.bi.go.id/id/layanan/Standar/SNAP
