# Accurate Online

Known limits today: a Private Cloud host (or any host other than account, zeus and public.accurate.id) is refused; the OAuth
refresh may fail (Accurate wants Basic client authentication, the kernel sends the credentials in the form body), so a
token may need pasting every 15 days; and the database session is not renewable by the kernel.

Pushes journal vouchers (daily sales summaries, purchases, payroll), customers, vendors and items to Accurate Online and
reads the chart of accounts for mapping. Actions: `db_list`, `open_db`, `list_accounts`, `save_account`,
`get_account_balance`, `save_journal_voucher`, `get_journal_voucher`, `save_customer`, `save_vendor`, `save_item`. No
triggers (the public API documents no webhook).

## Exporting a month (rangka-apps accounting, rangka-connectors#27)
An accountant who keeps the books in Accurate gets a month of Rangka's general ledger and the master data: every account
with `save_account` (opening balance 0), the balances before the month as one journal voucher dated the last day of the
month before, then one journal voucher per Rangka document (`number` = the document's voucher key), and the customers,
vendors and items. Accurate's trial balance for the month then equals Rangka's Neraca saldo account by account;
`get_account_balance` reads one account back to compare. The same export is also written as Accurate's import files by
rangka-apps `scripts/accounting_export.py` (no API keys needed).

### Account types
`save_account` takes the spec's `accountType` enum: `CASH_BANK`, `ACCOUNT_RECEIVABLE`, `INVENTORY`,
`OTHER_CURRENT_ASSET`, `FIXED_ASSET`, `ACCUMULATED_DEPRECIATION`, `OTHER_ASSET`, `ACCOUNT_PAYABLE`,
`OTHER_CURRENT_LIABILITY`, `LONG_TERM_LIABILITY`, `EQUITY`, `REVENUE`, `COGS`, `EXPENSE`, `OTHER_INCOME`,
`OTHER_EXPENSE`. Required by the spec: `accountType`, `asOf`, `currencyCode`, `name`, `no`.

## Money rules
- Amounts are whole rupiah. A voucher's lines must balance: total `DEBIT` equals total `CREDIT`. The flow checks this
  before calling; the kernel cannot.
- Rangka never says a voucher is "posted" or recorded unless Accurate's own answer confirms it: `save_journal_voucher`
  returns `saved: true` only when the answer has `s: true` and the record, and a flow can read it back with
  `get_journal_voucher` (by `number`). `s: false` (for example an unbalanced voucher) is not saved.
- Dates are `dd/MM/yyyy`. The voucher `number` is Rangka's reference; the vendor does not document how a repeated number
  is handled, so read by number before saving again.

## Setup for the owner
1. Register an application in the Accurate Online developer area (https://account.accurate.id/developer). Note the Client ID
   and Client secret and set the OAuth callback URL.
2. Run the OAuth authorization-code flow (https://accurate.id/api-integration/oauth) to get an access token and a refresh
   token. Scopes needed:
   - `db_list`, `open_db`: none
   - `list_accounts`, `get_account_balance`: `glaccount_view`; `save_account`: `glaccount_save`
   - `save_journal_voucher`: `journal_voucher_save`; `get_journal_voucher`: `journal_voucher_view`
   - `save_customer`: `customer_save`; `save_vendor`: `vendor_save`; `save_item`: `item_save`
3. Call `db_list` and pick the database id, then `open_db` with it. Paste `host` without the scheme (open-db returns `https://public.accurate.id`; enter `public.accurate.id`, the kernel does not strip it) and `session` into the
   connector's Host database and Session database fields, with the tokens and client credentials.
4. The access token lasts 15 days. A session that stops working is renewed with `open_db` again.

## Needs from the kernel
- `hosts:` wildcard or auth-derived host: Accurate gives each database its own host (and moves it with HTTP 308). Only
  account, zeus and public.accurate.id are declared today; a Private Cloud host is refused.
- OAuth refresh with Basic client authentication (the vendor documents `Authorization: Basic base64(client_id:client_secret)`;
  oauth.go sends the credentials in the form body). Until confirmed, the owner may need to paste a fresh access token.
- A renewable session secret (db-refresh-session.do), or a flow step that stores `open_db` output in the auth fields.

## Sources
- https://accurate.id/api-integration/ , /api-example/ , /oauth/
- https://app.swaggerhub.com/apis/cpssoft/accurate-online_public_api (OpenAPI 3.0.3 spec 1.4467.1872: paths, scopes, bodies)
