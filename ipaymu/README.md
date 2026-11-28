# iPaymu

Payments through iPaymu API v2 (https://docs.ipaymu.com): Direct Payment for virtual account, QRIS, e-wallet and convenience
store channels, a transaction check, and the payment callback.

| | |
|---|---|
| Triggers | `payment_notified` |
| Actions | `create_payment`, `check_transaction` |
| Status | Spec (no account used; fixtures are synthetic) |

## Setup (owner)

1. Daftar di sandbox.ipaymu.com (uji) atau my.ipaymu.com (produksi), buka menu Integrasi, salin **VA** dan **API key**.
   Produksi membutuhkan verifikasi, IP server tetap dan domain terdaftar (docs: Domain & IP).
2. `notify_url` dikirim di setiap `create_payment`: `https://<situs>/hooks/<org>/ipaymu/payment_notified`. iPaymu mengulang
   bila tidak dijawab HTTP 200.
3. Callback belum bisa diverifikasi kernel, jadi `payment_notified` selalu mengirim `paid` dan `refunded` = false (aturan 11).
   Flow mengambil uang dari `check_transaction` (`paid`, `refunded`, `paid_amount`) memakai `gateway_ref`; callback hanya pemicu.
   Ekspresi aslinya ada di `experimental.flags` (berhasil dan bukan `is_refund` = paid; `is_refund` = refunded).

## Needs from the kernel

- Nothing for request signing: `auth.sign` (contracts 0077 and 0087) sends headers `va`, `timestamp` (`{request.timestamp_compact}`,
  written in +07:00; the docs name no time zone, confirm on the sandbox) and `signature` = hex HMAC-SHA256 over
  `METHOD:VA:lower-hex SHA-256 of the body:API key`. The docs' formula for a GET (JSON-stringified query) is not covered;
  both actions here are POSTs.
- Callback verification: `X-Signature` is an HMAC-SHA256 (key: merchant VA) over the callback fields sorted A-Z and
  serialized as JSON with `/` escaped as `\/` (`experimental.verify`). Not expressible in 0.5; do not expose the hook on a
  public site before it lands.

## Open questions

- Production host: the pages read show only `sandbox.ipaymu.com`; `api_host` is taken from the Integration menu.
- Field types in the callback (strings or numbers) are inferred from the docs' sample (mostly strings); `paid` uses
  `status == 'berhasil'` so it does not depend on them. QRIS payment data in the Direct Payment answer is read from
  `PaymentNo` only; the docs name no QR field.

## Sources

- https://docs.ipaymu.com/en/docs/signature, /docs/payment/direct-payment, /docs/callback, /docs/transaction/check-transaction, read 26 Nov 2026
