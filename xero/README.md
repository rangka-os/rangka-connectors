# Xero

Pushes manual journals, sales invoices and supplier bills, contacts and items to Xero, and pulls the chart of accounts,
tax rates and contacts for mapping. Receives Xero webhook notices (invoice, contact, credit note).
Spec only (Status: Spec): not run against a real Xero organisation yet.

## Covers
Actions: `create_manual_journal`, `get_manual_journal`, `create_invoice` (ACCREC sales, ACCPAY bill), `get_invoice`,
`upsert_contact`, `list_contacts`, `upsert_item`, `list_accounts`, `list_tax_rates`. Trigger: `xero_event`.

## Setup for the owner
1. developer.xero.com > My Apps > New app (web app). Put any redirect URI you control. Copy the Client ID and secret.
2. Scopes to request (plus `offline_access`, which makes Xero issue a refresh token). Apps created on or after
   2 March 2026 must use granular scopes:
   - `create_manual_journal`, `get_manual_journal`: `accounting.manualjournals`
   - `create_invoice`, `get_invoice`: `accounting.invoices`
   - `upsert_contact`, `list_contacts`: `accounting.contacts`
   - `upsert_item`: `accounting.settings` (items are also reachable with `accounting.invoices`)
   - `list_accounts`, `list_tax_rates`: `accounting.settings.read` is enough, but one `accounting.settings` covers these and `upsert_item`
   Older apps may still use the broad `accounting.transactions` until Xero retires it (Xero says 13 September 2027).
3. Do the consent once by hand (authorize URL `https://login.xero.com/identity/connect/authorize`, response_type=code,
   your scopes), exchange the code at `https://identity.xero.com/connect/token`, and paste `refresh_token` into the connector.
4. `GET https://api.xero.com/connections` with the access token: the `tenantId` of your organisation is the
   `tenant_id` field. Every call sends it as `xero-tenant-id`.
5. Refresh tokens rotate on every refresh. The kernel saves the new one each time (oauth.go stores a refresh_token that
   differs from the stored one), so nothing to do; but a token that is not used for 60 days dies and needs step 3 again.

## Webhook
Xero > app > Webhooks: copy the **webhook key** into `webhook_key`, register
`https://<your-kernel>/hooks/<org>/xero/xero_event`, tick invoice and contact events. Xero first runs "intent to receive":
it posts a payload with a wrong signature and expects 401, and a correct one and expects 200. The kernel answers 401 for a
bad or missing x-xero-signature and 200 otherwise (an empty `events` list emits nothing). Check the status turns OK in
the Xero portal; the docs behind this could not be read directly (see Sources).
Events are thin: filter on `category` and `event_type`, then read the document with `get_invoice`. No money flag is
emitted.

## Amounts and status
Decimal amounts. IDR has no decimals: send whole rupiah. Manual journal lines are signed (debit positive, credit negative)
and must sum to zero:
`[{"LineAmount": 1500000, "AccountCode": "400", "Description": "..."}, {"LineAmount": -1500000, "AccountCode": "800"}]`.
`create_manual_journal` and `create_invoice` default to DRAFT. Nothing is posted unless the answer says so: use `posted`
(journal, true only for POSTED) and `status` (invoice, AUTHORISED or PAID).
Creates (`create_manual_journal`, `create_invoice`): `ref` is the Idempotency-Key (max 128): a retry with the same `ref` does not
make a second document. `upsert_contact` and `upsert_item` can also update, and Xero replays the first answer for a key it has
seen, so their key is `ref:revision` (item: `code:revision`): raise `revision` each time the same contact or item is changed
again (a counter, or a hash of the fields sent); a retry of one change keeps the revision. `revision` is required, so a flow
that forgets it fails instead of getting a replayed answer.
`upsert_contact` does not send IsCustomer or IsSupplier (an unset box would overwrite them); Xero sets them itself when the
contact is used on a sales invoice or a bill.

Rate limits in the spec (60/minute, 5000/day per tenant, 5 concurrent) are from memory; the Xero limits page could not be read.

## Needs from the kernel
- Consent flow (authorization code with offline_access), so the owner does not paste a refresh token (experimental.consent).
- A trigger per event category is impossible because Xero allows one URL per app; the single `xero_event` trigger is the design.

## Sources
- Xero Accounting API OpenAPI description (paths, bodies, headers, enums): https://github.com/XeroAPI/Xero-OpenAPI/blob/master/xero_accounting.yaml
- https://developer.xero.com/documentation/api/accounting/manualjournals , .../invoices , .../contacts , .../items , .../accounts , .../taxrates
- Webhooks (the Xero pages are login or script walled for the research tool; signature header, base64 HMAC-SHA256, 401/200 intent-to-receive and event fields as described by https://hookdeck.com/webhooks/platforms/guide-to-xero-webhooks-features-and-best-practices): https://developer.xero.com/documentation/guides/webhooks/overview/
- Token endpoint methods (client_secret_post, refresh_token): https://identity.xero.com/.well-known/openid-configuration
- Granular scopes: https://apideck.com/blog/xero-scopes (third party; confirm in Xero's changelog https://developer.xero.com/changelog)
