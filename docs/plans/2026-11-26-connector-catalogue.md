# Connector catalogue: implementation plan

Goal: grow rangka-connectors from 11 specs to a catalogue that covers what Indonesian businesses and enterprises
connect to (Google, Microsoft 365, email, payments, WhatsApp, tax and government, banks, logistics, marketplaces,
accounting, CRM, HR, data), plus the kernel and edge features those connectors need.

Points run in order. Sub-tasks inside a point (`Task N.M`) are independent and run in parallel.
Tracking: the "Connector catalogue" epic in rangka-connectors, one issue per point (Task 0).

## Global constraints (every connector sub-task)

1. **One folder per vendor**, snake_case (`google_calendar`, `jne`, `privy`). A sub-task writes only inside the folders it
   is given. Never edit the root `README.md`, `tests/`, `marketplace/`, or another task's folder. If a folder already
   exists (an earlier point created it), extend it without breaking its fixtures.
2. **`connector.rk`** follows the existing specs (read `biteship/`, `midtrans/`, `xendit/` first):
   - the `# yaml-language-server: $schema=https://rangka-os.github.io/rangka-os/schema/0.5/connector.json` first line;
   - a header comment with what the connector does, the official API docs URL(s), auth, webhook verification, and
     idempotency;
   - `name`, `label {id, en}`, `summary {id, en}`, `category` (one of sales, purchasing, stock, finance, tax, people,
     operations, messaging, payments, marketplace, other), a Remix icon name, `version: 0.1.0`, `vendor`, `docs`,
     `hosts:`, `auth`, `triggers`, `actions`, `limits` where the vendor publishes them.
3. **No invented API.** Every path, field, header and status value comes from the vendor's official public
   documentation, read during the task (WebFetch/WebSearch). Put the doc URL next to each action in a comment. If a
   vendor has no public API docs (partner-only, closed, or shut down), write `<folder>/README.md` as a research note
   (what exists, how access is obtained, what the connector would do, sources) and **no** `connector.rk`.
4. **Webhooks** verify the vendor's signature or token whenever the vendor offers one. Every trigger emits a stable
   idempotency reference (`*_ref`) and, for money, the flags flows filter on (`paid`, `refunded`, ...), as `xendit` does.
5. **Kernel gaps.** When the vendor needs something the 0.5 schema cannot express (AWS SigV4, RSA/asymmetric
   signatures, mTLS, SOAP/XML bodies, GraphQL, SFTP, gRPC, XOAUTH2 mail), describe it under `experimental:` (free keys,
   as `shopee/connector.rk` does with `experimental.sign`) and in a "Needs from the kernel" section of
   `<folder>/README.md`. Never fake it with a supported key.
6. **Fixtures**: `<folder>/fixtures/` with one synthetic payload per trigger (plus edge cases: refund, failure,
   expiry) and one per action that has `output`, and `expect.json` pinning the key values. Synthetic data only:
   `contoh` values, no real keys, phone numbers, NIK, NPWP or names.
7. **Must pass**, run from `/home/dedekrnwan/Documents/works/rangka`:
   - `python3 rangka-connectors/tests/check_fixtures.py <name>` → 0 failed;
   - `$RANGKA validate --apps rangka-apps/apps --modules rangka-apps/modules --connectors rangka-connectors` → 0 errors
     (warnings for your connector explained in the report), where
     `RANGKA=/tmp/claude-1000/-home-dedekrnwan-Documents-works-rangka/6f0b52a6-25cf-4662-b8c3-522fa691a1b3/scratchpad/rangka`.
8. **Secrets** are `secret: true` auth fields. A secret in the query string only when the vendor requires it
   (`allow_secret_in: [query]`, warning accepted).
9. **Do not commit.** The controller commits after review. Return the root README table row(s) for your connector(s)
   in the report (same columns as the existing table: Connector | Service | Triggers | Actions | Status; Status is
   `Spec` or `Research note`).
10. Never name other business-app platforms or ERPs you are compared against in files or reports; vendor names of the
    services being connected are fine.

## Task 0: tracking issues (controller)

