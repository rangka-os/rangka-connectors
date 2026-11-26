# CIMB Niaga API (research note)

## Status

No `connector.rk`. CIMB Niaga's API catalogue is public as a list, but the technical documentation (paths, headers,
schemas) is behind a login on the API portal, so no endpoint is written down here. Not guessed.

## What exists

- API portal: https://api.cimbniaga.co.id (sandbox, self-service sign-up with a CIMB Niaga account).
- Product list (https://www.cimbniaga.co.id/id/business/layanan/api/api-cimb-niaga): Inquiry Balance, Transfer Kredit
  (Interbank and Intrabank), SKN BI, RTGS, Transfer to Virtual Account, Virtual Account, Transaction History List,
  Transaction Status Inquiry, QRIS MPM/CPM, Direct Debit, OCTO Pay services, bill payments, and more.
- The portal lists a credit transfer bundle with Balance Inquiry (1.0.1), External Account Inquiry (1.0.4), Internal
  Account Inquiry (1.0.2), Trigger Interbank and Intrabank Transfer (1.0.3), SKN and RTGS, and Transaction Status Inquiry
  (1.0.1, only the last 2 days). Public signals that it is SNAP BI (see
  [`../snap_bi/README.md`](../snap_bi/README.md)): portal product titles such as "SNAP - API Account Binding" v1.0.3, and
  Bank Indonesia's SNAP directory, which lists CIMB Niaga as a provider of balance inquiry, transaction history, virtual
  account, direct debit and account binding. Portal listings show only `POST /` per API; real
  routes need the portal login.

## How to get access

1. Sign up on the sandbox portal (needs a CIMB Niaga account).
2. For production: General Terms and Conditions for API Access (09.2026), the API application form and the RIPLAY product
   summary (https://cimb.id/riplay/api), submitted to the bank. Product contact: TB.Sales@cimbniaga.co.id.

## What the connector would do

The SNAP core set: `balance_inquiry`, `account_inquiry_internal/external`, `transfer_intrabank/interbank`,
`transfer_status`, and the VA payment notification as a trigger (only once its signature is checkable, rule 11). Like
`bni` and `bri` it is blocked on the kernel for the SNAP RSA token and the HMAC-SHA512 service signature
(`../snap_bi/README.md`).

## Sources

- https://www.cimbniaga.co.id/id/business/layanan/api/api-cimb-niaga
- https://api.cimbniaga.co.id (login)
- https://cimb.id/riplay/api
- Main-Form-API-CIMB-Niaga-2024.pdf (application form, cimbniaga.co.id)
- https://api.cimbniaga.co.id/faq
- Bank Indonesia SNAP provider directory (https://www.bi.go.id/en/layanan/Standar/SNAP)
