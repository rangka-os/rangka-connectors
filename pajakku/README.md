# Pajakku (research note)

## Status
Research note, no `connector.rk`. Checked 26 Nov 2026.

## What exists
PT Mitra Pajakku is a DJP-appointed PJAP (KEP-20/PJ/2005 and KEP-211/PJ/2022 per its own pages; the services each decree covers are unverified). Products: Tarra
e-Faktur (integrated with Coretax), e-Bupot Unifikasi and PPh 21/26, e-Meterai, KSWP (NPWP/NIK validation) and SIP.
"API Pajakku" connects ERP, payroll, POS and SCM; SFTP and DB-to-DB links also exist. Pajakku's article on API
types says its partner APIs are only for parties with an agreement. No public endpoint documentation was found.

## How to get access
marketing@pajakku.com, WhatsApp 081119119393, phone 0804 1501 501 (from its API integration article). Ask for the API
spec, sandbox and the callback or SFTP format.

## What the connector would do
Upload Rangka's faktur and bupot data (or the XML templates) and read back the faktur number, bupot number and status.
Not written until the documents exist.

## Sources
- https://pajakku.com/artikel/integrasi-api-djp-jenis-manfaat-bagi-perusahaan
- https://pajakku.com/artikel/daftar-lengkap-pjap-tahun-2025
- https://www.pajakku.com/
