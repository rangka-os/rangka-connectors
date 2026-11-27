# NICEPAY

Checkout API (redirect flow): `create_checkout` registers an order and returns the NICEPAY payment page URL
(`paymentURL?tXid=...`, all channels the account has: virtual account, e-wallet, QRIS, convenience store);
`get_status` is the inquiry. Trigger `payment_notified` receives the push to `dbProcessUrl`.

## Setup (owner)
1. Register at NICEPAY and get your `iMid` and `merchantKey` (Merchant Back Office > Profile > Merchant Data > tab Other). Sandbox: iMid `IONPAYTEST`, payments are paid automatically.
2. Fill `imid` and `merchant_key`.
3. Webhook URL to register as `dbProcessUrl` (pass it as `notify_url`): `/hooks/<org>/nicepay/payment_notified`. NICEPAY pushes from 103.20.51.33, 103.20.51.34 and 18.98.96.50 (production).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `dev-services.nicepay.co.id`; production uses `services.nicepay.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Money semantics
`gateway_ref` is `tXid`; `external_id` is the invoice number (`<number>_<attempt>` from the second registration). The kernel checks `merchantToken` (SHA-256 of iMid + tXid + amt + merchantKey), but only tXid and amt are signed. The status (0 deposit, 1 reversal) is not, and the inquiry is a POST that `confirm:` cannot call, so the trigger emits `paid` and `refunded` as `false == true` (rule 11). Flows take money from `get_status` (`paid`) using `gateway_ref`, the order reference and the amount.

## Needs from the kernel
- Computed body fields on every request: `timeStamp` and `merchantToken` = SHA-256(timeStamp + iMid + referenceNo + amt + merchantKey) (`experimental.request_token`). Until then no action can be called.
- `confirm:` with a POST action (`experimental.confirm`), then `paid`/`refunded` come from `experimental.emit_when_confirmed`.
- Form-urlencoded webhook bodies. NICEPAY posts `key=value` fields; the kernel's webhook reader is JSON only (`kernel/internal/connectors/webhook.go` `json.Unmarshal` answers 400, and `bodysig.go` `decodeSigned` is JSON only), so `payment_notified` cannot receive a real notification until the kernel decodes form bodies (for the body-field signature too). The fixtures are JSON of the fields.

## Sources
https://docs.nicepay.co.id/en/nicepay-api-checkout (authentication, registration, payment, status inquiry, notification, codes pages under it).
