# LKPP e-Katalog and SPSE/INAPROC, research note

## Status
Research note only. No public seller API was found.

## What exists
- INAPROC (inaproc.id) is LKPP's platform. e-Katalog v6 runs at katalog.inaproc.id (in force from 1 January 2025). SPSE is moving to v.5 on INAPROC (June 2026 notice), with unified provider accounts.
- Provider workflows (catalogue product upload, offers, orders, delivery, BAST, invoicing) are done in the web UI.
- LKPP publishes a public dashboard at redash-e-katalog.lkpp.go.id (read-only analytics), data.inaproc.id, and PDF guides. e-Katalog v6 integrates with SAKTI and SIPD on the buyer side. Indonesia Corruption Watch publishes SPSE data in OCDS form (https://data.open-contracting.org/en/publication/101), which is a third-party copy, not an LKPP API.
- LKPP publishes dashboards (data.inaproc.id) and PDF guides. A third-party page claims inaproc.id offers no public API and blocks automated access; that is unofficial and unconfirmed. No official developer docs were found.

## How access is obtained
No API key route is published. Sellers register a penyedia account on INAPROC (LKPP circulars). Any programmatic access would need an agreement with LKPP.

## What the connector would do (if one opens)
- Sync catalogue products and prices from Rangka stock.
- Pull e-Katalog orders (paket) into sales orders.
- Update delivery status; reconcile payment.

## What Rangka can do today
- Enter e-Katalog orders as manual sales orders (reference field for the paket number), with the delivery note and invoice printed from rangka-apps in the BAST-friendly layout.
- Export the product list as a spreadsheet for manual or bulk upload through the INAPROC seller catalogue screen (follow the template the portal offers).

## Sources
- https://redash-e-katalog.lkpp.go.id
- https://data.open-contracting.org/en/publication/101
- https://katalog.inaproc.id and https://inaproc.id
- https://bantuan.inaproc.id/hc/id-id/article_attachments/11179407650319
- https://biropbj.kaltimprov.go.id/storage/file/Panduan Praktis Katalog Elektronik V6 - Penyedia.pdf
- https://ukpbj.rembangkab.go.id/content/files/2026/06/Surat-Dinas-Pendaftaran-Akun-Pelaku-Usaha-Pra-Perilisan-SPSE-v.5-INAPROC.pdf
- https://datarakyat-id.pages.dev/docs/lpse (unofficial, weak evidence)
