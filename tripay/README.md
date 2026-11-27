# TriPay

Closed-payment transactions through TriPay (https://tripay.co.id): virtual accounts, QRIS and convenience stores, a status
check, and the `payment_status` callback.

| | |
|---|---|
| Triggers | `payment_status` (PAID, FAILED, EXPIRED, REFUND) |
| Actions | `create_transaction`, `get_detail` |
| Status | Spec (no account used; fixtures are synthetic) |

## Setup (owner)

1. Daftar di tripay.co.id, buat merchant, lalu buka Merchant > Opsi > API. Salin **API key**, **Private key** dan **kode merchant**.
   Sandbox punya kredensial sendiri (Simulator).
2. Di halaman Merchant TriPay isi URL callback: `https://<situs>/hooks/<org>/tripay/payment_status`.
   Whitelist IP TriPay `95.111.200.230` bila situs memakai daftar IP.
3. Callback diperiksa kernel: header `X-Callback-Signature` = HMAC-SHA256 dari body mentah dengan Private key.
   Karena seluruh body ditandatangani, tidak ada panggilan konfirmasi.

Flow yang mencatat uang dimulai dengan `if: event.paid`, memakai `gateway_ref` (reference TriPay) sebagai kunci idempotensi
dan `external_id` (nomor faktur). Percobaan kedua untuk faktur yang sama memakai `attempt: 2` dan menjadi `<nomor>~2`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-sandbox`; production uses `api`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Request signing in the body: `create_transaction` needs a body field `signature` = hex HMAC-SHA256(`merchant_code + merchant_ref
  + amount`, private key). The 0.5 kernel signs in a header only (`experimental.sign`).
- Form-encoded request body: TriPay's examples send `transaction/create` as `application/x-www-form-urlencoded`
  (`http_build_query`); the docs show no JSON body (`experimental.body_format`). `get_detail` (GET, Bearer key) needs neither.

## Sources

- https://tripay.co.id/developer (Request Transaksi, Detail Transaksi, Callback, Pembuatan Signature), read 26 Nov 2026
