# Ayoconnect (Instant Transfer v1)

Pay out IDR to a bank account, read the merchant's disbursement balance, check a payout, and a callback on every status
change. Spec: `connector.rk` (v0.1.0, `money: true`). Ayoconnect publishes no account-statement or transaction-history
API, so nothing here feeds `bank_statement` directly; the balance and the payout callbacks help reconcile payouts.
v2 (SNAP) is not specified (see "Needs from the kernel").

## Setup (owner)

1. Onboard with Ayoconnect (no self-serve sign-up): they issue Client ID and Client Secret, the 6-character merchant code,
   and whitelist your server's public IPs (https://docs.payments.of.ayoconnect.id/docs/security-ip-whitelisting).
2. Fill the fields: `merchant_code`, `client_id`,
   `client_secret`, `ip_address`, `latitude`, `longitude` (the disbursement calls require the end user's
   public IP and coordinates).
3. Leave `access_token` and `expires_at` empty: the kernel posts the form `client_id` and `client_secret` to
   `https://<api host>/v1/oauth/client_credential/accesstoken?grant_type=client_credentials`, reads `accessToken` and
   `expiresIn` from the answer and renews the token itself. Requires the rangka-os release carrying contract 0084
   (OAuth2 grants). The calls still need a per-call `A-Correlation-ID` (see "Needs from the kernel").
4. Callback: give Ayoconnect `/hooks/<org>/ayoconnect/disbursement_status` as the disbursement callback URL. Ask for a
   separate URL for disbursement callbacks: add-beneficiary callbacks have a different body and would not match.
   Add-beneficiary is not specified here; add beneficiaries in Ayoconnect's flow first (an active `beneficiaryId` is needed).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox.api.of.ayoconnect.id`; production uses `api.of.ayoconnect.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Actions and trigger

| Name | Call | Notes |
|---|---|---|
| `get_balance` | GET /api/v1/merchants/balance | `available_balance_raw` is a text with two decimals |
| `create_disbursement` | POST /api/v1/bank-disbursements/disbursement | `payout_ref` (32 characters) is the A-Correlation-ID and the transactionId: a repeat is rejected, so it is sent once. Answer 202, status 0 |
| `check_disbursement` | GET /api/v1/bank-disbursements/status/{payout_ref} | also the callback's confirm |
| trigger `disbursement_status` | callback | one URL, one trigger |

Status: 0 Processing, 1 Success, 2 Refunded, 3 Canceled, 4 Failed. The trigger emits `paid_out` (1), `failed` (3 or 4)
and `refunded` (2) from `check_disbursement`, never from the pushed body (rule 11: the documented callback headers are only
Accept and Content-Type, so the body cannot be verified). A 503 or 504 on the call, or a callback with status 0, is not a
failure: check the status. A 503 callback with status 4 is a failure. Callbacks repeat up to 4 times: key on `payout_ref`
and `status`. Amounts are emitted as `amount_raw` (text, IDR with `.00`).
The status call needs its own `A-Correlation-ID` (32 alphanumeric, unique per call, different from the path value; a repeat is refused as a duplicate), so `correlation_id` is a required input of `check_disbursement`. **Until the kernel can supply it, the callback's confirm cannot succeed**: the trigger would fail and emit no flags, and a flow must call `check_disbursement` itself with a fresh `correlation_id` (see "Needs from the kernel").

## Needs from the kernel

- A per-call unique id placeholder for action headers (`experimental.correlation_id`): `{request.id}` exists only in `auth.sign` header templates, which require a real HMAC key and lines, and it is a dashed UUID (36 characters), not 32 alphanumeric. `random_code()` is refused outside flows and an empty input default is dropped. So the callback confirm cannot succeed today.
- v2 / SNAP (account validation, disbursement, status, callbacks): RSA-SHA256 signed B2B token and per-request
  HMAC-SHA512 signatures with timestamp; stays a kernel need.
- Callback verification: if Ayoconnect can add a Basic token to instant-transfer callbacks (it does for virtual account
  callbacks), a `verify: header/equals` would let the flags read the body directly.

## Personal data (UU PDP)

Customer ids, beneficiary ids and account numbers are personal data; keep them out of logs.

## Contract 0077 (request signing): what closed, what remains

v2 (SNAP) stays unspecified. Contract 0077 makes the RSA B2B token signature and the transaction line expressible
(`rsa-sha256`, `{request.digest_hex}`, `timestamp_offset`); still missing: the token fetch and store, an action-level `sign:`
(v2 mixes a token signature and per-request signatures) and the client-credentials token (see `bca/README.md`).

## Sources

- https://docs.payments.of.ayoconnect.id/reference/merchantbalance
- https://docs.payments.of.ayoconnect.id/reference/disbursement
- https://docs.payments.of.ayoconnect.id/reference/disbursementstatus
- https://docs.payments.of.ayoconnect.id/docs/callbacks-1
- https://docs.payments.of.ayoconnect.id/docs/idempotency-copy-1
- https://docs.payments.of.ayoconnect.id/docs/security-ip-whitelisting
