# Coretax DJP: host-to-host access and PJAP (research note)

## Status
Research note, no `connector.rk` (the vendor connectors it points to are in their own folders). DJP publishes no public API for taxpayers to call Coretax. Machine access for
e-Faktur and e-Bupot goes through a PJAP (Penyedia Jasa Aplikasi Perpajakan), whose APIs are partner or sales gated
(see `onlinepajak/`, `klikpajak/`, `pajakku/`, and `pajakio/`, the one vendor whose API docs are public and readable). Checked 26 Nov 2026.

## What exists: can a taxpayer connect to Coretax host-to-host directly?
Not as far as DJP's public material shows.
- DJP's written guidance on issuing faktur pajak (Keterangan Tertulis KT-06, Feb 2025, pajak.go.id) names three
  channels: the Coretax DJP application, the e-Faktur Client Desktop application, and e-Faktur Host-to-Host through a
  PJAP. Client Desktop is restricted (not for PKP confirmed after 1 Jan 2025). H2H is listed only as a PJAP route. (Unverified: the KT-06 PDF returned 404 on 26 Nov 2026; the wording is from a search-result excerpt.)
- DJP's post-implementation update (KT-04/2025) raised the PJAP upload capacity from 21 to 50 faktur per minute,
  which again frames H2H as something PJAPs run on the taxpayer's behalf. (Unverified: KT-04 returned 404 on 26 Nov 2026; figures from a search excerpt.)
- DJP's own API work (DDTC, "Pakai API DJP, Hubungkan Coretax dengan Entitas Luar Kemenkeu") covers data exchange with
  government and institutional entities, not taxpayer self-service.
- A third-party article (Comarch) says high-volume taxpayers keep H2H or Desktop channels; that wording still means a
  PJAP for H2H. We found no DJP document offering a direct taxpayer API, and no public endpoint reference.
Treat "PJAP only" as the working answer, to confirm with a DJP account representative or KPP for a given taxpayer.

## What exists: PJAP registration (regulation)
- PER-5/PJ/2025 (in force 2 May 2025) replaces PER-11/PJ/2019 as amended by PER-10/PJ/2020. Under it DJP appoints
  PJAPs (Pasal 2) to provide five services (Pasal 2 ayat 2): taxpayer status validation (NPWP/NIK), electronic
  withholding slips (e-Bupot), the e-Faktur module, billing code creation, and electronic SPT submission. The older
  PER-10/PJ/2020 named "e-Faktur Host-to-Host" explicitly; PER-5/PJ/2025 says "e-Faktur module". Confirm the exact
  wording in the official text: https://pajak.go.id/en/node/116485
- Each PJAP holds a DJP decree (KEP) of appointment, and what a KEP covers must be stated per decree:
  - KEP-545/PJ/2022 (21 Nov 2022), PT Jurnal Consulting Indonesia (Mekari Klikpajak, Jurnal): per a search excerpt of
    DJP's company profile page (pajak.go.id/en/node/35973, unreachable on 26 Nov 2026) it lists four services including
    e-Faktur H2H. Klikpajak's own pages cite the same number for "Application Service Provider" status.
  - KEP-211/PJ/2022 (latest) and KEP-20/PJ/2005 (first), PT Mitra Pajakku: from Pajakku's own pages; the services each
    covers are unverified.
  - KEP-320/PJ/2020 was suggested as an earlier e-Faktur H2H decree for PT Jurnal Consulting Indonesia: not found in
    any source we could read; unverified, do not cite.
  - KEP-54/PJ/2025 (effective 12 Feb 2025) is reported (a Mekari-linked page) to reactivate e-Faktur Client Desktop and
    H2H for all PKP; unverified.
- No PMK was found that governs PJAP appointment itself; the PER (Director General regulation) is the instrument.
  Do not cite a PMK number for it without checking the official text.
- Official register: https://www.pajak.go.id/id/index-pjap (unreachable on 26 Nov 2026, HTTP 404; the list below
  comes from a PJAP vendor and must be checked against it).

