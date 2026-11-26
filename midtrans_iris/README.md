# Midtrans Payouts (Iris)

Pays many beneficiaries at once: a creator makes payouts, an approver approves them, Midtrans notifies each status.

- Actions: `create_payout`, `create_payouts` (batch), `get_payout`, `get_balance`, `validate_account`. Trigger: `payout_notified`, URL `/hooks/<org>/midtrans_iris/payout_notified`.
- Idempotency: the payout document number is `X-Idempotency-Key` and the payout `notes`; `payout_ref` is Midtrans's `reference_no`. The trigger confirms every notification with `get_payout`, so `paid_out` (completed) and `failed` (failed, rejected) come from Midtrans's answer. Amounts are emitted in whole rupiah; the raw text is `*_raw`.

## Setup (owner)
1. Iris Portal (sandbox: iris sandbox portal) sidebar: copy the creator API key. `api_host`: `app.sandbox.midtrans.com` or `app.midtrans.com`.
2. Iris Portal > Settings > Endpoint URL: the webhook URL above.
3. Approve payouts in the Iris Portal (see below).

## Needs from the kernel
- Approve (`POST /api/v1/payouts/approve`) needs the approver key as Basic auth for one action; the kernel uses the first secret field for every call. Left out until it can pick the field (`experimental.approve`).
- The `Iris-Signature` header (recipe from the archived Iris docs, unconfirmed on the current site) (SHA-512 of the raw body + API key, a plain hash) cannot be checked by `verify` (`experimental.verify`); the confirm call covers it.

## Sources
https://docs.midtrans.com/reference/payout-api-overview , /reference/https-request , /reference/get-payout-details , https://iris-docs.midtrans.com/ (via web archive)
