# Winpay

**Request signing runs through `auth.sign` (`rsa-sha256`); requires the rangka-os release that carries contract 0077.**
Callback verification is still missing, so the three triggers stay unverified (rule 11).

SNAP BI: virtual account (`create_va`, `get_status`), dynamic QRIS MPM (`create_qris`, `get_qris_status`) and e-wallet
SC/OVO/DANA/SPAY (`create_ewallet`, `get_ewallet_status`), with triggers `payment_notified` (VA, service 25),
`qris_notified` (52) and `ewallet_notified` (56). Modern retail and card APIs exist at Winpay and are not covered yet.

## Setup (owner)
1. In the Winpay dashboard get your client key (`X-PARTNER-ID`), create an RSA key pair, register the public key with Winpay, and ask Winpay for its public key (sent by e-mail; needed to verify callbacks).
2. Fill `partner_id`, `private_key`, `winpay_public_key`, and `channel_id`.
3. Register the callback URLs `/hooks/<org>/winpay/payment_notified` (VA), `/qris_notified` and `/ewallet_notified` with Winpay. Winpay posts to `{url}/v1.0/transfer-va/payment` (QRIS `/v1.0/qr/qr-mpm-notify`, e-wallet `/v1.0/debit/notify`) and expects `{"responseCode":"2002500","responseMessage":"Successful"}`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-snap.winpay.id`; production uses `snap.winpay.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Money semantics
`gateway_ref` is `trxId` (our number, `<invoice>_<attempt>` from the second VA); `external_id` is the invoice. The callback cannot be verified by the 0.5 kernel, so `paid` and `refunded` are `false == true` (rule 11); amounts are whole rupiah (`paid_amount`, raw text in `paid_amount_raw`). Flows take money from `get_status` (`paid` when `paymentFlagStatus` is `00`).

QRIS and e-wallet callbacks carry `latestTransactionStatus` (00 success, 04 refunded, ...), exposed raw as `status`; `paid`/`refunded` are `false == true` for all three triggers until verified. Note on `channel`: no Winpay answer has a top-level `channel`; it is in `virtualAccountData.additionalInfo` (create_va), in the top-level `additionalInfo` (VA status) and in `additionalInfo` of the callbacks (the VA callback also has none at all in status terms), so each output reads its own path.

## Needs from the kernel
- Closed by contract 0077: RSA signing of every request. Winpay is "Asymmetric Without Get Token" (no access token), and each
  call is a POST with a JSON body, so one `auth.sign` covers all actions: `X-SIGNATURE` = base64(SHA256withRSA(private key,
  `METHOD:path:lowercase-hex-SHA-256(body):X-TIMESTAMP`)), `X-TIMESTAMP` in `+07:00`, `X-EXTERNAL-ID` from `{request.id}`.
  `X-EXTERNAL-ID` is a UUID from `{request.id}` (36 characters, the SNAP BI maximum). Winpay's page shows a numeric example
  (`1653199760`) and says it may not repeat on the same day, with no numeric rule: confirm in the sandbox. If the sandbox refuses it, the connector needs a numeric per-day id placeholder.
- Still open: RSA verification of the callback with Winpay's public key (`experimental.verify`, inbound RSA is out of scope of
  0077) and the fixed JSON answer; open point: the signed path is the one Winpay called, not `/hooks/...`.
- `confirm:` with a POST action (`get_status` is a POST).

## Sources
https://docs.winpay.id/en/payments/snap-api/overview, /signature-generation, /signature-callback-validation, /virtual-account, /qris, /ewallet
