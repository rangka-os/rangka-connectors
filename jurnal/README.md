# Mekari Jurnal

For a business whose accountant keeps the books in Jurnal: Rangka pushes the chart of accounts, customers, vendors,
products and journal entries (a month of the general ledger, or a day's summary), then reads the journal entries, the
general ledger and the trial balance back to prove nothing was lost. Calls go through the Mekari API gateway with
Mekari's HMAC signature (`auth.sign`, rangka-os contracts 0077 and 0085), as `talenta` and `mekari_sign` do.

## What it covers

| Action | Call | Use |
|---|---|---|
| `list_accounts` | `GET /accounts` | read the chart of accounts (mapping, or to see what an export already created) |
| `create_account` | `POST /accounts` | one account per Rangka account (`number` 1-1100, `category_name` below) |
| `create_customer`, `create_vendor` | `POST /customers`, `POST /vendors` | contacts, keyed on the Rangka code (`custom_id`) |
| `create_product` | `POST /products` | items, keyed on the SKU (`product_code`); `track_inventory` off: stock stays in Rangka |
| `create_journal_entry` | `POST /journal_entries` | one balanced entry per Rangka document, `transaction_no` = its voucher key |
| `list_journal_entries`, `get_journal_entry` | `GET /journal_entries`, `GET /journal_entries/{id}` | read back |
| `get_general_ledger` | `GET /general_ledger?start_date&end_date[&account_id]` | per-account lines of a period |
| `get_trial_balance` | `GET /trial_balance?start_date&end_date` | the period's trial balance, compared with Rangka's Neraca saldo |

Every path is under `https://{api.mekari.com | sandbox-api.mekari.com}/public/jurnal/api/v1/`; the environment picks
the host. Dates are `dd/mm/yyyy`, money whole rupiah. No triggers: Jurnal's webhooks (contact, sales invoice, sales
order, quote, payment) carry no documented signature, so none is declared (catalogue rule 11).

### Exporting a month (rangka-apps accounting, rangka-connectors#27)

rangka-apps `scripts/accounting_export.py` reads a month from Rangka (reports `ekspor_akun` and `ekspor_jurnal_umum`,
module accounting) and produces, in this order: every account (`create_account`), the customers, vendors and products,
one opening entry dated the last day of the month before (each account's balance before the month), then one entry per
Rangka document and posting (`<voucher type>:<voucher>:<post|reverse>`, lines kept as they are, never netted). Jurnal's
trial balance of the month then equals Rangka's Neraca saldo: the same opening balance, debit and credit per account.
rangka-apps runs that round trip against `jurnal/mock/jurnal_mock.py` on the month of `tests/month_one.py`.

### Account categories

`create_account` needs one of Jurnal's categories (the names Jurnal shows in Indonesian): `Kas & Bank`, `Akun Piutang`,
`Persediaan`, `Aktiva Lancar Lainnya`, `Aktiva Tetap`, `Depresiasi & Amortisasi`, `Aktiva Lainnya`, `Akun Hutang`,
`Kewajiban Lancar Lainnya`, `Kewajiban Jangka Panjang`, `Ekuitas`, `Pendapatan`, `Harga Pokok Penjualan`, `Beban`,
`Pendapatan Lainnya`, `Beban Lainnya`. The mock refuses any other value. Confirm the exact spelling the API takes in the
sandbox (it may want the English names Jurnal also uses, such as `Cash & Bank`).

## What is confirmed and what is not

Read from official sources:
- HMAC: Mekari's own page (mekari-engineering/devcenter-kb, `docs/hmac-authentication/index.md`): Authorization layout,
  string to sign, 300 second Date window, `Digest: SHA-256=<base64>` on writes. Jurnal is listed among Mekari's HMAC
  product APIs (`docs/product-api.md`), and the Swagger UI at api-doc.jurnal.id signs every call with the same formula
  in its request interceptor (Wayback snapshot of 27 Jul 2026).
- Hosts and the `/public/jurnal/api/v1/` prefix, and the read paths `accounts`, `customers`, `vendors`, `products`,
  `journal_entries`, `journal_entries/{id}`, `general_ledger` and `trial_balance` with `dd/mm/yyyy` dates: used against
  the live gateway by a public read-only client (github.com/Teguhcanggu/jurnal-mcp, which names the Swagger file
  my.jurnal.id/api/v1/swagger.json as its source).
- Contact fields (`display_name`, `custom_id`, `email`, `phone`, `tax_no`, `billing_address`, `is_customer`, `is_vendor`):
  Jurnal's own contact webhook schema (`docs/webhooks/jurnal/jurnal-send-contact.md`).

Not readable on 16 Dec 2026, to confirm in the sandbox before a live export:
- The Swagger file (api-doc.jurnal.id/swagger.json and my.jurnal.id/api/v1/swagger.json answer a maintenance page, and
  the Wayback Machine has no copy). So the write bodies' wrappers and field names (`account.category_name`,
  `product.product_code`/`sell_price_per_unit`, `journal_entry.transaction_account_lines_attributes[]` with
  `account_name`, `debit`, `credit`, `description`) are the long-standing public names of Jurnal's API as integrators use
  them, not re-read from Jurnal's reference.
- The trial balance and general ledger report layouts: the connector outputs the whole report (`report`), and the mock
  answers one agreed layout (`trial_balance.accounts[]` with `account_number`, `account_name`, `opening_balance`,
  `debit`, `credit`, `ending_balance`). A check against a live report must read Jurnal's own row names.
- The error envelope (the mock uses `error_full_messages`) and how a repeated `transaction_no` is answered.

## Setup for the owner

1. Ask Mekari (customer support or a product specialist, per Mekari's HMAC page) for an HMAC credential for Jurnal with
   the scopes for accounts, contacts, products, journal entries and reports. One credential belongs to one company and
   one product: the Talenta credential does not work here.
2. Enter Client ID and Client Secret, and pick the environment (sandbox: sandbox-api.mekari.com with a company on
   sandbox.jurnal.id; production: api.mekari.com).
3. Test with `list_accounts`, then export the first month into the sandbox and compare the trial balance before going live.

## Needs from the kernel

Nothing beyond the rangka-os release with contracts 0077 and 0085 (`auth.sign` with `{request.date_rfc7231}`,
`{request.target_query}`, `{request.http_version}` and a composed `value`). The kernel sends the Digest of an empty body on
a GET; Mekari's page requires the Digest on writes only, so a gateway that refused it on a GET would need the Digest
header dropped for calls without a body.

## Sources
- https://github.com/mekari-engineering/devcenter-kb (docs/hmac-authentication/index.md, docs/product-api.md,
  docs/webhooks/jurnal/*.md): Mekari's developer documentation source
- https://web.archive.org/web/20260727014500/https://api-doc.jurnal.id/ (the Swagger UI and its HMAC interceptor)
- https://github.com/Teguhcanggu/jurnal-mcp (third-party read-only client: gateway prefix, read paths, report parameters)
- https://help-center.jurnal.id/hc/id/articles/34140091433497-Bagaimana-Cara-Mengaktifkan-API-Key-Jurnal
