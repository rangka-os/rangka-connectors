# BPJS Ketenagakerjaan (SIPP upload), research note

## Status
Research note only. No public API. The channel is the SIPP Online web portal with Excel template uploads.

## What exists
- SIPP Online (sipp.bpjsketenagakerjaan.go.id) is the employer portal. Employers register workers, report wages, and mark inactive workers there.
- Bulk functions take a template downloaded from the portal (Excel, `.xls`/`.xlsx`): "Tambah Massal" (Upload Tenaga Kerja Baru), "Upload Upah", "Upload TK NA" (inactive workers). Failed rows return a "Gagal Upload" reason; fix and "Upload Ulang". Secondary sources say NIK is validated automatically (reportedly against Dukcapil); unconfirmed.
- SIPP reporting forms are named F1A, F1B (new/registration reports), F2A and F2 (changes and wage reports); the template download in SIPP also carries a Master Jabatan sheet (job-title codes) that new-worker rows refer to. Names are from secondary sources; confirm against a downloaded template.
- The exact column layout is not published as a document. Only partial lists in secondary sources:
  - New worker: NIK, name, date of birth, gender, position, wage, start date (Liputan6).
  - Upload Upah: NIK, KPJ number, worker code, full name, date of birth, wage, month/year (Gadjian).
  - Bank correction: Nama_Bank, Kode_Bank, Nomor_Rekening, Nama_Rekening (BPJS 2020 manual).
  These are not authoritative and may be outdated. "e-Dabu" was not found in any source.

## How access is obtained
The employer registers a SIPP account (PIC), then downloads the current templates from the logged-in portal. That is the only authoritative source for column names, order and formats.

## What the connector would do
Nothing; there is no API to call. Upload is manual.

## What Rangka can do today
- Owner module: `rangka-apps/modules/payroll` (payslip with `bpjs_base`, `jkk`, `jkm`, `jht_*`, `jp_*`; `payroll_profile` with `bpjs_tk_no`, `bpjs_tk`, `bpjs_jp`, NIK identity).
- Add a print/export format for the Upload Upah sheet per payroll run, one row per payslip with `bpjs_tk`: NIK, KPJ number (`bpjs_tk_no`), name, date of birth, wage (`bpjs_base`), period. Do this only after copying the real header row from a template downloaded by an actual SIPP user, so the column names and order match exactly.
- Same for new-worker and inactive-worker sheets from the workforce worker card.

## Sources
- https://www.bpjsketenagakerjaan.go.id/artikel/18900/artikel-mengenal-sipp-online-bpjs-ketenagakerjaan-dan-cara-daftarnya.bpjs
- https://www.gadjian.com/blog/2022/08/19/panduan-cara-daftar-sipp-bpjs-ketenagakerjaan/
- https://www.liputan6.com/bisnis/read/6049998/simak-panduan-mengisi-sipp-bpjs-ketenagakerjaan
- https://ujicoba.bpjsketenagakerjaan.go.id/assets/uploads/formulir/Formulir_2_BPJS_Ketenagakerjaan.pdf
