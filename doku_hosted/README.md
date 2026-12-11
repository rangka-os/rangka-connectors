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
                         brand's shared_key, drops a repeated Request-Id, keys the entry on the invoice number
kernel /hooks/<org>/doku_hosted/entry_posted ◄── Rangka Cloud, one ledger entry, signed with this business's key
```

- **Actions go straight to DOKU** (decision D9), signed like `doku` (`auth.sign`: `HMACSHA256=` + base64 HMAC-SHA256
  over Client-Id, Request-Id, Request-Timestamp, Request-Target and Digest; no Digest line on the GET) with the
  business's Brand ID as `Client-Id` and its `shared_key` as the key. The host relays no payment call, and Rangka's
  DOKU partner credentials never enter a tenant kernel.
- **Events come from the host**, not from DOKU: DOKU notifies one URL for every brand, the Cloud checks it with that
  brand's key and posts one ledger entry to this business only. Captures, refunds and estimated fees now, payouts later, all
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
after a page expired, a new one for the same document is the next `attempt`. `expires_at` is DOKU's
`response.payment.expired_date` (`yyyyMMddHHmmss` in UTC+7, e.g. `20261208103000`) as RFC 3339 with its offset,
`2026-12-08T10:30:00+07:00`; `null` if DOKU sends anything but 14 digits.

`get_payment {external_id}` → `{status, order_status, paid, state, paid_amount, gateway_ref, channel}`. DOKU's status
of the document's latest payment. Read-only: money is recorded from `entry_posted`, never from this answer. The kernel
path-escapes the document name, so `INV/TC/26/0031` is sent and signed as `INV%2FTC%2F26%2F0031`.

| Output | What |
| --- | --- |
| `status` | `transaction.status` as DOKU sends it: `PENDING`, `SUCCESS`, `FAILED`, `EXPIRED`, `REFUNDED`, `PARTIAL_REFUNDED`, `VOIDED`, `TIMEOUT`, `REDIRECT` |
| `order_status` | `order.status` where the account has it (`ORDER_GENERATED`, `ORDER_EXPIRED`, `ORDER_RECOVERED`), else `null` |
| `paid` | `status` SUCCESS with no type or SALE: the capture rule of `entry_posted` |
| `state` | `paid`, `refunded` (REFUNDED, PARTIAL_REFUNDED, VOIDED and the status API's FULL_REFUND, PARTIAL_REFUND, VOID), `expired` (EXPIRED or ORDER_EXPIRED) or `pending` (everything else) |
| `paid_amount` | `order.amount` as whole rupiah (DOKU answers `120000`, `120000.0` or `"150000.00"`); `null` for a fraction of a rupiah, never rounded |
| `gateway_ref` | the payment's identity, as on `entry_posted` |
| `channel` | `channel.id`; empty before the payer picks a channel |

A fresh Checkout order on an account registered from December 2024 answers `transaction.status: PENDING` with
`order.status: ORDER_GENERATED` instead of 404. That is `state: pending`: not paid yet, never an error and never
paid. `ORDER_GENERATED` stays on the order after it is paid (DOKU's own table), so only `transaction.status` says
paid. A 404 still means DOKU has no order for that number (older accounts before a channel is chosen).

Both retry 429 and 5xx only.

**Not in phase 1:** `refund`, `get_statement`, `get_balance` and the daily `statement` poll (contract 0063 §5). Whether
DOKU offers them per brand is contract 0063 Open 2; until it is settled, no endpoint is guessed here. A refund DOKU
reports (status REFUNDED, PARTIAL_REFUNDED or VOIDED) still arrives as a `refund` entry.

## Trigger `entry_posted`

One JSON object per ledger entry, signed over the raw body: `X-Rangka-Signature: sha256=<hex HMAC-SHA256 with
webhook_key>`.

| Field | What |
| --- | --- |
| `entry_key` | Unique and the same on every retry, never built from DOKU's notification Request-Id (DOKU does not say whether a retry reuses it): `doku:<invoice_number>:capture` (one Checkout invoice number is one payment); `doku:<invoice_number>:fee` (one estimated fee per capture); `doku:<invoice_number>:refund:<id>`, where id is the refund's `transaction.original_request_id` (DOKU's Back Office refund id, `BO-34204`), else `refund.id`, else the notification's Request-Id |
| `kind` | `capture`, `refund`, `fee`, `chargeback`, `payout`, `payout_returned`, `adjustment` |
| `amount` | whole rupiah, signed by its effect on the unsettled balance: + `capture`, `payout_returned`; − `refund`, `fee`, `chargeback`, `payout`; ± `adjustment` |
| `gateway_ref` | The payment's identity, as in `doku`: `transaction.original_request_id` when present, else `order.invoice_number` (QRIS sends no `original_request_id`). A refund's is always the invoice number, since its `original_request_id` is the BO refund id; a refund links to its capture through `external_id`. |
| `external_id` | DOKU's `order.invoice_number`: the kernel document's name |
| `method` | `qris` when `channel.id` starts with `QRIS` (Checkout QRIS is `QRIS_DOKU`) or `service.id` is `QRIS`; `va` when `channel.id` starts with `VIRTUAL_ACCOUNT` or `service.id` is `VIRTUAL_ACCOUNT`; else `other` |
| `occurred_at` | when it happened, with an offset |
| `payout_ref` | payout rows only: the bank name and the account's last 4 digits, never a full account |
| `note` | the reason of an `adjustment` |

Phase 1 sends `capture` (`transaction.status` SUCCESS with no type, or SALE; FAILED, PENDING and EXPIRED post nothing)
and `refund` (status REFUNDED, PARTIAL_REFUNDED or VOIDED, amount negative: `refund.amount`, else `transaction.amount`
when it differs from the order total, else the order total; a void is always the order total). DOKU never sends
`type: REFUND` with SUCCESS.

Phase 1 also sends `fee`: for each capture the Cloud adds a second entry, `entry_key` `doku:<invoice_number>:fee`,
`amount` the negative fee in whole rupiah, and the capture's `gateway_ref`, `external_id`, `method` and `occurred_at`.
The fee is **estimated** from the rate Zafdoz staff set for the method (`round_half_up(amount × bps / 10000) + fixed`,
never above the amount), not read from DOKU; `note` is `perkiraan biaya · <rate id>`. No rate or a zero fee sends no
fee entry, and a refund sends none. The business sees only the rupiah fee, never the rate or Zafdoz's cost. The owner
settles the estimate against what DOKU pays out with a payout document in the kernel. Amounts arrive as `20000`, `20000.00` or `"500"`; the Cloud posts whole rupiah and
refuses a fraction with an error, never rounding it. Residual risk: a refund with neither a BO id nor `refund.id`,
retried by DOKU under a new Request-Id, could post twice; none of DOKU's samples look like that. Real fees, payouts and
the statement need DOKU's report APIs, which DOKU does not publish (Open 2). A flow posts the entry with idempotency `event.entry_key`; a `capture`
creates the payment with the `gateway_ref_claim` guard (root README), so a repeated entry never pays a document twice.

## Local mock

`mock/doku_hosted_mock.py` stands in for both sides (dummy keys only, from `DOKU_HOSTED_MOCK_SHARED_KEY` and
`DOKU_HOSTED_MOCK_WEBHOOK_KEY`; 127.0.0.1 only; stdlib): DOKU Checkout and order status, checked with each brand's own
key, and the host, which posts signed `entry_posted` entries to `--hook-url` on `/simulate/pay`, `/simulate/refund`,
`/simulate/entry` (any kind, for later phases) and `/simulate/redeliver`. Its order status answers as DOKU does for
newer accounts (ORDER_GENERATED and PENDING for a fresh page, QRIS without `original_request_id`, the amount as
`"150000.00"`). `python3 tests/check_doku_hosted_mock.py` (needs PyYAML) builds and signs the requests from
`connector.rk` itself and checks every answer and entry against it.

## Sources

DOKU's documentation, read on 9 December 2026:

- Notification samples (QRIS `QRIS_DOKU` without `original_request_id`, card refund and void with `BO-` ids):
  <https://developers.doku.com/get-started-with-doku-api/notification/http-notification-sample-non-snap>
- Check status API (GET, no Digest line; statuses; partial refund and void samples):
  <https://developers.doku.com/get-started-with-doku-api/check-status-api/non-snap>
- Checkout order status (ORDER_GENERATED, accounts from December 2024):
  <https://developers.doku.com/accept-payments/doku-checkout/order-and-notification-handling/order-status-for-checkout-page>
- Checkout request and response (`expired_date` is `yyyyMMddHHmmss` in UTC+7):
  <https://developers.doku.com/accept-payments/doku-checkout/integration-guide/backend-integration>
- Notification retries and best practice (ignore FAILED on Checkout):
  <https://developers.doku.com/get-started-with-doku-api/notification/retry-notification>,
  <https://developers.doku.com/get-started-with-doku-api/notification/best-practice>
- Partner API (a brand's `shared_key` signs on behalf of the merchant):
  <https://developers.doku.com/partnership/partner-api>
