# dana

DANA Open API, Payment Gateway (Gapura) hosted checkout. Status: Spec, no account used, fixtures are synthetic. Covers `create_order`
(redirect URL), `get_status`, `cancel_order`, `refund_order` and the `payment_notified` webhook (Finish Notify).

Money: whole rupiah in; DANA wants "150000.00" and the spec appends ".00".

## Webhook (requires the rangka-os release carrying contract 0086)
`payment_notified` verifies DANA's `X-SIGNATURE` (SNAP BI, SHA256withRSA) with DANA's public key (`dana_public_key`, from DANA; not
a secret): the signed string is `POST:<path of the notify url>:<hex SHA-256 of the body>:<X-TIMESTAMP>`. The path is the path of
your hook URL as DANA calls it (`/hooks/<org>/dana/payment_notified`), not the full URL, the timestamp is covered, and a
notification more than 15 minutes off is refused. With the signature verified, `paid` (status 00) and `cancelled` (status 05) are
real flags and the amount is DANA's. Limits, so you know what fails: the kernel hashes the body bytes exactly as received, while
DANA's own SDK also tries normalised (minified, un-escaped) forms, so a notification that is not byte-identical to what DANA signed is
refused (401, and DANA retries); there is no `confirm:` because DANA's status call is a POST. A flow that books money still calls
`get_status` (idempotent) and books from that answer, using the notification as the trigger.

## Setup for the owner
1. Register as a DANA merchant/partner, get Partner ID (X-PARTNER-ID), Merchant ID and DANA's public key; register your RSA public key.
2. Fill the connector fields. Sandbox host `gateway-mp-sit.dana.id`, production `api.saas.dana.id`.
3. Send `notify_url` = `https://<site>/hooks/<org>/dana/payment_notified` in every create_order (DANA only notifies when the order has it).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `gateway-mp-sit.dana.id`; production uses `api.saas.dana.id`. Unconfirmed: DANA's dashboard now lists `api.sandbox.dana.id` as the sandbox, and the production host could not be confirmed; check both with DANA before going live. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel
- Closed by rangka-os contract 0077 (needs that release): RSA request signing is expressible as `auth.sign` `rsa-sha256`
  (`METHOD:path:{request.digest_hex}:timestamp`, base64, `+07:00` timestamp). It is NOT moved out of `experimental.sign`, because
  three facts are unverified: whether DANA needs a B2B access-token step (if it does, the remaining gap is the token fetch and
  store, as for the SNAP banks), the format of `X-EXTERNAL-ID` (a numeric id per request; `{request.id}` is a dashed UUID), and the
  `CHANNEL-ID` value. Settle them with a sandbox call, then write the block.
- Done (contract 0086): RSA verification of DANA's notification. `confirm:` cannot stand in for status reads: it takes a GET
  action, DANA's status call is a POST.

## UNVERIFIED (could not read the doc pages, which time out; fields are from DANA's SDK docs)
- sandbox host: doc pages say `gateway-mp-sit.dana.id`; the SDK README says `api.sandbox.dana.id` (not used here);
- the string to sign of requests (the notification string follows the SDK's WebhookParser), the CHANNEL-ID value, whether an access token is needed;
- response codes and the full latestTransactionStatus list of a notification (SDK lists 00 and 05; status call: 00, 01, 02, 05, 07);
- which `additionalInfo.mcc` value to use; refund/cancel on the hosted flow; cancel and refund response codes (assumed 2005700 and 2005800 in fixtures, synthetic).

## Sources
- https://dashboard.dana.id/api-docs-v2/ (create-order-hosted, hosted-checkout guide, overview)
- https://github.com/dana-id/dana-node (docs/payment_gateway/v1/Apis/PaymentGatewayApi.md and Models, docs/webhook/v1)
