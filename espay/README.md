# ESPay

Non-SNAP `create_va` (send invoice, dynamic virtual account), SNAP `create_qris` (QR MPM) and `create_payment_page`
(payment host to host: Espay checkout page, e-wallet and other redirect methods), `get_status`, trigger
`payment_notified` (Espay's Payment URL). The SNAP calls need an asymmetric X-SIGNATURE (see below).

## Setup (owner)
1. Get `comm_code` and the signature key from the Espay team; register the Payment URL in the Espay Sandbox Portal: `/hooks/<org>/espay/payment_notified`.
2. Fill `comm_code`, `signature_key`, `api_host` (`sandbox-api.espay.id` or `api-merchant.espay.id`) and `status_host` (the legacy status page names `sandbox-api.espay.id` and `api.espay.id`; confirm with Espay).
3. Invoice numbers sent as `external_id` must be alphanumeric (A-Z, 0-9, at most 20).

## Money semantics
`gateway_ref` and `external_id` are Espay's `order_id`. The notification signature is not checkable in 0.5 and the status check is a POST, so `paid`/`refunded` are `false == true` (rule 11). Amounts are whole rupiah (`paid_amount`; raw text in `paid_amount_raw`). Flows take money from `get_status` (`paid` when `tx_status` is `S`), which is UNVERIFIED against the current docs (below). From attempt 2 `create_va` sends `update=Y` for the same order.

## Needs from the kernel
- Form-urlencoded webhook bodies. Espay posts form fields; the kernel's webhook reader is JSON only (`kernel/internal/connectors/webhook.go` `json.Unmarshal` answers 400, `bodysig.go` `decodeSigned` is JSON only), so `payment_notified` cannot receive a real notification until the kernel decodes form bodies. The fixtures are JSON of the fields.
- Asymmetric X-SIGNATURE, X-TIMESTAMP and X-EXTERNAL-ID for `create_qris` and `create_payment_page` (`experimental.sign_snap`; the string to sign is on Espay's "Asymmetric Signature" page, not read).
- Computed request fields: `rq_uuid`, `rq_datetime` and `signature` = SHA-256 of the upper-cased `##key##...##` string (`experimental.request_signature`); form-urlencoded bodies.
- Webhook verification with that signature (needs upper-casing before the hash) and a computed JSON answer with its own signature, `reconcile_id` and `reconcile_datetime` (`experimental.verify`).
- `confirm:` with a POST action.

## Notes
- docs.espay.id was down (HTTP 522) during research; pages were read from web.archive.org copies: the 2026 captures (11 Aug 2026 for the virtual account, QRIS and host-to-host pages) and, for the legacy kit pages (signature, check status), the capture of 17 Nov 2025.
- `get_status` is UNVERIFIED against current docs. It rests on the legacy kit page (`sandbox-kit.espay.id/.../checkps.php`), whose production host is `api.espay.id` (path `/rest/merchant/status`) while send invoice is on `api-merchant.espay.id`, hence the separate `status_host`. That page sends the request id as `uuid`, while every other Espay call (and the response) uses `rq_uuid`: check it in the sandbox before trusting `paid`. The current docs list a SNAP "Inquiry Status" page (`api-opsional/snap/inquiry-status`) that could not be read.
- QRIS payments: the QRIS page says the merchant must provide Inquiry and Payment callbacks; the generic Payment Notification page is the only payment callback page read, so QRIS payments are assumed to arrive there (not confirmed). `get_status` by order id is likewise not confirmed to cover SNAP QRIS.
- `create_payment_page`: the archived request table is flat, so the nesting of `payOptionDetails` follows the sample names only (UNVERIFIED).
- Two Espay pages disagree on the notification content type (JSON header, form samples).

## Sources
https://docs.espay.id/pembayaran/direct-api/non-snap/virtual-account/en/, https://docs.espay.id/api-opsional/non-snap/payment-notification/en, https://docs.espay.id/pembayaran/direct-api/snap/qris/en/, https://docs.espay.id/pembayaran/direct-api/snap/payment-host-to-host/en/, https://sandbox-kit.espay.id/docs/v2/docespay/en/signaturepg.php, https://sandbox-kit.espay.id/docs/v2/docespay/en/checkps.php
