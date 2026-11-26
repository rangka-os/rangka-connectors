# sap_business_one: SAP Business One (Service Layer)

**BLOCKED until the kernel supports a session cookie carried from a login call, a secret in the login request body, and a per-account host (the customer's own Service Layer server). Nothing runs today.**

Status: **Spec, experimental, nothing runs today.** `connector.rk` declares no `actions:`; every call is under `experimental`. Category finance, icon `building-4-line`. Use case: Rangka is the outlet/POS layer feeding the head-office ERP (daily sales summary journals, AR invoices, item and business partner pull).

## What would run

All paths under `https://<server>:<port>/b1s/v1` (the customer's own server, on premise or a partner's cloud).

| Would-be action | Call |
| --- | --- |
| `list_business_partners` | `GET /BusinessPartners?$filter=CardType eq 'cCustomer'`, `Prefer: odata.maxpagesize=<n>`, follow `odata.nextLink` |
| `create_business_partner` | `POST /BusinessPartners {CardCode, CardName, CardType}` |
| `list_items`, `list_chart_of_accounts` | `GET /Items`, `GET /ChartOfAccounts` |
| `create_journal_entry` | `POST /JournalEntries {ReferenceDate, Memo, JournalEntryLines[{AccountCode, Debit or Credit}]}` |
| `create_invoice` | `POST /Invoices {CardCode, DocDate, DocumentLines[{ItemCode, Quantity, UnitPrice}]}` |

The User Guide (below) shows `BusinessPartners`, `Items`, `Orders`, `ChartOfAccounts`, the login, paging and `Prefer: return-no-content`. The entity field lists for `JournalEntries` and `Invoices` are in the Service Layer API Reference, which I could not open: those field names come from the business object names and are to confirm there. B1 has no idempotency key for documents: put the outlet reference in `Memo` / `NumAtCard` and look it up before retrying.

## Why nothing runs (Needs from the kernel)

- **Session cookie.** `POST /b1s/v1/Login {"CompanyDB","UserName","Password"}` answers `Set-Cookie: B1SESSION=<id>` and `ROUTEID`, plus `SessionTimeout: 30` minutes. Every later call must send `Cookie: B1SESSION=...` (guide 3.1.1); otherwise 401, code 301 "Invalid session or session already timeout." The kernel cannot carry a cookie from a login call into the next call.
- **Secret in the login body.** The password is a JSON body field; the kernel refuses a secret in a body.
- **Per-account host.** The Service Layer is the customer's own server; `hosts:` cannot match it. Often it is reachable only on the customer's network or VPN, with a self-signed certificate.
- **Webhooks (FP 2602 and later) are not wired.** `EventSubscriptions` can push `sap.b1.<Object>.<Operation>.v1` events, but the body is a top-level JSON array that carries only key fields, the handshake is a GET with `X-B1-Webhook-Token` that must be echoed as `{"Challenge":"<token>"}` (the kernel answers GET challenges from a query value only), and the guide documents the HMAC signature (`X-B1-Webhook-Signature`) only for the handshake, so notification authenticity cannot be checked.

## Sample answers (README only, rule 14)

Login: `{"SessionId": "contoh-session-0001", "Version": "1000110", "SessionTimeout": 30}`.
Paged list: `{"value": [{"CardCode": "C-CONTOH-1", "CardName": "Pelanggan Contoh"}], "odata.nextLink": "/b1s/v1/BusinessPartners?$skip=20"}`.

## Sources

- https://help.sap.com/doc/fc2f5477516c404c8bf9ad1315a17238/10.0/en-US/Working_with_SAP_Business_One_Service_Layer.pdf (User Guide 1.29, 2026-07-27: sections 3.1, 3.1.1, paging, `Prefer`, 7 Webhooks)
- https://learning.sap.com/courses/leveraging-the-sap-business-one-service-layer/logging-in-and-logging-out-using-service-layer-api (login against `/b1s/v2`)
