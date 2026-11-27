# OY! Indonesia (Disbursement)

Real-time transfers from the OY! balance to banks and e-wallets.

- Actions: `disburse`, `get_disbursement_status`, `get_balance`. Trigger: `disbursement_notified`, URL `/hooks/<org>/oy/disbursement_notified`.
- Idempotency: the payout document number is `partner_trx_id`; OY! refuses a duplicate (code 203/257), so a retry after a timeout (504/999) is safe. `payout_ref` is OY!'s `trx_id`.
- In the archived 2024 snapshot of the API docs the callback has no signature or token, so it is treated as unsigned and cannot be confirmed by the kernel (the status call is a POST). Rule 11: `paid_out` and `failed` are the constant `false == true`; real expressions in `experimental.flags`. A flow books money only from `get_disbursement_status` (`paid_out` = code 000, `failed` = code 300).

## Setup (owner)
1. OY! Dashboard > Settings > Developer Options: copy the username and API key.
2. Register the kernel's outbound IP address with OY!: calls from other IPs are rejected (code 207).
3. Callback Configuration > API Disbursement: the webhook URL above. Ask OY! for their static callback IP to whitelist, or set an OAuth 2.0 Authorization Callback.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-stg.oyindonesia.com`; production uses `partner.oyindonesia.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel
A way to verify an unsigned callback (IP allow-list or a compared token), or a `confirm:` that may call a POST status action.

## Notes
No batch API (bulk disbursement is a dashboard feature). Test amounts: recipient_account `<code>0000` simulates a response code in the demo environment.

## Sources
https://api-docs.oyindonesia.com/#fund-disbursement (read through the web archive, the host currently answers 404), https://docs.oyindonesia.com/
