# Brick (onebrick.io)

Payouts from the Brick balance, the payout ledger, balance and top-up history, bank-statement OCR upload, and the
disbursement callback. Spec: `connector.rk` (v0.1.0, `money: true`). Source of every path and field: Brick's OpenAPI file
https://docs.onebrick.io/api/2/onebrick-openapi.json ("Download schema" on https://docs.onebrick.io/api), plus the guides
listed under Sources. Brick has no account-linking or bank-transaction-pull API: its Indonesian bank data is the ledger of
its own balance and the OCR of statement PDFs the owner uploads.

## Setup (owner)

1. Sign up at the Brick Dashboard and pass KYB. Under Configuration > API Credentials copy the `client_key` (Client ID) and
   `client_secret`, separately for Sandbox (`sandbox.onebrick.io`) and Live (`api.onebrick.io`).
2. Production only: register up to 10 static outbound IPs under Configuration > Client IP Whitelist.
3. Fill the connector fields: `client_id`, `client_secret` and `access_token` (see "Needs from the kernel").
4. Callback: Dashboard > Configuration > Callback URL, set to `/hooks/<org>/brick/disbursement_status`. Brick tests the URL
   before saving: the receiver must answer HTTP 200 with JSON `{"ok": true, "referenceId": "<the test reference>"}`.
   Brick can also sign callbacks (`X-SIGNATURE`, `X-TIMESTAMP`): leave that off until the kernel can check it.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox.onebrick.io`; production uses `api.onebrick.io`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Actions

| Action | Brick call | Use |
|---|---|---|
| `create_disbursement` | POST /v2/payments/gs/disbursements | Regular payout; `reference_id` is unique per payout and the idempotency key |
| `get_disbursement` | GET /v2/payments/gs/disbursements/{id} | status by Brick id (also the callback's confirm) |
| `get_disbursement_by_reference` | GET /v2/payments/gs/disbursements/transaction?referenceId= | status by our number |
| `get_ledger` | GET /v2/payments/gs/ledger | payout history: `startDate`, `endDate` (YYYY-MM-DD), `status`, `search`, `page`, `size` (max 2000) |
| `get_balance` | GET /v2/payments/gs/balance | usable, pending, total balance |
| `get_topup_history` | GET /v2/payments/gs/get-top-up-history | money in to the Brick balance |
| `extract_bank_statement` | GET /v2/ocr/bank-statement/extract | start OCR of a statement PDF (max 5 MB) |

Trigger `disbursement_status` (one callback URL, so one trigger). Rule 11: the callback signature cannot be checked by the
kernel, so the trigger re-reads the payout with `get_disbursement` and `paid_out` (status `completed`) and `failed`
(status `failed`) come from that answer. Statuses: `processing`, `completed`, `failed`. Flows start with
`if: event.paid_out` and key on `payout_ref` (Brick id), `external_id` is our reference id.

Not specified: BI-FAST disbursement (extra sender KYC block, a differently shaped answer), virtual account, QRIS,
e-wallet and checkout (collection products), SNAP APIs, B2C sub-accounts.

## Mapping to rangka-apps bank_statement (bank_transaction)

`get_ledger` rows are payouts of the Brick balance, so they are money out. Per row of `data.transactions[]`:

| bank_transaction | from |
|---|---|
| `account` | a fixed label for the Brick balance (the ledger gives only the beneficiary account) |
| `date` | `date` (ISO timestamp, take the date part) |
| `seq` | position of the row within that day, from 1 |
| `description` | `refId` + `description` (+ `accountHolderName`, `bankName` for the owner to read) |
| `debit` | `amount` (whole rupiah); the fee `fees` is a second debit line or is added, as the owner books fees |
| `credit` | 0 (top-ups from `get_topup_history`: `amount`, `date`, `refNumber`) |
| `balance` | not in the ledger; use `get_balance` for a closing check |

Only `completed` rows are money moved; `failed` and `processing` rows are skipped. The OCR route gives real bank statement
lines (account holder, account number, transactions) as a CSV the owner downloads from the dashboard or gets by email,
then imports with the `bank_statement_csv` import; the docs show no call to fetch the extracted rows.

## OCR flow

`extract_bank_statement` takes `files` (the PDF), optional `email` and `client_request_id`, and answers
`data.transactions[]` with `transaction_id`, `third_party_transaction_id`, `status` (`PROCESSING` or `COMPLETE`) and
`filename`. Follow the status in the dashboard (Financial Insight > OCR Bank Statement).

## Needs from the kernel

- A fresh token before every request: `GET /v2/payments/auth/token` with Basic auth (client id : secret) answers
  `data.accessToken`, valid 5 minutes and for ONE request. The 0.5 kernel stores one token, so `access_token` is a
  placeholder and `experimental.token_exchange` says what to do.
- Callback signature: `X-SIGNATURE` over `<body>|<X-TIMESTAMP>` with the secret key, optionally RSA-2048 on top
  (https://docs.onebrick.io/getting-started/configuration/overview). The docs say "encrypt" and do not name HMAC.
- The OCR call is a GET with a body and a file (as declared in the OpenAPI file): may need multipart.

## Personal data (UU PDP)

Statements and ledgers hold account numbers, holder names and counterparties of third parties. Limit who can run the
import, keep the data only as long as reconciliation needs it, and sign a data processing agreement with the vendor.

## Sources

- https://docs.onebrick.io/api/2/onebrick-openapi.json
- https://docs.onebrick.io/getting-started/authentication-and-environment
- https://docs.onebrick.io/brickfast-disbursement/api/regular-disbursement
- https://docs.onebrick.io/brickfast-disbursement/api/regular-callback
- https://docs.onebrick.io/brickfast-disbursement/api/ledger-disbursement-history
- https://docs.onebrick.io/brickfast-disbursement/api/check-disbursement-status
- https://docs.onebrick.io/brickdata/ocr-bank-statement/extract-bank-statement-ocr
- https://docs.onebrick.io/getting-started/configuration/overview