Create the "Epic: Connector catalogue" issue in rangka-connectors and one issue per point below (Tasks 1–19) with a
checklist of its sub-tasks, linked as sub-issues, labels `epic`/`coverage`. The kernel/edge points also link existing
issues (rangka-os #266, #384, #393, #394, #405; rangka-edge #10).

## Task 1: schema prerequisite: unofficial-risk flag (rangka-os)

### Task 1.1: `experimental.risk`
Add `experimental.risk: {level: unofficial, reason: {id, en}}` to `schema/0.5/connector.json` (and the kernel's
embedded copy via `make sync-schemas`). Both validators (Go `kernel/internal/meta` + `tools/rangka_validate.py`) print
an identical warning `connector_unofficial` for it. `rangka catalogue --json` exposes `risk`. Go and Python tests.
Docs: `website/reference` connector page. Branch `feat/connector-risk-flag` in rangka-os.

## Task 2: payments

### Task 2.1: ID gateways A
`ipaymu`, `duitku`, `tripay`, `faspay`: create payment (VA, QRIS, e-wallet where offered), payment status, callback
trigger with signature verification, `paid`/`refunded` flags, idempotency on invoice + amount + attempt like `midtrans`.

### Task 2.2: ID gateways B
`nicepay`, `espay`, `winpay`, `finpay`: same shape as 2.1.

### Task 2.3: e-wallets direct
`dana`, `shopeepay`, `ovo`, `gopay`, `linkaja`: only where a merchant API is publicly documented (DANA Open API,
ShopeePay, GoPay via Midtrans is already covered: note it). Others → research notes.

### Task 2.4: payouts
`flip`, `oy`, `midtrans_iris` new; Xendit disbursements as new actions/triggers in `xendit/` (keep its fixtures
green): create disbursement (batch where offered), status callback, balance.

### Task 2.5: pay later
`kredivo`, `akulaku`, `atome`, `indodana`: checkout, status callback, refund.

### Task 2.6: international
`stripe`, `paypal`, `adyen`: payment intent/order, webhooks with signature, refunds.

## Task 3: WhatsApp, official

### Task 3.1: BSPs A
`qontak`, `twilio` (WhatsApp channel; folder also used for SMS/voice later), `dialog360`, `gupshup`.

### Task 3.2: BSPs B
`infobip` (WhatsApp; SMS later), `wati`, `damcorp`, `jatis` (WhatsApp; SMS later).

### Task 3.3: WhatsApp Flows and commerce
Extend `whatsapp_business/` with Flows (send flow message, flow response trigger) and catalogue/commerce
(product messages, order trigger). Keep existing fixtures green.

## Task 4: WhatsApp, unofficial (depends on Task 1)

### Task 4.1: ID gateways
`fonnte`, `wablas`, `woowa`, `starsender`, `watzap`: send text/media, inbound message webhook, device status. Each
sets `experimental.risk` (level `unofficial`, reason: number ban risk, not Meta-approved) and its README says so
first. `limits` include a conservative send rate.

### Task 4.2: self-hosted
`waha`, `evolution_api`: same, with `hosts` set by the owner (settings) and the same risk flag.

## Task 5: tax, legal and government

### Task 5.1: Coretax through PJAP
`onlinepajak`, `klikpajak`, `pajakku`: e-Faktur upload/status, e-Bupot, where documented. A research note on Coretax
DJP host-to-host access in `coretax/README.md` (what DJP allows, PJAP list, sources).

### Task 5.2: e-signature and e-KYC A
`privy` (sign + KYC), `vida` (sign + KYC), `mekari_sign` (sign + e-Meterai).

### Task 5.3: e-Meterai, e-signature and e-KYC B
`peruri` (e-Meterai, sign), `docusign`, `verihubs` (KYC).

### Task 5.4: health
`satusehat` (Kemenkes FHIR: Patient, Encounter, Observation basics with OAuth client credentials),
`bpjs_kesehatan` (PCare / VClaim; signature per BPJS docs).

### Task 5.5: government research
Research notes only unless a public API exists: `oss` (NIB), `ceisa` (Bea Cukai), `lkpp` (e-Katalog/SPSE),
`bpjs_ketenagakerjaan` (SIPP upload format).

## Task 6: Google

### Task 6.1: `gmail`, `google_contacts`
### Task 6.2: `google_calendar` (events two-way, push notifications channel, Meet link on create)
### Task 6.3: `google_drive`, `google_sheets` (append/read/update ranges)
### Task 6.4: `google_business_profile` (reviews, reply), `google_places` (autocomplete, geocode)
### Task 6.5: `google_ads` (offline conversions, lead form webhook), `google_analytics` (GA4 Measurement Protocol), `bigquery` (insertAll / jobs)
### Task 6.6: `google_chat` (webhook/space messages), `google_document_ai` (process document)

All Google connectors use `auth.type: oauth2` (or service account where the API requires it → `experimental`).

## Task 7: logistics

### Task 7.1: aggregators: `shipper`, `kiriminaja`, `everpro`
### Task 7.2: couriers A: `jne`, `jnt`, `sicepat`, `anteraja`
### Task 7.3: couriers B: `ninja_xpress`, `pos_indonesia`, `lion_parcel`, `id_express`
### Task 7.4: instant: `gosend`, `grabexpress`, `lalamove`, `paxel`

Shape like `biteship`: rates, create order, cancel, tracking, status webhook.

## Task 8: messaging

### Task 8.1: SMS: `zenziva`, `citcall` (OTP + missed-call OTP), `vonage`, and SMS actions in `twilio/`, `infobip/`, `jatis/`
### Task 8.2: `telegram` (bot API: send, webhook updates), `line` (Messaging API)
### Task 8.3: `meta_messaging` (Instagram DM and Messenger: send, inbound webhook with X-Hub-Signature-256)
### Task 8.4: voice: call/IVR actions in `twilio/`

## Task 9: banking

### Task 9.1: SNAP BI: `snap_bi/README.md` (the shared standard: B2B token with asymmetric signature, symmetric
signature per request, balance inquiry, statement, transfer, VA) + `bca`, `mandiri`
### Task 9.2: `bri`, `bni`, `cimb_niaga`, `permata`
### Task 9.3: `bsi`, `bank_jago`
### Task 9.4: aggregators: `brick`, `ayoconnect`, `brankas`

