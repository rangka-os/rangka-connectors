# Faspay

Faspay Business debit transaction API (JSON flavour, https://docs.faspay.co.id): Post Data Transaction for a payment page of
one channel (virtual account, e-wallet, retail, internet banking), Inquiry Payment Status, and Payment Notification.
SNAP, Xpress, Billing, credit card and SendMe are not covered.

| | |
|---|---|
| Triggers | `payment_notified` |
| Actions | `create_payment`, `get_status` |
| Status | Spec (no account used; fixtures are synthetic) |

## Setup (owner)

1. Faspay mengirim kode merchant, user ID dan password setelah aktivasi, dan mendaftarkan URL notifikasi Anda:
   `https://<situs>/hooks/<org>/faspay/payment_notified`. Isi `api_host` (sandbox: `debit-sandbox.faspay.co.id`; produksi
   dari Faspay) dan whitelist IP sesuai halaman Whitelist IP di dokumentasi.
2. `create_payment` mengembalikan `payment_url`; pelanggan membayar di halaman Faspay (nomor VA tampil di sana).
3. Jumlah di Faspay punya dua desimal tersirat (Rp 10.000 ditulis 1000000): `create_payment` menerima rupiah utuh dan mengirim x100;
   `paid_amount_raw` dan `bill_total_raw` dikembalikan apa adanya dari Faspay.
4. Kernel belum bisa memeriksa notifikasi, jadi `payment_notified` selalu mengirim `paid` dan `refunded` = false (aturan 11).
   Flow mengambil status dari `get_status` (`paid`, `refunded`) memakai `gateway_ref` = `bill_no:trx_id`. Ekspresi asli ada di
   `experimental.flags` (kode 2 = paid, kode 4 = refunded).
5. **Jumlah tidak dijamin oleh Faspay.** Signature notifikasi hanya mencakup `bill_no` dan `payment_status_code`, dan jawaban
   inquiry tidak memuat jumlah sama sekali. Status "sukses" membuktikan tagihan terbayar, bukan berapa nilainya. Mitigasi:
   whitelist IP Faspay untuk sumber notifikasi, dan flow membandingkan dengan total faktur Rangka sendiri (jumlah yang dikirim
   saat `create_payment`), bukan dengan jumlah di notifikasi.
6. Jumlah di notifikasi dikirim sebagai `paid_amount_raw` dan `bill_total_raw`, satuan Faspay (x100); bahasa ekspresi belum punya
   pembagian, jadi tidak ada kolom rupiah utuh.

## Needs from the kernel

- Request signing in the JSON body: `sha1(md5(user_id + password + bill_no))` (sha1 over the md5 hex text) for both calls
  (`experimental.sign`).
- Notification verification: `sha1(md5(user_id + password + bill_no + payment_status_code))` in the body field `signature`
  (the 0.5 body-field signature is a single plain hash), plus a `confirm` with a POST action (`get_status`) because
  trx_id, amounts and date are unsigned (`experimental.verify`).
- A webhook answer body: Faspay retries 3 times until it gets `{response: "Payment Notification", trx_id, merchant_id, bill_no,
  response_code: "00", response_desc: "Success", response_date}`.

## Open questions

- Production host and exact payment-channel codes for QRIS: not in the pages read (the channel list is per merchant, via
  Payment Channel Inquiry, not wrapped here).
- Whether `~` is accepted in `bill_no` for a second attempt (the docs say alphanumeric, 32).

## Sources

- https://docs.faspay.co.id/merchant-integration/api-reference-1/debit-transaction/post-data-transaction
- .../inquiry-payment-status, .../payment-notification, .../reference/payment-channel-code, read 26 Nov 2026
