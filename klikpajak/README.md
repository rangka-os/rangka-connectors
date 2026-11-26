# Mekari Klikpajak (research note)

## Status
Research note, no `connector.rk`. Checked 26 Nov 2026.

## What exists
Klikpajak is run by PT Jurnal Consulting Indonesia (Mekari), a DJP-appointed PJAP. KEP-545/PJ/2022 (21 Nov 2022) is
cited by its own pages and, per a search excerpt of DJP's company profile page, covers four services including
e-Faktur H2H (see `../coretax/README.md`; that page was unreachable on 26 Nov 2026). It sells an e-Faktur API (outgoing faktur and Coretax add-on
documents), an e-Bupot API (PPh 4(2), 15, 22, 23, 26), an e-Billing API (bulk billing codes) and an NPWP validation
API. Its pages describe the e-Faktur H2H product as an API link to DJP servers. The Mekari developer portal appears to hold docs: HMAC authentication
(https://developers.mekari.com/docs/kb/hmac-authentication/node) and a Klikpajak e-Faktur create-sales-invoice endpoint;
unreadable on 26 Nov 2026 (maintenance; it answered with the "We'll be right back" page on two attempts). The
klikpajak.id product pages send interested companies to sales. A Spec is written once the portal is readable.

## How to get access
Contact Mekari Klikpajak sales or the integrator programme (https://mekari.com/partnership/sistem-integrasi/); ask
for the API document, sandbox and webhook specification under an agreement.

## What the connector would do
Upload Rangka's faktur and bupot data, read back the faktur number / bupot number and status. Not written until the
documents exist.

## Sources
- https://developers.mekari.com/docs/kb/hmac-authentication/node (maintenance on 26 Nov 2026)
- https://klikpajak.id/efaktur-api/
- https://klikpajak.id/ebupot-api/
- https://klikpajak.id/ebilling-api/
- https://klikpajak.id/efaktur-host-to-host/
- https://klikpajak.id/blog/pjap-era-coretax/
