# sap_s4hana: SAP S/4HANA Cloud (Public Edition)

`hosts:` carries the pattern `<tenant>-api.s4hana.cloud.sap`, so the credentials go only to the tenant entered in `tenant`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). The two reads can run once it is in; writes still need a CSRF fetch-then-post step and SOAP/XML bodies (see Needs from the kernel).

Status: **Spec, partly experimental.** Two reads are declared and checked against synthetic fixtures. They run once the release carrying contract 0082 is in. Posting a journal entry is SOAP and not supported. Category finance, icon `building-4-line`. Use case: Rangka is the outlet/POS layer feeding the head-office ERP.

## What runs (needs the release carrying contract 0082)

| | Name | Call (`https://<tenant>-api.s4hana.cloud.sap/sap/opu/odata/sap/...`, OData V2, `Authorization: Basic`) |
| --- | --- | --- |
| Action | `list_business_partners {filter, top, skip}` | `API_BUSINESS_PARTNER/A_BusinessPartner` |
| Action | `list_journal_entry_items {filter, top, skip}` | `API_JOURNALENTRYITEMBASIC_SRV/A_JournalEntryItemBasic` |

Answers are `{"d": {"results": [...], "__next": "..."}}`; `next_link` is `__next` when the server paged. UNVERIFIED, confirm in `$metadata`: `BusinessPartnerIsBlocked`, `CreationDate`, `LastChangeDate`, `DebitCreditCode`, `DocumentItemText`, `ReferenceDocument`, and the entity key of `A_JournalEntryItemBasic` (may include `SourceLedger`). Amounts come back as strings in the company-code currency (`*_raw` convention: never converted). Triggers: none.

## Which journal posting API is current (answer to the brief)

Journal posting in S/4HANA Cloud Public Edition is, as far as public sources show, **SOAP only**: communication scenario `SAP_COM_0002` "Finance - Posting Integration" with "Journal Entry - Post" (synchronous, `JOURNAL_ENTRY_CREATE_REQUEST_C`) "Journal Entry - Post, Asynchronous" (`JOURNAL_ENTRY_BULK_CREATION_RE`, `JournalEntryBulkCreationRequest_In`) and "Journal Entry by Ledger - Post (Asynchronous)" (named in SAP KBAs from search, not read). Where the asynchronous result is read is UNVERIFIED: search suggests the AIF monitor (interface `JRNLENTRIN`), not confirmed. SAP recommends at most 100 documents of 2-3 lines per synchronous call. The OData `A_JournalEntryItemBasic` is read-only as far as I could find, and I found **no source for an OData journal posting API**. The Business Accelerator Hub (api.sap.com) is a JavaScript app WebFetch cannot read, so this rests on SAP Knowledge Base Articles and the SAP blog below; confirm in the hub for your release. `API_JOURNALENTRY_POST` is not a name I could confirm.

## Setup for the owner

1. In the Communication Arrangements app, create a communication system and a communication user (user name and password), then arrangements for `SAP_COM_0008` (business partners) and the scenario that exposes `API_JOURNALENTRYITEMBASIC_SRV` (find it on the API's hub page, "Communication Scenario").
2. Fill `tenant` first (a key cannot be saved before it is set) with the front of the host of the arrangement's Service URL: for `my123456-api.s4hana.cloud.sap` enter `my123456` (no `https://`, no `-api.s4hana.cloud.sap`). Changing `tenant` later deletes the stored keys (they belong to the tenant they were entered for), so paste them again. Keys are saved for the tenant shown in the form. A tenant on `-api.s4hana.ondemand.com` is not covered.
3. `basic_credentials` = base64 of `user:password`. Do not type the password into a command line (it lands in shell history): run `read -rs U; read -rs P; printf '%s:%s' "$U" "$P" | base64 -w0; unset U P` (type user, Enter, password, Enter), paste the output, then clear the terminal (`clear`, and the scrollback), or use a password manager that can base64-encode.  The kernel's `basic` auth sends an empty password, hence this field.

## Needs from the kernel

- **CSRF fetch-then-post** for writes (business partner create/update): `X-CSRF-Token: Fetch` on a GET/HEAD, then the token and the same session cookies on the POST. One SAP KBA (C4C-tagged) says communication-arrangement users get no token and need none; unverified for S/4HANA. Not implemented.
- **SOAP/XML bodies** for `Journal Entry - Post` (sync and async); the kernel JSON-marshals every body.
- **OAuth 2.0 client credentials** from the arrangement's OAuth 2.0 Details (token service URL per tenant); SAP says inbound OAuth support is API-specific.
- Unverified: field names in the `$select` lists follow the CDS views (`CompanyCode`, `FiscalYear`, `AccountingDocument`, `GLAccount`, `AmountInCompanyCodeCurrency`, ...) and are to confirm on the hub; the Business Partner invoice (AR) APIs for billing documents were not researched.

## Sources

- https://blogs.sap.com/2019/09/06/guidelines-for-api-journal-entry-post/ (Journal Entry Post API are SOAP APIs, scenario SAP_COM_0002)
- https://userapps.support.sap.com/sap/support/knowledge/en/3482199 (hub entries JOURNAL_ENTRY_BULK_CREATION_RE, JOURNAL_ENTRY_CREATE_REQUEST_C)
- https://userapps.support.sap.com/sap/support/knowledge/en/3486067 (customer/vendor lines use their own nodes)
- https://blogs.sap.com/2020/09/11/how-access-business-partner-odata-service-in-sap-s-4hana-cloud/ (API_BUSINESS_PARTNER, SAP_COM_0008)
- https://blogs.sap.com/2019/11/08/s-4hana-cloud-x-csrf-token-and-e-tag-validation/ (CSRF fetch, ETag)
- https://userapps.support.sap.com/sap/support/knowledge/en/3475617 (communication user and CSRF)
- https://api.sap.com/products/SAPS4HANACloud/apis/all (hub, not readable by the tool)
