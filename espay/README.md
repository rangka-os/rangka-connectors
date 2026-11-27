# ESPay

Status today: the supported actions that run are none until the kernel gains the asymmetric X-SIGNATURE: `create_qris` and
`create_payment_page` (SNAP JSON) are declared under `actions:` but need it (see below). Non-SNAP `create_va` (send invoice,
dynamic virtual account) and `get_status` take form-urlencoded bodies only (Espay documents no JSON variant), so they
are under `experimental.actions`, declared with `request.encoding: form` (rangka-os contract 0083). They still cannot run: every request needs the computed `rq_uuid`, `rq_datetime` and the upper-cased `##`-joined SHA-256 `signature` body field, which 0.5 cannot compute. Trigger `payment_notified` (Espay's Payment URL) cannot receive
form bodies yet.

## Setup (owner)
1. Get `comm_code` and the signature key from the Espay team; register the Payment URL in the Espay Sandbox Portal: `/hooks/<org>/espay/payment_notified`.
2. Fill `comm_code`, and `signature_key`. The environment sets `api_host` and `status_host` (the legacy status page names `sandbox-api.espay.id` and `api.espay.id`; confirm the production status host with Espay).
3. Invoice numbers sent as `external_id` must be alphanumeric (A-Z, 0-9, at most 20).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-api.espay.id`, `sandbox-api.espay.id`; production uses `api-merchant.espay.id`, `api.espay.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Money semantics
`gateway_ref` and `external_id` are Espay's `order_id`. The notification signature is not checkable in 0.5 and the status check is a POST, so `paid`/`refunded` are `false == true` (rule 11). Amounts are whole rupiah (`paid_amount`; raw text in `paid_amount_raw`). Flows would take money from `get_status` (experimental, not runnable yet) (`paid` when `tx_status` is `S`), which is UNVERIFIED against the current docs (below). From attempt 2 `create_va` sends `update=Y` for the same order.

## Needs from the kernel
- Form request bodies are covered by contract 0083 (`request.encoding: form`, already declared on `create_va` and `get_status`). The remaining blocker for both is the computed signature fields below; they stay under `experimental.actions` until it exists.
- Form-urlencoded webhook bodies. Espay posts form fields; the kernel's webhook reader is JSON only (`kernel/internal/connectors/webhook.go` `json.Unmarshal` answers 400, `bodysig.go` `decodeSigned` is JSON only), so `payment_notified` cannot receive a real notification until the kernel decodes form bodies. The fixtures are JSON of the fields.
- Asymmetric X-SIGNATURE, X-TIMESTAMP and X-EXTERNAL-ID for `create_qris` and `create_payment_page` (`experimental.sign_snap`; the string to sign is on Espay's "Asymmetric Signature" page, not read).
- Computed request fields: `rq_uuid`, `rq_datetime` and `signature` = SHA-256 of the upper-cased `##key##...##` string (`experimental.request_signature`); form-urlencoded bodies.
- Webhook verification with that signature (needs upper-casing before the hash) and a computed JSON answer with its own signature, `reconcile_id` and `reconcile_datetime` (`experimental.verify`).
- `confirm:` with a POST action.

## Sample (create_va and get_status, not fixtures)
Responses of the moved actions, kept from the former fixtures:

create_va (response):
```json
{
 "rq_uuid": "fbd39734-0000-0000-0000-000000000007",
 "rs_datetime": "2026-11-26 10:06:16",
 "error_code": "0000",
 "error_message": "",
 "va_number": "8920800679171597",
 "expired": "2026-11-27 10:06:16",
 "description": "Invoice INV202600007",
 "total_amount": "755000.00",
 "amount": "750000.00",
 "fee": "5000.00"
}
```

create_va_duplicate (response):
```json
{
 "rq_uuid": "fbd39734-0000-0000-0000-000000000008",
 "rs_datetime": "2026-11-26 10:06:17",
 "error_code": "0014",
 "error_message": "Duplicate Order ID"
}
```

get_status (response):
```json
{
 "rq_uuid": "baefa025-0000-0000-0000-000000000007",
 "rs_datetime": "2026-11-26 10:14:00",
 "error_code": "0000",
 "error_message": "",
 "comm_code": "SGWCONTOH",
 "tx_id": "SG31516158283435J",
 "order_id": "INV202600007",
 "ccy_id": "IDR",
 "amount": "750000",
 "tx_status": "S",
 "tx_reason": "",
 "tx_date": "2026-11-26",
 "created": "2026-11-26 10:06:16",
 "expired": "2026-11-27 10:06:16",
 "bank_name": "BANK CONTOH",
 "product_name": "BCA ATM",
 "product_value": "",
 "payment_ref": "338746162U313G",
 "merchant_code": "01"
}
```

get_status_expired (response):
```json
{
 "rq_uuid": "baefa025-0000-0000-0000-000000000008",
 "rs_datetime": "2026-11-26 10:14:00",
 "error_code": "0000",
 "error_message": "",
 "comm_code": "SGWCONTOH",
 "tx_id": "SG31516158283436J",
 "order_id": "INV202600009",
 "ccy_id": "IDR",
 "amount": "125000",
 "tx_status": "EX",
 "tx_reason": "",
 "tx_date": "2026-11-25",
 "created": "2026-11-25 09:00:00",
 "expired": "2026-11-25 10:00:00",
 "bank_name": "BANK CONTOH",
 "product_name": "BCA ATM",
 "product_value": "",
 "payment_ref": "",
 "merchant_code": "01"
}
```

## Notes
- docs.espay.id was down (HTTP 522) during research; pages were read from web.archive.org copies: the 2026 captures (11 Aug 2026 for the virtual account, QRIS and host-to-host pages) and, for the legacy kit pages (signature, check status), the capture of 17 Nov 2025.
- `get_status` is UNVERIFIED against current docs. It rests on the legacy kit page (`sandbox-kit.espay.id/.../checkps.php`), whose production host is `api.espay.id` (path `/rest/merchant/status`) while send invoice is on `api-merchant.espay.id`, hence the separate `status_host` environment value. That page sends the request id as `uuid`, while every other Espay call (and the response) uses `rq_uuid`: check it in the sandbox before trusting `paid`. The current docs list a SNAP "Inquiry Status" page (`api-opsional/snap/inquiry-status`) that could not be read.
- QRIS payments: the QRIS page says the merchant must provide Inquiry and Payment callbacks; the generic Payment Notification page is the only payment callback page read, so QRIS payments are assumed to arrive there (not confirmed). `get_status` by order id is likewise not confirmed to cover SNAP QRIS.
- `create_payment_page`: the archived request table is flat, so the nesting of `payOptionDetails` follows the sample names only (UNVERIFIED).
- Two Espay pages disagree on the notification content type (JSON header, form samples).

## Contract 0077 (request signing): what closed, what remains

The SNAP BI calls (`create_qris`, `create_payment_page`) sign every request asymmetrically (`experimental.sign_snap`). Contract 0077
makes an RSA request signature expressible (`rsa-sha256`, `{request.digest_hex}`, `timestamp_offset`), but Espay's string to sign
is on the "Asymmetric Signature" page, which was not read, so nothing moved. Read it, then write it as `auth.sign` only if it
has no token step and fits one rule for every action (the hash-based `signature` of the older calls does not: it is a body field).
The form-urlencoded webhook and the computed answer are unchanged gaps.

## Sources
https://docs.espay.id/pembayaran/direct-api/non-snap/virtual-account/en/, https://docs.espay.id/api-opsional/non-snap/payment-notification/en, https://docs.espay.id/pembayaran/direct-api/snap/qris/en/, https://docs.espay.id/pembayaran/direct-api/snap/payment-host-to-host/en/, https://sandbox-kit.espay.id/docs/v2/docespay/en/signaturepg.php, https://sandbox-kit.espay.id/docs/v2/docespay/en/checkps.php
