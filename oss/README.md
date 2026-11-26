# OSS RBA (NIB lookup), research note

## Status
Research note only. No `connector.rk`: no public, documented API for third parties was found.

## What exists
- OSS RBA (Online Single Submission, risk-based approach) is run by the Ministry of Investasi/BKPM as the OSS agency. It issues the NIB (Nomor Induk Berusaha) and business licences.
- It is integrated server-side with ministries and agencies (Kemendagri, Kemenkeu/DJP for NPWP sync, Kemenkumham, ATR/BPN). Those are government-to-government links.
- The portal for business owners is the web UI at oss.go.id. Searches turned up no developer portal, endpoint list, OpenAPI file or sandbox for outside parties.

## How access is obtained
Not published. The only route known is a formal integration request to the OSS agency (K/L integration team) through its official channels. Nothing found says private companies or software vendors are accepted. Do not scrape the portal.

## What the connector would do (if access ever opens)
- `get_nib`: look up a NIB by number and return business name, KBLI list, status, issue date.
- Trigger or poll for NIB or licence status changes.
For a vendor-onboarding flow in Rangka this would verify a supplier NIB.

## What Rangka can do today
- Keep NIB, KBLI and licence expiry as plain fields on the supplier or company card in rangka-apps; the owner copies them from the OSS portal (NIB PDF download).
- Attach the NIB PDF to the record and use a reminder flow for licence expiry.

## Sources
- https://oss.go.id (official portal; no developer section found)
- https://www.hukumonline.com/berita/a/begini-alur-dan-penerbitan-perizinan-berusaha-melalui-oss-rba-lt6491947d1628e (describes ministry integrations only)
- https://peraturan.go.id/files/bn271-2021.pdf (BKPM regulation naming BKPM as OSS agency)
