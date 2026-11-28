# azure_document_intelligence: Azure AI Document Intelligence

Requires the rangka-os release that carries contract 0087 (`http.headers` in `output:`) once the entries move to `actions:`.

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

- **The result id is in a header (no longer a gap).** Analyze answers `202` with an empty body; the id of the job is only in
  the `Operation-Location` response header (`.../analyzeResults/<uuid>?api-version=...`). With contract 0087 an action's
  `output:` reads it: `operation: http.headers['operation-location']` and `result_id` (the uuid, cut with `split`) are written
  in the experimental analyze entries, and a flow feeds `result_id` to `get_analyze_result` after `retry_after` seconds.
  There is no synchronous call and no webhook. Not yet checked against a real answer.
- **The file as base64 text.** `content_base64` has to be produced from the stored file; nothing does that yet (or give a
  public or SAS `url`).
- **Per-resource host.** `https://<resource>.cognitiveservices.azure.com` is per resource (same gap as `infobip`): `hosts:`
  needs a wildcard or an auth-derived host.

## Needs from the kernel
- Reading a response header (`Operation-Location`): done by contract 0087 (`http.headers`).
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