## Task 10: email services

### Task 10.1: `amazon_ses`, `mailgun`, `sendgrid` (send, events webhook incl. inbound parse)
### Task 10.2: `postmark`, `brevo`, `resend`
### Task 10.3: marketing: `mailchimp`, `kirim_email`, `mailketing`

## Task 11: Microsoft 365 and Azure

### Task 11.1: `outlook` (Graph mail + calendar, change notifications)
### Task 11.2: `onedrive` (OneDrive/SharePoint files), `excel_online`
### Task 11.3: `microsoft_teams` (channel/chat messages, incoming webhook), `power_bi` (push datasets)
### Task 11.4: `azure_blob`, `azure_document_intelligence`
### Task 11.5: `dynamics_365` (Dataverse Web API), `business_central`

## Task 12: commerce

### Task 12.1: marketplaces: `lazada`, `blibli`, `zalora` (follow `marketplace/README.md` shared mapping)
### Task 12.2: web stores: `shopify`, `woocommerce`
### Task 12.3: omnichannel hubs: `jubelio`, `ginee`, `sirclo`
### Task 12.4: ads and social commerce: `meta_commerce` (catalogue, Conversions API, Lead Ads webhook), `tiktok_ads`
### Task 12.5: food delivery: `grabfood`, `gofood`, `shopeefood` (rangka-connectors #15)
### Task 12.6: hospitality: `siteminder`, `traveloka`, `tiket_com`

## Task 13: POS

### Task 13.1: `pawoon`, `majoo`, `qasir`
### Task 13.2: `iseller`, `olsera`

Shape like `moka`: poll transactions, list outlets and items.

## Task 14: accounting

### Task 14.1: `jurnal`, `accurate`, `zahir`
### Task 14.2: `xero`, `quickbooks`
### Task 14.3: `sap_business_one` (Service Layer), `sap_s4hana` (OData), `netsuite` (REST)

Journals, contacts, items, invoices push; chart of accounts pull.

## Task 15: CRM and support

### Task 15.1: `hubspot`, `salesforce`, `zoho_crm`, `qontak_crm`
### Task 15.2: `zendesk`, `freshdesk`, `intercom`
### Task 15.3: scheduling: `calendly`, `cal_com`

## Task 16: HR

### Task 16.1: `talenta`, `gadjian`, `linovhr`
### Task 16.2: job boards research notes: `jobstreet`, `glints`, `kalibrr`, `linkedin_jobs`

## Task 17: data and storage connectors

### Task 17.1: warehouses: `snowflake` (SQL API), `redshift` (Data API), `clickhouse` (HTTP)
### Task 17.2: file storage: `dropbox`, `box`, `google_cloud_storage`

## Task 18: kernel connector framework (rangka-os; sub-tasks run one at a time, contract first)

Each sub-task: a contract in `docs/contracts/` (next free number), then Go + schema + both validators + tests + docs,
on its own branch, one PR each.

### Task 18.1: request signing: AWS SigV4, RSA-SHA256 (SNAP BI, BPJS), mTLS client certs
### Task 18.2: generic REST connector with OpenAPI import (`experimental.source.kind: openapi` exists)
### Task 18.3: catalogue certification tiers (verified, community, unofficial) and sandbox/production credentials
### Task 18.4: connector health and quota in the Console
### Task 18.5: field-mapping screen in the Console
### Task 18.6: SDK CLI: `rangka connector new | test | pack`
### Task 18.7: OAuth app registry served by the host (contract 0063 host-provided auth)
### Task 18.8: mail XOAUTH2 for Gmail and Outlook (contract 0068)
### Task 18.9: declarative outbound webhooks (rangka-os #266)
### Task 18.10: transports: SFTP file drop, SOAP/XML, GraphQL
### Task 18.11: database and message-bus transports (Postgres/MySQL/SQL Server read, Kafka/RabbitMQ/MQTT)
### Task 18.12: EDI (EDIFACT/X12) mapping
### Task 18.13: identity: SAML, LDAP, SCIM (rangka-os #384)
### Task 18.14: drivers: S3-compatible files and backups (#393), FCM/Web Push (#394)

## Task 19: edge devices (rangka-edge; one at a time)

### Task 19.1: attendance machines (ZKTeco ADMS push, Solution) → `staff_attendance`
### Task 19.2: EDC ECR link (BCA, Mandiri, BRI) where protocols are published
### Task 19.3: label printers (ZPL, TSPL)
### Task 19.4: MQTT sensors
(Scanners and scales are rangka-edge #10.)
