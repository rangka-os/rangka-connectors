# doku: DOKU Checkout with the owner's own DOKU account

DOKU Checkout (Non-SNAP) makes a payment page for an invoice, with QRIS and whatever other channels DOKU enables on the
account; DOKU sends a signed HTTP notification when the payment changes. The owner enters their own Client ID and
secret key. A business that takes payments through Rangka Cloud uses [`doku_hosted`](../doku_hosted) instead.

**Status: spec, tested against fixtures and a local mock only.** No DOKU account has been used yet.

## Trigger `payment_notified`

The kernel checks DOKU's signature (`HMACSHA256=` + base64 HMAC-SHA256 over Client-Id, Request-Id, Request-Timestamp,
Request-Target and Digest) before anything is emitted. The rules below come from DOKU's documentation, read on
9 December 2026 (pages listed under Sources).

| Field | What |
| --- | --- |
| `gateway_ref` | The payment's identity: `transaction.original_request_id` when present and not empty, else `order.invoice_number`. QRIS notifications carry no `original_request_id`, and one Checkout invoice number is one payment (a new page is a new invoice number), so the invoice number is stable. A refund's `original_request_id` is DOKU's Back Office refund id (`BO-34204`), not the payment's, so a refund's `gateway_ref` is always the invoice number. |
| `external_id` | `order.invoice_number`, our document's name. A refund links to its payment through this field. |
| `paid` | `true` only for `transaction.status` SUCCESS with no `transaction.type` (null and empty count the same; only card notifications carry a type) or type SALE. Another card type with SUCCESS (AUTHORIZE, ...) is not money in. FAILED, PENDING and EXPIRED are not paid; Checkout says to ignore FAILED, because the payer can try again. |
| `paid_amount` | `order.amount` as whole rupiah. DOKU sends `750000`, `20000.00` (QRIS) or `"120000.0"`; a fraction of a rupiah is emitted as `null`, never rounded. |
| `paid_at`, `status`, `type` | `transaction.date`, `transaction.status`, `transaction.type` (null on every channel but cards). |
| `refunded` | `true` for `transaction.status` REFUNDED, PARTIAL_REFUNDED or VOIDED (the status API also says FULL_REFUND, PARTIAL_REFUND and VOID; all are accepted). A void is a full reversal before settlement. DOKU never sends `type: REFUND` with SUCCESS. |
| `refund_amount` | Refunds only, whole rupiah: `refund.amount` when present, else `transaction.amount` when it differs from `order.amount` (a partial refund), else `order.amount` (a full refund or a void; the card refund notification has no refund amount). `null` for a fraction of a rupiah, and on anything that is not a refund. |
| `refund_id` | Refunds only: `transaction.original_request_id` (the BO id), else `refund.id` (OVO), else `null`. |
| `channel`, `service` | `channel.id` and `service.id` as DOKU sends them: QRIS through Checkout is channel `QRIS_DOKU`, service `QRIS`. |

A flow that records money starts with `if: event.paid` and uses `gateway_ref` as its idempotency key. A flow should
also treat a channel that starts with `QRIS` (or service `QRIS`) as QRIS, and a channel that starts with
`VIRTUAL_ACCOUNT` (or service `VIRTUAL_ACCOUNT`) as a virtual account. A flow that books refunds keys each one on
`external_id` + `refund_id`. A paid or refunded event whose amount is `null` must tell the owner rather than book
anything.

**Residual risk.** A refund notification that carries neither a BO id nor a `refund.id` has `refund_id: null`.
None of DOKU's samples look like that, but if one arrives and DOKU retries it, the retry cannot be told apart from a
second refund of the same amount. The notification's Request-Id is in the headers, which `emit` cannot read.
Whether DOKU reuses the Request-Id on a retry is not documented either.

## Action `create_checkout`

`POST /checkout/v1/payment`, signed with `auth.sign`. Idempotent on (invoice, amount, `attempt`): after a page
expires, a new page for the same invoice is the next `attempt`. Output: `payment_url`, `token_id`, `external_id` and
`expires_at`, which is DOKU's `response.payment.expired_date` as DOKU sends it (`yyyyMMddHHmmss` in UTC+7).

## Fixtures and mock

`fixtures/` holds DOKU's own samples: QRIS (`payment_notified_qris`), card refund (`_card_refund`), void (`_void`), the
status API's partial refund (`_partial_refund`) and the OVO refund (`_ovo_refund`). Synthetic cases cover the type
rules, an AUTHORIZE, and amounts with a fraction of a rupiah. `python3 tests/check_fixtures.py doku` evaluates every
emit on every fixture.

`mock/doku_mock.py` (dummy keys only, from `DOKU_MOCK_SECRET_KEY`; 127.0.0.1 only) answers Checkout and sends signed
notifications in the same shapes: QRIS without `original_request_id` and with a decimal amount, a card sale with
type SALE, refunds as REFUNDED or PARTIAL_REFUNDED with a `BO-` id, and voids as VOIDED. `python3
tests/check_doku_mock.py` checks it.

## Sources

- Notification samples (QRIS, card void and refund, OVO refund):
  <https://developers.doku.com/get-started-with-doku-api/notification/http-notification-sample-non-snap>
- Notification best practice (signature, ignore FAILED on Checkout):
  <https://developers.doku.com/get-started-with-doku-api/notification/best-practice>
- Retries (+30 min, +6 h, +12 h): <https://developers.doku.com/get-started-with-doku-api/notification/retry-notification>
- Check status API (statuses, partial refund, void samples):
  <https://developers.doku.com/get-started-with-doku-api/check-status-api/non-snap>
- Checkout order status (ORDER_GENERATED):
  <https://developers.doku.com/accept-payments/doku-checkout/order-and-notification-handling/order-status-for-checkout-page>
- Checkout request and response (`expired_date` in UTC+7):
  <https://developers.doku.com/accept-payments/doku-checkout/integration-guide/backend-integration>
- Card refund API (partial and repeated refunds, void before settlement):
  <https://developers.doku.com/accept-payments/direct-api/non-snap/card/refund>
