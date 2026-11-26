# Indodana Paylater

Indodana Paylater instalments: `create_checkout` makes the payment page, Indodana posts a confirmation to
`approvedNotificationUrl` when the transaction is approved, `check_status` reads a transaction, `refund_order`
cancels or refunds (partial allowed, idempotent on `refund_id`).

The trigger `payment_notified` confirms every notification with `check_status` before any flow runs and takes `paid`,
the status and the amount from that answer. `paid` is true only for status PAID with fraud status ACCEPT. Indodana sends
no refund notification: `refunded` is true only when `check_status` already says CANCELLED.

## Owner setup

1. Get a Merchant API key and secret from the Indodana merchant dashboard (sandbox first), and have Indodana whitelist
   your server's IP (their IP list is under go-live preparation).
2. Put the key in `api_key`, the secret in `secret_key`, and `sandbox01-api.indodanafinance.co.id` (test) or
   `api.indodanafinance.co.id` (live) in `api_host`.
3. Notification address, also sent as `notify_url` of every `create_checkout` (all callback URLs must be https):
   `https://<your host>/hooks/<org>/indodana/payment_notified`.
4. `amount` must equal the sum of `items`; each item needs a `category` from Indodana's list, `parentType: SELLER` and
   the seller's id as `parentId`.
5. `merchantOrderId` is at most 32 characters: keep invoice numbers to 28 or fewer so `_R<attempt>` fits.
6. A flow that records money starts with `if: event.paid` and holds `gateway_ref` in `gateway_ref_claim`.

## Needs from the kernel

- Request signing: `Authorization: Bearer <api_key>:<nonce>:<signature>`, nonce the Unix time in seconds, signature the
  hex HMAC-SHA256 of `<api_key>:<nonce>` with the secret. `auth.sign` signs lines with a UTC timestamp into a header
  by itself and cannot build this value; see `experimental.sign`. Until then every action answers 401.
- Notification check: Indodana signs its notification with the same Bearer value in the `Authorization` header (the
  signature covers the key and nonce, not the body). The kernel cannot split it; see `experimental.verify`. Until then
  the trigger has no `verify` and relies on the `check_status` confirmation.
- Acknowledgement body: Indodana wants `{"status": "OK"}` (or `REJECT`) in reply and resends until it gets it. The
  kernel answers plain text today.
- Doc ambiguity: the refund table spells the reason field `cancelationReason`, the examples use `cancellationReason`.
  The spec uses the example's spelling; confirm in the sandbox.

## Sources

- https://dev.indodana.id/indodana-paylater/api-reference/api-reference (Online Transaction API; also as `.md`)
- https://dev.indodana.id/indodana-paylater/integration/direct-api (authentication and notification steps)
