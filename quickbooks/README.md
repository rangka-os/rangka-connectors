# QuickBooks Online

Pushes journal entries, invoices and bills, customers, vendors and items to QuickBooks Online, and pulls the chart of
accounts and tax codes/rates for mapping. Learns of changes by polling Change Data Capture (the webhook trigger may not
work, see below).
Spec only (Status: Spec): not run against a real or sandbox company yet.

## Covers
Actions: `create_journal_entry`, `create_invoice`, `get_invoice`, `create_bill`, `upsert_customer`, `upsert_vendor`,
`upsert_item`, `list_accounts`, `list_tax_codes`, `list_tax_rates`. Triggers: `invoice_changed`, `bill_changed`, `customer_changed` (CDC polls, every 5 minutes) and `qbo_event` (legacy webhook) and `qbo_cloudevent` (CloudEvents webhook). Action `cdc_changes` serves the polls.

## Setup for the owner
1. developer.intuit.com > Dashboard > create an app with scope `com.intuit.quickbooks.accounting` (the only scope all
   actions need). Copy Client ID and secret (Development keys for a sandbox company, Production keys for a real one).
2. Do the consent once by hand (authorize URL `https://appcenter.intuit.com/connect/oauth2`, scope above), exchange the
   code at `https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer` (the OAuth Playground in the developer portal
   does it for you). Paste the `refresh_token`; the callback URL carries `realmId`, the company id: put it in `realm_id`.
3. Choose the environment: sandbox (`sandbox-quickbooks.api.intuit.com`) or production (`quickbooks.api.intuit.com`).
4. Intuit rotates the refresh token; the kernel saves each new one. A refresh token unused for 100 days expires: reconnect.
5. Changes: use the CDC poll triggers (no setup besides the connection). A new connection starts from today
   (00:00 UTC of the kernel server's local date, `today()`): earlier changes are not replayed. CDC returns at most 1000
   entities per type per answer (from memory); the cursor still moves to the answer's `time`, so changes past the cap are
   lost. Keep the poll interval short (5 minutes in the spec).
6. Webhook (optional, requires the rangka-os release carrying contract 0086): app > Webhooks: copy the **Verifier token** into `verifier_token`, register
   `https://<your-kernel>/hooks/<org>/quickbooks/qbo_cloudevent` (CloudEvents, the format after 15 May 2026) or `.../qbo_event` (legacy), tick the entities.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-quickbooks.api.intuit.com`; production uses `quickbooks.api.intuit.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Webhook status
Intuit announced 15 May 2026 as the cutoff for moving webhooks to CloudEvents, and either format may arrive during the
migration. A CloudEvents delivery is a bare JSON array (content-type `application/cloudevents-batch+json`,
`intuit-notification-schema-version: 2.0`) and is read by `qbo_cloudevent` (one event per element); `qbo_event` reads the legacy
`eventNotifications` body. Both check `intuit-signature` (base64 HMAC-SHA256 of the raw body with the Verifier token). Intuit signs no
timestamp, so there is no freshness window or replay check. The CloudEvents field names (`type`, `id`, `time`, `intuitentityid`,
`intuitaccountid`) could not be confirmed against Intuit's script-rendered pages: check one real delivery. Notifications are thin: read
the document before acting. Use the CDC polls (`GET /v3/company/{realmId}/cdc?entities=...&changedSince=...`),
whose cursor is the `time` of each answer. CDC answers carry `status: Deleted` for removed entities and the CDC answer
shape was not sampled in Intuit's collection: try it once in the API Explorer.

## Line examples (whole rupiah)
- Journal: `[{"DetailType":"JournalEntryLineDetail","Amount":1500000,"Description":"...","JournalEntryLineDetail":{"PostingType":"Debit","AccountRef":{"value":"42"}}}, {... "PostingType":"Credit","AccountRef":{"value":"43"}}]`
- Invoice: `[{"DetailType":"SalesItemLineDetail","Amount":750000,"SalesItemLineDetail":{"ItemRef":{"value":"1"},"Qty":1,"UnitPrice":750000}}]`
- Bill: `[{"DetailType":"AccountBasedExpenseLineDetail","Amount":240000,"AccountBasedExpenseLineDetail":{"AccountRef":{"value":"7"}}}]`
Account, item and customer ids come from `list_accounts`, `upsert_item`, `upsert_customer`. Update a customer, vendor or item
by passing `id` and its current `sync_token`.

## Amounts and status
Decimal amounts; IDR has none. QuickBooks has no draft for these documents: a document exists when the answer carries its
`*_id` and `sync_token`, and the connector claims nothing more. `ref` is sent as `requestid` (max 50) so a retry does not
duplicate. Webhooks are thin (entity, id, operation): read the document with `get_invoice` before acting; no money flag
is emitted.

## Needs from the kernel
- Consent flow (experimental.consent).
- Verify before use: the Intuit reference pages are script-rendered and could not be read; bodies come from Intuit's
  official Postman collection of the Accounting API and should be tried once in the API Explorer. The `requestid` and
  `GlobalTaxCalculation` details are not confirmed from Intuit's own page.

## Sources
- Intuit Accounting API reference: https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/journalentry (and invoice, bill, customer, vendor, item, account, taxcode, taxrate)
- CDC endpoint (`/cdc` with `entities` and `changedSince`, in the same collection); its docs page https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/changedatacapture was not readable.
- Postman collection of the API, as an OpenAPI export: https://gist.github.com/kinlane/8b67e8bb101500cbc1bce2a7ca49fffc
- Minor versions (75 is the floor): https://developer.intuit.com/app/developer/qbo/docs/learn/explore-the-quickbooks-online-api/minor-versions
- Webhooks, signature (intuit-signature, base64 HMAC-SHA256 with the Verifier token, 3 s, retry schedule, payload shapes): https://developer.intuit.com/app/developer/qbo/docs/develop/webhooks ; as quoted by https://hookdeck.com/webhooks/platforms/guide-to-quickbooks-webhooks-features-and-best-practices
- OAuth endpoints and auth methods: https://developer.api.intuit.com/.well-known/openid_configuration ; refresh policy https://developer.intuit.com/app/developer/qbo/docs/develop/authentication-and-authorization/faq
