# Google Document AI

Read an invoice (Invoice Parser) or a receipt (Expense Parser) and return the fields found.

## Rule: a person decides
Parsed values come from a machine-learning model reading an image. They only pre-fill a draft (vendor bill, expense claim)
that a person checks and submits. No flow may book, pay or approve money from these outputs alone. Each entity carries a
`confidence` (0 to 1) so the form can highlight low values, and `text` lets the person compare with the source.

## Covers
- Actions `process_invoice` and `process_expense` (`processors.process`, online, one file as base64 in `rawDocument`).
- Output `entities` (list), `text`, `review_state`. Each entity: `type`, `mentionText`, `confidence`,
  `normalizedValue` (`text`, `moneyValue {currencyCode, units, nanos}`, `dateValue {year, month, day}`), `properties` (rows).
- Entity types for a vendor bill (Invoice Parser): `supplier_name`, `supplier_tax_id`, `supplier_address`, `invoice_id`,
  `invoice_date`, `due_date`, `purchase_order`, `currency`, `net_amount`, `total_tax_amount`, `total_amount`,
  `payment_terms`, `line_item` (properties `line_item/description`, `/quantity`, `/unit`, `/unit_price`, `/amount`).
- For an expense claim (Expense Parser): `supplier_name`, `receipt_date`, `purchase_time`, `currency`, `net_amount`,
  `total_tax_amount`, `tip_amount`, `total_amount`, `payment_type`, `line_item` (`/description`, `/amount`).
- Files: PDF, JPEG, PNG, TIFF, GIF, BMP, WebP. Online limit 15 pages (invoice), 10 pages (receipt). Quota 120 requests per
  minute per project per processor type in `us` and `eu`.
- No trigger: processing is synchronous.

## Setup for the owner
1. Google Cloud: enable the Document AI API, create a processor of type Invoice Parser and/or Expense Parser (note its
   location, `us` or `eu`, and its ID). Fill "Lokasi prosesor" and "ID prosesor ..." in the connector's auth fields (they are owner-entered values).
2. Billing is per page. Create an OAuth client (Credentials), get the first access and refresh token with scope
   `https://www.googleapis.com/auth/cloud-platform` (`access_type=offline`) and paste them with the client ID and secret.
   The caller needs `documentai.processors.processOnline` (role Document AI API User).
3. Tokens are refreshed by the kernel at `https://oauth2.googleapis.com/token`.

## Needs from the kernel
- The consent flow and a service-account JWT are not run by the kernel: the owner pastes the first tokens.
- Only `us` and `eu` hosts are in `hosts:`. A single-region location (for example `asia-south1`, host
  `asia-south1-documentai.googleapis.com`) needs its host added first.
- The file must reach the action as base64 text; the flow has to produce it from the stored file. A kernel step that
  turns an attachment into base64 would remove that gap (to confirm).
- Picking one entity by type (for example `total_amount`) from `entities` is done in the flow; the connector returns the list.

## UU PDP
Invoices and receipts can hold names, addresses and tax IDs (personal data under UU 27/2022). Google processes them in the
processor's region: choose it knowingly, send only the document needed, and do not copy the full `text` into logs.

## Sources
- https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/projects.locations.processors/process
- https://docs.cloud.google.com/document-ai/docs/send-request
- https://docs.cloud.google.com/document-ai/docs/processors-list
- https://docs.cloud.google.com/document-ai/docs/file-types
- https://docs.cloud.google.com/document-ai/quotas
- https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/Document