## What exists: registered PJAPs (2025 list, updated May 2026, as published by Pajakku)
PT Mitra Pajakku (Pajakku); PT Nebula Surya Corpora; PT Achilles Advanced Systems; PT Bank Negara Indonesia (Persero)
Tbk; PT Bank Rakyat Indonesia (Persero) Tbk; PT Fintek Integrasi Digital; PT Garda Bina Utama; PT Hexa Sarana
Intermedia; PT Integral Data Prima (Ortax, product PajakExpress); PT Jurnal Consulting Indonesia (Mekari, Klikpajak
and Jurnal, KEP-545/PJ/2022 cited by Klikpajak); PT Prima Wahana Caraka; PT Sarana Prima Telematika.
Brand to entity mapping for OnlinePajak is not stated in the sources read; confirm on the DJP register.
Pajak.io (see `pajakio/`) is NOT on this list. Its docs say it is "one of the official partners" of DJP; its PJAP status is unconfirmed (it may work through a listed PJAP or hold its own appointment).

## How access is obtained, and what the connector would do
1. Today: file export. `rangka-apps/modules/coretax/print/coretax_faktur.xml` (TaxInvoiceBulk) and
   `coretax_bupot.xml` (BpuBulk) already produce the DJP upload templates; the owner uploads them in Coretax.
2. Next: a PJAP connector that uploads what Rangka already produces (the same XML, or the vendor's JSON equivalent)
   and reads back status and approval numbers (NSFP / nomor faktur, bupot number). Start with the vendor whose API
   docs are public and readable: `pajakio/` (Spec written, faktur create/status/PDF and bupot status), subject to
   confirming (or accepting the risk of) its unconfirmed PJAP status. OnlinePajak has a public portal nobody has been
   able to read (503 on 26 Nov 2026), so it waits for a re-check; Klikpajak's docs sit on the Mekari developer portal
   (in maintenance on 26 Nov 2026); Pajakku is agreement-gated.
3. Never hold the owner's Coretax login or signing certificate in Rangka; the PJAP holds the DJP relationship.

## Sources
DJP URLs marked (unreachable) returned HTTP 404 on 26 Nov 2026 and were read only through search excerpts.
- https://pajak.go.id/sites/default/files/2025-02/KT-06%20tentang%20Penerbitan%20Faktur%20Pajak_0.pdf (unreachable on 26 Nov 2026; DJP, channels)
- https://www.pajak.go.id/sites/default/files/2025-01/KT-04_2025%20Keterangan%20Tertulis%20-%20Pembaruan%20Informasi%20Pasca-Implementasi%20Coretax%20DJP-1.pdf (unreachable on 26 Nov 2026; DJP, PJAP capacity)
- https://pajak.go.id/en/node/116485 (unreachable on 26 Nov 2026; DJP, PER-5/PJ/2025)
- https://www.pajak.go.id/id/index-pjap (unreachable on 26 Nov 2026; DJP, PJAP register)
- https://pajakku.com/artikel/daftar-lengkap-pjap-tahun-2025 (PJAP list)
- https://pajakku.com/artikel/jenis-layanan-pjap-terbaru-berdasarkan-per-5pj2025 (five services)
- https://news.ddtc.co.id/berita/nasional/1813810/ada-pembaruan-sistem-pajak-djp-revisi-ketentuan-soal-pjap (revocation)
- https://news.ddtc.co.id/berita/nasional/1795036/pakai-api-djp-hubungkan-coretax-dengan-entitas-luar-kemenkeu
- https://ortax.org/pasca-implementasi-coretax-djp-sesuaikan-layanan-yang-wajib-disediakan-pjap
- https://klikpajak.id/blog/pjap-era-coretax/
- https://openapi-pajakio.readme.io/llms.txt (Pajak.io docs, readable)
- https://www.pajak.go.id/en/node/35973 (DJP company profile, KEP-545/PJ/2022; unreachable, search excerpt only)
