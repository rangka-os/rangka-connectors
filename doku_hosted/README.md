# doku_hosted: payments from Rangka Cloud through DOKU

A **host connector** (rangka-os contract 0063 §2 and §5): the business takes QRIS payments through its own DOKU
account, which Rangka Cloud opens for it as a DOKU sub-merchant. The owner signs up with nobody and enters no key:
every auth field is written by the host with a `secrets:host` token, and a kernel serves the connector only when
whoever runs it names it in `RANGKA_HOST_CONNECTORS`. A self-hosted owner uses [`doku`](../doku) with their own DOKU
account instead.

**Status: spec, tested against a local mock only.** No DOKU sub-merchant has been opened yet. The only DOKU calls are
Checkout and order status, signed the same way as `doku`.

## How it works

```
flow ─ call doku_hosted.create_payment ─► kernel job ─► POST https://{api_host}/checkout/v1/payment   (DOKU, signed
flow ─ call doku_hosted.get_payment ────► kernel job ─► GET  https://{api_host}/orders/v1/status/{id}  with the brand)

DOKU ── notification ─► Rangka Cloud /webhooks/payments/doku: finds the business by Client-Id, verifies with that
                         brand's shared_key, dedupes on DOKU's Request-Id
kernel /hooks/<org>/doku_hosted/entry_posted ◄── Rangka Cloud, one ledger entry, signed with this business's key
```

- **Actions go straight to DOKU** (decision D9), signed like `doku` (`auth.sign`: `HMACSHA256=` + base64 HMAC-SHA256
  over Client-Id, Request-Id, Request-Timestamp, Request-Target and Digest; no Digest line on the GET) with the
  business's Brand ID as `Client-Id` and its `shared_key` as the key. The host relays no payment call, and Rangka's
  DOKU partner credentials never enter a tenant kernel.
- **Events come from the host**, not from DOKU: DOKU notifies one URL for every brand, the Cloud checks it with that
  brand's key and posts one ledger entry to this business only. Captures and refunds now, fees and payouts later, all
  in one shape for the `payments` ledger (`gateway_entry`).
- **No payout action and no destination field.** The kernel cannot start a payout, choose where money goes or name a
  refund destination. DOKU settles to the business's verified bank account on its own schedule.

| Field | What | Secret |
| --- | --- | --- |
| `brand_id` | the business's DOKU Brand ID (`Client-Id`) | no |
| `shared_key` | the brand's DOKU key, signs the actions | yes |
| `webhook_key` | the key the host signs this business's entries with | yes |
| `api_host` | `api-sandbox.doku.com` or `api.doku.com`, from the host's configuration | no |

## Actions

`create_payment {external_id, amount, method = 'QRIS', attempt = 1, expires_in = 15, return_url?}` →
`{payment_url, expires_at, external_id}`. A DOKU Checkout page for one document: `external_id` is its name (sales
invoice or POS receipt), sent as `order.invoice_number`; `expires_in` is minutes (`payment.payment_due_date`);
`method` is one DOKU payment method type. Idempotent on `(external_id, amount, attempt)`, as `doku.create_checkout`:
after a page expired, a new one for the same document is the next `attempt`.

`get_payment {external_id}` → `{status, paid_amount, gateway_ref, channel}`. DOKU's status of the document's latest
payment (`PENDING`, `SUCCESS`, `FAILED`, ...). Read-only: money is recorded from `entry_posted`, never from this
answer. The kernel path-escapes the document name, so `INV/TC/26/0031` is sent and signed as `INV%2FTC%2F26%2F0031`.

Both retry 429 and 5xx only.

**Not in phase 1:** `refund`, `get_statement`, `get_balance` and the daily `statement` poll (contract 0063 §5). Whether
DOKU offers them per brand is contract 0063 Open 2; until it is settled, no endpoint is guessed here. A refund DOKU
reports (REFUND SUCCESS) still arrives as a `refund` entry.

## Trigger `entry_posted`

One JSON object per ledger entry, signed over the raw body: `X-Rangka-Signature: sha256=<hex HMAC-SHA256 with
webhook_key>`.

| Field | What |
| --- | --- |
| `entry_key` | `doku:<DOKU notification Request-Id>:<kind>`, unique and the same on every retry |
| `kind` | `capture`, `refund`, `fee`, `chargeback`, `payout`, `payout_returned`, `adjustment` |
| `amount` | whole rupiah, signed by its effect on the unsettled balance: + `capture`, `payout_returned`; − `refund`, `fee`, `chargeback`, `payout`; ± `adjustment` |
| `gateway_ref` | DOKU's `transaction.original_request_id` of the payment, as in `doku` |
| `external_id` | DOKU's `order.invoice_number`: the kernel document's name |
| `method` | `qris`, `va` or `other`, from DOKU's channel (the same mapping as rangka-apps `payment_from_doku`) |
| `occurred_at` | when it happened, with an offset |
| `payout_ref` | payout rows only: the bank name and the account's last 4 digits, never a full account |
| `note` | the reason of an `adjustment` |

Phase 1 sends `capture` (DOKU SALE SUCCESS) and `refund` (DOKU REFUND SUCCESS, amount negative). Fees, payouts and
the statement need DOKU's report APIs (Open 2). A flow posts the entry with idempotency `event.entry_key`; a `capture`
creates the payment with the `gateway_ref_claim` guard (root README), so a repeated entry never pays a document twice.

## Local mock

`mock/doku_hosted_mock.py` stands in for both sides (dummy keys only, from `DOKU_HOSTED_MOCK_SHARED_KEY` and
`DOKU_HOSTED_MOCK_WEBHOOK_KEY`; 127.0.0.1 only; stdlib): DOKU Checkout and order status, checked with each brand's own
key, and the host, which posts signed `entry_posted` entries to `--hook-url` on `/simulate/pay`, `/simulate/refund`,
`/simulate/entry` (any kind, for later phases) and `/simulate/redeliver`. `python3 tests/check_doku_hosted_mock.py`
(needs PyYAML) builds and signs the requests from `connector.rk` itself and checks every answer and entry against it.
