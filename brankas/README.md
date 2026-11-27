# Brankas

Disburse (payouts from a corporate bank account) is specified in `connector.rk` (v0.1.0, `money: true`). Statement (account
linking and transactions, the data `bank_statement` wants) is described below but has no actions: its API is not in the
public reference.

## Setup (owner): Disburse

1. Sign up on the Brankas Dashboard, create an API key with Disburse Read/Write (sandbox and live keys differ), add the
   corporate source account under Settings > Bank accounts (sandbox: Brankas Dummy Bank Corporate, client id
   `brankas-test`). Go live by submitting the go-live requirements; Indonesia needs the Brankas team.
2. Fields: `api_key`, `source_account_id` (`account_id` from
   `get_bank_accounts`).
3. Callback: register `/hooks/<org>/brankas/disbursement_callback` with `upsert_callback_url` (PUT /v1/callback) or in
   Settings. Accept calls only from Brankas's callback IP `35.240.194.107`.
4. A payout may wait for an approver in the dashboard before it is sent.

| Action | Brankas call |
|---|---|
| `create_disbursement` | POST /v2/disbursements (one payout per call; `payout_ref` is sent as `merchant_txn_id`) |
| `get_disbursements` | GET /v1/disbursements (the reference names no filter parameters, so the list is read) |
| `get_bank_accounts` | GET /v1/bank-accounts (with last known `balance`) |
| `get_beneficiary_banks` | GET /v1/beneficiary-banks |
| `account_inquiry` | POST /v1/disbursements/account-inquiry (no answer shape published) |
| `get_callback_urls`, `upsert_callback_url` | GET, PUT /v1/callback |
| `get_notification_setting` | GET /v1/notification-setting (events EVENTDIS001 to EVENTDIS010) |

Not specified: POST /v1/disbursements (the v2 call is specified), bank-account create, update and delete, source banks,
`/v1/download-statement` (the reference gives an unclear answer), Disburse SNAP.

Trigger `disbursement_callback`: the Disburse callback body is not published. The only documented callback body is
`{transaction_id, status, reference_id}` (the Statement go-live page), with no signature or token. Rule 11: `paid_out` and
`failed` are constant false and the raw `status_raw` is exposed; flows read the outcome from `get_disbursements` (match
`merchant_txn_id`, status `SUCCESS` or `FAILED`). Disbursement statuses: CREATED, ERROR, SUCCESS, FAILED, PENDING,
NOT_PROCESSED, FLAGGED. Amounts: `destination_amount.num` is whole rupiah for IDR (minimum 10,000).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `disburse.sandbox.bnk.to`; production uses `disburse.bnk.to`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Statement (not specified)

What is documented (https://docs.brankas.com/docs/statement-getting-started, https://docs.brankas.com/docs/about-statement,
https://docs.brankas.com/docs/statement-transaction-status):

- Owner and customer flow: the business sends a statement retrieval initiation request (POST, header `x-api-key`) with
  `app_redirect_uri`, `bank_codes`, `country`, `external_id`, `organization_display_name` and optionally
  `pdf_upload: true`; the answer holds `statement_id` and `redirect_uri`. The account holder opens `redirect_uri` (Brankas
  Tap), picks the bank, logs in with its credentials and OTP, and consents. Static links can be made in the dashboard
  (Statement > Static Links). Indonesia PDF upload (BCA, BNI, Mandiri) is on by default in Tap.
- Data is then read with "Get All Statement Data Collection" and arrives by callback with statuses Pending, Received,
  Records Available (first), Completed, Failed, Canceled, Inactivated, Purged. Error codes use the form STTDXXX.
- Hosts end in `.sandbox.bnk.to` in sandbox; callbacks come from IP `35.240.194.107`, to be allowlisted.

Why no actions: the paths, request bodies and the transaction fields are only in the Postman collection
(https://documenter.getpostman.com/view/10632235/T17NcQo7), whose JSON gave 403/404 on 2026-11-27, and the public API
reference (https://api-reference.brankas.com) has no Statement section. Nothing is guessed. When Brankas shares the
reference, the mapping to `bank_transaction` is: `account` = account number, `date`, `seq` per day, `description`,
`credit` and `debit` split from the signed amount in whole rupiah, `balance` when given; a callback without a signature
emits no money flags (rule 11).

## Needs from the kernel

- Callback check: Brankas can only be verified by source IP (`35.240.194.107`), which the kernel cannot do.
- Disburse SNAP: per-request asymmetric signatures.

## Personal data (UU PDP)

Statement data is personal financial data collected with the account holder's consent. Record the consent, keep the
retrieval scope narrow (account, period) and delete what reconciliation no longer needs.

## Sources

- https://api-reference.brankas.com/ (Disburse section)
- https://docs.brankas.com/docs/about-disburse
- https://docs.brankas.com/docs/disburse-getting-started
- https://docs.brankas.com/docs/disburse-transaction-status
- https://docs.brankas.com/docs/statement-getting-started
- https://docs.brankas.com/docs/about-statement
- https://docs.brankas.com/docs/statement-transaction-status
