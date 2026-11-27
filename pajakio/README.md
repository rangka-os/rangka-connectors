# Pajak.io (Spec)

**Pajak.io's PJAP status is unconfirmed.** Its docs call it "one of the official partners of the directorate general of
tax", but it is not among the PJAPs we could read (see `../coretax/README.md`; the official DJP register was unreachable
on 26 Nov 2026). Check the DJP register before an owner files real faktur through it.

## What it covers
Pajak.io e-Faktur Host-to-Host and e-Bupot OpenAPI, from https://openapi-pajakio.readme.io:
- `create_vat_output` (POST /efaktur/penjualan), `list_vat_outputs`, `get_vat_output` (status, nofa = nomor faktur,
  approval date, DJP remark, `approved`), `get_vat_output_pdf` (base64), `update_vat_output`, `cancel_vat_output`,
  `delete_vat_output`.
- `get_bupot_status` (GET /ebupot/bupot/cek-status?id=).
No triggers: the docs describe no webhook. A flow polls `get_vat_output` with the `transaction_id` that create returns.
Not covered (documented but left out): VAT Output Return, VAT Input, upload, delete-multiple, create/list withholding
tax, income recipients, signers, NPWP/NIK verification, user management, `/get-token` (its answer is not documented).

## Setting up (owner)
1. Register at https://pajak.io and ask support (https://pajak.io/h2h-solution) to enable the OpenAPI.
2. Get the user token (dashboard or support; sandbox and production tokens differ).
3. Encode the token to base64 yourself and store the result as the `token` field (the kernel cannot encode it).
4. Choose the environment: sandbox to test, production when you go live.
5. Flow idea: Rangka invoice -> `create_vat_output` (autoUpload false first) -> poll `get_vat_output` until
   `approved` -> store `nofa` on the invoice.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-openapi.pajak.io`; production uses `openapi.pajak.io`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Notes
- The docs type the counterparty NPWP as 15 digits (pattern `^\d{15}$`, 15 zeros when none) and say nothing about the
  16-digit Coretax NPWP/NITKU; Rangka's TaxInvoiceBulk data uses 16 digits, so how Pajak.io maps them is an open
  question for their support. Fixtures use synthetic zeros only.
- The status list is not documented; only `APPROVAL SUKSES` (faktur) and `SUCCESSS` (bupot, three S as published)
  appear in samples. Sample payloads follow the docs but were not run against an account.
- `money: true`: it files tax documents. Idempotency is on the Rangka side (`invoice_no`); the docs do not say Pajak.io
  refuses a repeated `noInvoice`.

## Needs from the kernel
Base64 encoding of an auth field (today the owner pre-encodes the token).

## Sources
https://openapi-pajakio.readme.io/llms.txt and the reference pages listed in `connector.rk`.
