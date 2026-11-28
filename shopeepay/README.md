# shopeepay

Direct ShopeePay Indonesia merchant API, "Checkout with ShopeePay" (SNAP-style). Status: Spec, no account used, fixtures are synthetic.

Covers: `create_checkout` (webRedirectUrl, QR string and QR image), `get_status`, `cancel_order` (invalidate), `refund_payment`, and the
`payment_notified` webhook. Money is whole rupiah in, "150000.00" on the wire; `paid` only for `latestTransactionStatus` "00" from `get_status`. The webhook `payment_notified` is RSA-verified (see Webhook below); its `paid` (status 00) is real, while `refunded` and `failed` stay the constant `false == true` because status codes 04 and 06 are unconfirmed (real expressions under `experimental.emit`); `get_status` takes `service_code` (54 payment, 58 refund).
Midtrans also offers ShopeePay; use `midtrans/` if the business is already on Midtrans. This connector is for a merchant with its own ShopeePay contract.

## Setup for the owner
1. Apply for a ShopeePay merchant account and ask for Checkout with ShopeePay API access (https://product.shopeepay.co.id).
2. Make an RSA key pair, keep the private key, register the public key with ShopeePay. ShopeePay gives you Client ID, Client secret, Merchant ID and its own public key.
3. Register your store (External store ID) with ShopeePay.
4. Fill the connector fields. Use `api.snap.uat.airpay.co.id` first, `api.snap.airpay.co.id` after go-live.
5. Webhook: register `https://<site>/hooks/<org>/shopeepay/payment_notified` as the notify URL. The path is signed, so a proxy must not rewrite it.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api.snap.uat.airpay.co.id`; production uses `api.snap.airpay.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Webhook (requires the rangka-os release carrying contract 0086)
Register `https://<site>/hooks/<org>/shopeepay/payment_notified` as the notify URL. The kernel verifies `X-SIGNATURE` (SHA256withRSA, ShopeePay's
public key in `shopeepay_public_key`, not a secret) over `POST:<callback URL>:<hex SHA-256 of the body>:<X-TIMESTAMP>`. ShopeePay's page says the URL is
the full URL with the domain, so **set `auth.issuer` in `system.rk` to the exact public https origin registered at ShopeePay** (the path is signed too,
so a proxy must not rewrite it). The timestamp is covered and a notification more than 15 minutes off is refused. ShopeePay sends once and
wants `{"responseCode":"2005600","responseMessage":"Successful"}` as the answer; the kernel cannot send that body, so confirm in the sandbox that a plain
200 is accepted. There is no `confirm:` (the status call is a POST): a flow that books money calls `get_status` and books from that answer.

## Needs from the kernel
Verification of the notification is done. The 0.5 kernel cannot yet do the two request signatures; `experimental:` in `connector.rk` describes them:
- access token: `POST /v1.0/access-token/b2b`, X-SIGNATURE = SHA256withRSA over `client_id|timestamp` with the merchant private key (RSA signing), token lives 15 minutes;
- every call: X-SIGNATURE = base64 HMAC-SHA512 over `METHOD:path:accessToken:hex(SHA-256(body)):timestamp`, plus X-PARTNER-ID, X-EXTERNAL-ID (numeric, unique per day), Authorization Bearer (needs the token from the previous point);

Also to confirm in the sandbox: that ShopeePay accepts a plain 200 instead of its documented answer body `{"responseCode":"2005600","responseMessage":"Successful"}` (the kernel cannot send it); the doc pages elide the path prefix (`.../v1.1/debit/payment-host-to-host`); the spec uses no prefix. The value of
`additionalInfo.transactionType` for a refund is in ShopeePay's Common Objects (transaction types), so it is an input.

## Contract 0077 (request signing): what closed, what remains

Behaviour unchanged (still `experimental:`). Of the three signatures, contract 0077 makes the token one expressible (`rsa-sha256`
over `client_id|X-TIMESTAMP`, `timestamp_offset: '+07:00'`) and the transaction one almost (`{request.digest_hex}`; ShopeePay's
string uses `path+query`, and the query is not in `{request.target}`). Still missing: the token fetch and store with a placeholder
for the stored token, an action-level `sign:` (RSA for the token call, HMAC-SHA512 for the rest) and RSA verification of the
notification (inbound RSA is out of scope of 0077).

## Sources (read 26 Nov 2026)
- https://product.shopeepay.co.id/integration/api/checkout-with-shopeepay/
- https://product.shopeepay.co.id/integration/api/notify-transaction-status/
- https://product.shopeepay.co.id/integration/api/refund-a-payment/
- https://product.shopeepay.co.id/integration/api/access-token/
- https://product.shopeepay.co.id/integration/get-started/go/
- https://product.shopeepay.co.id/integration/common-objects/
