# Duitku

Payments through Duitku (https://www.duitku.com): one inquiry call for virtual account, QRIS, e-wallet, retail and card
channels; a status check; and the payment callback.

| | |
|---|---|
| Triggers | `payment_notified` |
| Actions | `create_invoice`, `get_status` |
| Status | Spec (no account used; fixtures are synthetic) |

## Setup (owner)

1. Di dashboard Duitku buat proyek; salin **kode merchant** (diawali D) dan **API key**. Sandbox dan produksi berbeda.
  
2. `callback_url` dikirim di setiap `create_invoice`: `https://<situs>/hooks/<org>/duitku/payment_notified`.
   Duitku mengirim POST berformat form dan mengulang sampai 5 kali bila tidak dijawab HTTP 200. IP pengirim ada di dokumentasi Duitku.
3. `resultCode` di callback tidak ditandatangani (hanya `merchantCode`, `amount`, `merchantOrderId`) dan kernel belum bisa
   memeriksa callback, jadi `payment_notified` selalu mengirim `paid` dan `refunded` = false (aturan 11). Flow memanggil
   `get_status` dan hanya mencatat uang bila `paid` dan `paid_amount` cocok. Ekspresi asli ada di `experimental.flags`. Jangan
   memanggil `get_status` berulang (Duitku memblokir sekitar satu jam).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox.duitku.com`; production uses `passport.duitku.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Request signing in the JSON body (HMAC-SHA256 hex with the API key): `create_invoice` over `merchantCode + merchantOrderId +
  paymentAmount`, `get_status` over `merchantCode + merchantOrderId` (`experimental.sign`).
- A webhook with a form-urlencoded body and an HMAC body signature over `merchantCode + amount + merchantOrderId` (the 0.5
  body-field signature is a plain hash of a JSON body).
- `confirm` with a POST action: `get_status` is a signed POST, `confirm` takes a GET action (`experimental.verify`).

Duitku documents no refund callback; `refunded` is a constant false (also in `experimental.flags`: nothing to read).

## Sources

- https://docs.duitku.com/api/en/ (Request Transaction, Callback, Check Transaction, Payment Method), read 26 Nov 2026
