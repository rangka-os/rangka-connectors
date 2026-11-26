# Qasir (research note, no connector.rk)

## Status
Research note. No public API documentation or developer programme was found. No `connector.rk` (rule 3).

## What exists
- qasir.id (Qasir, an Android app plus a web back office for reports and outlets).
- The site and its FAQ mention no API, developer portal or webhooks. The "Kemitraan" page is about institutions
  (distributors, lenders, training partners) getting platform access, not system integration.
- The FAQ says GoFood and GrabFood orders do not enter Qasir automatically; QRIS payments are recorded in the app.
- Help centre: https://bantuan.qasir.id (not read; check it for report export steps).
- Search results named "Qasirku" or "Qasir" on GitHub are unrelated open-source projects.

## How to get access
Ask Qasir support or the business team (via https://www.qasir.id/kemitraan or the help centre) whether a merchant or partner
API exists. Nothing public says one does.

## What the connector would do
If an API is ever offered: `moka/` shape (two-day re-read poll of transactions per outlet, `list_outlets`, `list_items`).

## Mapping to rangka-apps `outlet_sales`
A staging pair `qasir_transaction` / `qasir_sale_line` would be needed if an API appears. Until then use the report export
through the generic `pos_sales_file` import (Tanggal, No struk, Jenis, SKU, Qty, Penjualan kotor, Diskon, Retur), one
outlet per file. That import is described as the template for any POS without its own import; it does not name Qasir, so
the export's columns must be mapped to those headers.

## Sources
- https://www.qasir.id
- https://www.qasir.id/kemitraan
