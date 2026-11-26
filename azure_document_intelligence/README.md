# azure_document_intelligence: Azure AI Document Intelligence

Read an invoice (`prebuilt-invoice`) or a receipt (`prebuilt-receipt`) and return the fields found. Status: **Spec, every
action experimental** (`actions:` is empty). Nothing here runs until the kernel gains the features below.

## Rule: a person decides
Parsed values come from a machine-learning model reading an image. They only pre-fill a draft (vendor bill, expense claim)
that a person checks and submits. No flow may book, pay or approve money from these outputs alone. Each field carries a
`confidence` (0 to 1) so the form can highlight low values, and `content` (the text as printed) lets the person compare
with the source.

## What it would cover (experimental)

| | Name | Azure API (2024-11-30) |
| --- | --- | --- |
| Action | `analyze_invoice {content_base64 or url, pages, locale}` | `POST /documentintelligence/documentModels/prebuilt-invoice:analyze`, body `{base64Source}` or `{urlSource}` |
| Action | `analyze_receipt {content_base64 or url}` | same with `prebuilt-receipt` |
| Action | `get_analyze_result {model, result_id}` | `GET /documentintelligence/documentModels/{model}/analyzeResults/{resultId}` |

Invoice fields: `VendorName`, `VendorTaxId`, `InvoiceId`, `InvoiceDate`, `DueDate`, `PurchaseOrder`, `PaymentTerm`,
`SubTotal`, `TotalTax`, `InvoiceTotal`, `AmountDue`, `Items[]`. Receipt: `MerchantName`, `TransactionDate`, `Subtotal`,
`TotalTax`, `Tip`, `Total`, `Items[]`. Money fields are `valueCurrency {amount, currencyCode}`.

## Why nothing runs

- **The result id cannot be reached.** Analyze answers `202` with an empty body; the id of the job is only in the
  `Operation-Location` response header (`.../analyzeResults/<uuid>?api-version=...`). The request has no field to choose
  that id, and the kernel cannot read response headers (the same gap as `google_drive`'s resumable upload). There is no
  synchronous call and no webhook. Without the id the poll cannot be made, so the paid analyze call would be lost.
  `get_analyze_result` is a plain GET but has nothing to feed its `result_id`.
- **Per-resource host.** `https://<resource>.cognitiveservices.azure.com` is per resource (same gap as `infobip`): `hosts:`
  needs a wildcard or an auth-derived host.

## Needs from the kernel
- Reading a response header (`Operation-Location`), or a poll step that follows it.
- A wildcard or auth-derived `hosts:` entry (`*.cognitiveservices.azure.com`).
- The file must reach the action as base64 text; the flow has to produce it from the stored file.

## Setup for the owner (for when it can run)
1. Azure portal: create a Document Intelligence resource (Foundry Tools). Copy a key and the resource name from
   Keys and Endpoint.
2. Fill `api_key` and `resource` (the part before `.cognitiveservices.azure.com`).
3. Billing is per page; the free tier F0 reads 2 pages and 4 MB.

## UU PDP
Invoices and receipts can hold names, addresses and tax IDs (personal data under UU 27/2022). Azure processes them in the
region of the resource; choose a region and a data-processing agreement accordingly.

## Sources
- https://learn.microsoft.com/en-us/rest/api/aiservices/document-models/analyze-document?view=rest-aiservices-v4.0%20(2024-11-30)
- https://learn.microsoft.com/en-us/rest/api/aiservices/document-models/get-analyze-result?view=rest-aiservices-v4.0%20(2024-11-30)
- https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/invoice?view=doc-intel-4.0.0
- https://github.com/Azure-Samples/document-intelligence-code-samples/tree/main/schema/2024-11-30-ga
