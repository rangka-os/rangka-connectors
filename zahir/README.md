# Zahir Accounting / Zahir Online (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026.

## What exists
PT Zahir Internasional publishes a "Zahir Online API" page (https://www.zahironline.com/api-zahir-english/) that sends
integrators to an API documentation page, https://www.zahironline.com/api/. The older page links to sections for general
data types, contacts, accounts, departments, general ledger, cash out, cash in, projects, warehouses, products, product
categories, taxes and measurement units. On 27 Nov 2026 the documentation page rendered empty: its content comes from a
WordPress documentation plugin whose shortcode (`[documentor 1]`) is printed as plain text, and no archived copy exists.
So no endpoint, authentication scheme, host or field name could be read. Zahir offers a trial domain on request
(an email address is on the integration page). The desktop product (Zahir Accounting) has no public API found.
Apideck lists Zahir as "on our radar", not supported.

## How to get access
Ask Zahir for the API documentation and a trial domain through the contact on the integration page, or through the
partner programme (Mitra / Kemitraan pages on zahironline.com).

## What the connector would do
Push journal entries (general ledger) for daily sales summaries, purchases and payroll in whole rupiah with debit equal
to credit, create contacts (customers and vendors) and products, and read the chart of accounts. Nothing is written until the
documentation is readable: no endpoint is guessed.

## Sources
- https://www.zahironline.com/api-zahir-english/
- https://www.zahironline.com/api/ (empty on 27 Nov 2026)
- https://www.apideck.com/accounting-software/zahir
