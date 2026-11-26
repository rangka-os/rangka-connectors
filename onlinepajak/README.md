# OnlinePajak (research note)

## Status
Research note, no `connector.rk`. Checked 26 Nov 2026.

## What exists
- A developer portal at https://developer-portal.online-pajak.com (also seen as developer.online-pajak.com). It
  returned HTTP 503 (and 404 on the other host) from our fetcher on three attempts, so no endpoint, auth or payload
  could be read. Search snippets say it offers an OpenAPI for creating Faktur Pajak, a PPh 21 feature, and a webhook
  appendix with a `PPN_INVOICE_APPROVED` event (NPWP, creator email, timestamp, PDF link on success). Unverified.
- OnlinePajak's blog says integration starts by contacting the team, then an API token and a webhook are set up and
  tested before go-live: https://www.online-pajak.com/tips-efaktur-ppn/integrasikan-sistem-internal-dengan-e-faktur-onlinepajak-ini-keunggulannya-untuk-bisnis-anda
- e-Faktur on Coretax is offered (vendor claim): https://www.online-pajak.com/tentang-efaktur-ppn/e-faktur-coretax-tersedia-di-onlinepajak-temukan-solusi-mudah-kelola-pajak-bisnis-anda/

## Priority
OnlinePajak is not the first vendor to build. Its portal is public but nobody (here) has read it: it returned 503 on
three attempts on 26 Nov 2026 and again on a retry during fix round 1. Re-check it before planning work on it; `../pajakio/`
(readable docs) goes first.

## How to get access
Contact OnlinePajak sales for an API token and webhook set-up; re-read the developer portal when it is reachable.

## What the connector would do
Upload the faktur pajak Rangka exports (TaxInvoiceBulk data, see `../coretax/README.md`), poll or receive the approval
webhook for the NSFP / faktur number and PDF, and later e-Bupot. Webhook authenticity must be verified (or confirmed
by re-reading the status) before any flow trusts it. Endpoints are not guessed here.

## Sources
https://developer-portal.online-pajak.com, the two blog pages above, `../coretax/README.md`.
