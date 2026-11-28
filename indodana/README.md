# Indodana Paylater

Requires the rangka-os release that carries contracts 0077, 0085 and 0087 (request signing with `value` and `{request.epoch}`).

Indodana Paylater instalments: `create_checkout` makes the payment page, Indodana posts a confirmation to
`approvedNotificationUrl` when the transaction is approved, `check_status` reads a transaction, `refund_order`
cancels or refunds (partial allowed, idempotent on `refund_id`).

The trigger `payment_notified` confirms every notification with `check_status` before any flow runs and takes `paid`,
the status and the amount from that answer. `paid` is true only for status PAID with fraud status ACCEPT. Indodana sends
no refund notification: `refunded` is true only when `check_status` already says CANCELLED.

## Owner setup

1. Get a Merchant API key and secret from the Indodana merchant dashboard (sandbox first), and have Indodana whitelist
   your server's IP (their IP list is under go-live preparation).
2. Put the key in `api_key` and the secret in `secret_key`.
3. Notification address, also sent as `notify_url` of every `create_checkout` (all callback URLs must be https):
   `https://<your host>/hooks/<org>/indodana/payment_notified`.
4. `amount` must equal the sum of `items`; each item needs a `category` from Indodana's list, `parentType: SELLER` and
   the seller's id as `parentId`.
5. `merchantOrderId` is at most 32 characters: keep invoice numbers to 28 or fewer so `_R<attempt>` fits.
6. A flow that records money starts with `if: event.paid` and holds `gateway_ref` in `gateway_ref_claim`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox01-api.indodanafinance.co.id`; production uses `api.indodanafinance.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Nothing for request signing: `auth.sign` (contracts 0085 and 0087) builds `Authorization: Bearer <api_key>:<nonce>:<signature>`,
  nonce the Unix time in seconds, signature the hex HMAC-SHA256 of `<api_key>:<nonce>` with the secret (checked against
  https://dev.indodana.id/indodana-paylater/integration/direct-api on 28 Nov 2026).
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
