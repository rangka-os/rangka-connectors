# ovo (research note)

## Status
No `connector.rk`. OVO's documentation is public but its Push to Pay doc leaves out what a spec needs, and access is by contract only.

## What exists
- Push to Pay v1.7.1 (https://ovo.id/partner-integration/push-to-pay/tech-doc): POS style. Hosts `https://api.byte-stack.net/pos` (staging) and `https://api.ovo.id/pos`. All calls POST raw JSON, told apart by `type` and `processingCode` (inquiry 0100/050000, push 0200/040000, reversal 0400/040000, void 0200/020040, status 0100). Headers `app-id`, `random` (Unix seconds), `hmac` = HMAC-SHA256 over app-id + random + raw body. Fields such as `tid`, `mid`, `storeCode`, `merchantInvoice` (max 35), `referenceNumber` (max 999999), amount N..8 (whole rupiah), phone. Response code 00 means the balance was deducted. The page gives no per-operation path, no HMAC output encoding, and no webhook: the result comes in the response, a missing answer needs a mandatory reversal after 60 s (3 retries at 15 s). Void is same day only.
- SNAP Open API v1.0.8 (https://ovo.id/partner-integration/payment-api/tech-doc): hosts `app.byte-stack.net` and `apigw.ovo.id`; account binding, B2B and B2B2C tokens (RSA), `/OVOSNAP/v3.0/debit/payment-host-to-host`, `/debit/refund`, `/debit/status`. Needs RSA and HMAC-SHA512; the notification payload is not defined on the page.
- Other integration routes: https://ovo.id/partner-integration/dynamic-qris/integration-high-level.

## How to get access
Contract with OVO as a partner; app-id and key are issued by OVO, and production credentials only after a UAT sign-off (security checklist included). A small business normally takes OVO through an aggregator (Xendit, DOKU, Midtrans).

## What the connector would do
Push to Pay: `push_to_pay` (phone, invoice, amount), `reverse`, `get_status`, with the reversal timers handled by a flow (no webhook trigger exists). Needs the missing paths and the HMAC encoding confirmed with OVO first, and a long-held request (60 s) the kernel may not allow.

## Contract 0077 (request signing): what closed, what remains

The SNAP part of OVO (B2B and B2B2C tokens, per-request signatures) is unchanged and stays unspecified. Contract 0077 makes the
RSA token signature and the transaction line (`{request.digest_hex}`, `+07:00` timestamp) expressible, but the token fetch and
store, an action-level `sign:` and inbound verification are still missing (see `bca/README.md` for the full list).

## Sources
- https://ovo.id/partner-integration/push-to-pay/tech-doc, .../faq, .../integration-high-level, .../additional-guidance
- https://ovo.id/partner-integration/payment-api/tech-doc
