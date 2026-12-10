# BCA (SNAP)

Pulls the statement (mutasi rekening) and the balance of one KlikBCA Bisnis account through BCA's SNAP API, so bank
lines reach rangka-apps' `bank_transaction` without a CSV export (issue rangka-connectors#23, part 1).

Status: community. Written from BCA's public pages; no BCA account was used. Every request shape and signature is
checked against a local mock (`bca/mock/bca_mock.py`, `tests/check_bca_mock.py`), never against BCA.

## What it covers
- Trigger `statement_line` (poll every 15 min): one event per statement line, with `account`, `date`, `posted_at`,
  `description`, `type`, `amount_raw`, `currency`, `amount`, `credit`, `debit`, `occurrences` and `line_key`.
- Action `bank_statement` (the poll's call; also callable from a flow for a chosen window, up to 31 days back).
- Action `balance_inquiry`: available balance, ledger balance and hold, for a reconciliation's closing check.

## Setup (owner)
1. Register for the BCA API (webform.bca.co.id/api/registrasi-api) with a BCA current account on KlikBCA Bisnis.
2. Make an RSA 2048 key pair (`openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out private_key.pem`,
   `openssl pkey -in private_key.pem -pubout -out public_key.pem`) and give BCA the public key.
3. In Rangka, set `client_id`, `client_secret`, `private_key` (the PEM; it only signs and is never sent),
   `partner_id` (the KlikBCA Bisnis corporate id), `channel_id` (`95051`), `account_no` and `api_host`
   (`sandbox.bca.co.id` to test, `api.klikbca.com` for the real account). Leave `access_token` and `expires_at`
   empty: the kernel fills them.

## How the kernel runs it
- **Token** (contract 0084): `grant: client_credentials`, `client_auth: none`, a JSON body `{"grantType":"client_credentials"}`
  and `token_sign` with `alg: rsa-sha256` over `client_id|X-TIMESTAMP` (contract 0077 §2), `timestamp_offset: '+07:00'`.
  BCA answers `accessToken` and `expiresIn: "900"` (`token_response`). A 401 on a call gets a new token once.
- **Calls** (`auth.sign`, contracts 0077, 0085, 0087): `X-SIGNATURE` = base64 HMAC-SHA512 with the client secret over
  `METHOD:{request.target_query}:{auth.access_token}:{request.digest_hex}:{request.timestamp}`, plus `X-TIMESTAMP`,
  `X-PARTNER-ID`, `CHANNEL-ID` and `X-EXTERNAL-ID` (`{request.epoch_ms}`: numeric, unique per call).
- **Poll window**: from 00:00 WIB of yesterday until now; after an outage, from the last poll's day, at most 7 days
  back. Days are always read whole.

## Decisions
- **One bank: BCA.** The issue asks for one bank over SNAP BI. BCA publishes its SNAP pages and a sandbox, and is the
  bank most of Rangka's businesses already export from (KlikBCA Bisnis CSV in rangka-apps' `bank_statement`).
- **Equal lines.** A SNAP statement line has no id and no running balance, and the kernel drops an emitted event it
  has seen. Two equal lines on one day would collapse into one event, so each event carries `occurrences`, the number
  of equal lines (same time, amount, type and remark) in the window. A third equal line later changes the count, which
  makes the event new again; the flow keeps `occurrences` statement lines per `line_key` and day. Whole days in every
  window keep the count complete.
- **No balance on a line.** The ending balance would change every event each time any line arrives (new events for old
  lines), so it is in `bank_statement`'s output and `balance_inquiry` only.
- **Account on the event.** Poll emits cannot read auth fields, so the request sets `partnerReferenceNo` to
  `<account>-<epoch seconds>` and the event reads the account back from BCA's echo.
- **Catch-up limit 7 days**, not 31: a longer window risks BCA's 20,000-line limit (4291400), which would fail every
  poll until someone narrows it by hand. Older gaps are filled with the CSV import or a flow calling `bank_statement`.
- **No retry on 409 and 429** (a repeated `X-EXTERNAL-ID`, more than 20,000 lines): the next poll asks again.
- **Host as an auth field**, not `environments:`: contract 0079 leaves `{env.x}` out of `token_url` (phase 2), and the
  token and the calls must go to the same host.
- **No transfers here.** Payouts go through `flip` (issue part 2); BCA's transfer APIs move money on a 5xx-is-unknown
  basis and need a separate approval story.

## Flow (rangka-apps, not in this repo)
`bank_transaction` (modules/bank_statement) takes these lines; see the rangka-apps note in the PR. Sketch:

```yaml
on: bca.statement_line
idempotency: event.line_key + ':' + string(event.occurrences)
steps:
  - {find_all: bank_transaction, where: "account == event.account && date == event.date && bank_ref == event.line_key", as: have}
  - {find_all: bank_transaction, where: "account == event.account && date == event.date", as: day}
  - if: event.amount != null && size(have) < event.occurrences
    then:
      - create: bank_transaction
        set: {account: event.account, date: event.date, seq: "size(day) + 1", description: event.description,
              credit: event.credit, debit: event.debit, bank_ref: event.line_key, source: "'bca'"}
  # a fraction of a rupiah (amount null) is not booked: the owner is told instead
  - if: event.amount == null
    then:
      - {notify: finance_manager, message: "'Mutasi BCA dengan sen tidak dicatat otomatis: ' + event.description"}
```

## Needs from the kernel
Nothing to run. Nice to have: emit access to non-secret auth fields (the account would not need the
`partnerReferenceNo` echo).

## Open questions (confirm in BCA's sandbox)
- Production host `api.klikbca.com`: BCA's SNAP pages show only `sandbox.bca.co.id`.
- The page's own samples are malformed JSON and show `type: DBIT` once; the connector reads the first letter (C/D).
- Balance inquiry's success code (the page says 2001400, the standard 2001100): nothing gates on it.
- Whether `transactionDate` carries the posting time or only the date (both work; equal-line counting covers either).

## Sources
- https://developer.bca.co.id/en/Dokumentasi (SNAP Banking Balance Inquiry, SNAP Bank Statement, Get Access Token
  B2B, Symmetric Signature), read 10 Dec 2026.
- https://developer.bca.co.id/en/pages/homepage/snap%20api
- rangka-os contracts 0077, 0084, 0085, 0087.
