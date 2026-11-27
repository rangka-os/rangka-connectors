# dana

DANA Open API, Payment Gateway (Gapura) hosted checkout. Status: Spec, no account used, fixtures are synthetic. Covers `create_order`
(redirect URL), `get_status`, `cancel_order`, `refund_order` and the `payment_notified` webhook (Finish Notify).

Money: whole rupiah in; DANA wants "150000.00" and the spec appends ".00". The webhook is unverifiable today (rule 11): `paid` and
`cancelled` are the constant `false == true`, the raw `status` and amounts are exposed, and flows take money only from `get_status`
(`paid` = status 00). The real expressions are under `experimental.emit`.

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
- Still missing: RSA verification of DANA's notification (`X-SIGNATURE` over the relative path `/v1.0/debit/notify`,
  `X-TIMESTAMP`, body; inbound RSA is out of scope of 0077). Until then the kernel answers 401 to every notification (fails closed).
  `confirm:` cannot stand in: it takes a GET action, DANA's status call is a POST.

## UNVERIFIED (could not read the doc pages, which time out; fields are from DANA's SDK docs)
- sandbox host: doc pages say `gateway-mp-sit.dana.id`; the SDK README says `api.sandbox.dana.id` (not used here);
- the string to sign, the CHANNEL-ID value, whether an access token is needed;
- response codes and the full latestTransactionStatus list of a notification (SDK lists 00 and 05; status call: 00, 01, 02, 05, 07);
- which `additionalInfo.mcc` value to use; refund/cancel on the hosted flow; cancel and refund response codes (assumed 2005700 and 2005800 in fixtures, synthetic).

## Sources
- https://dashboard.dana.id/api-docs-v2/ (create-order-hosted, hosted-checkout guide, overview)
- https://github.com/dana-id/dana-node (docs/payment_gateway/v1/Apis/PaymentGatewayApi.md and Models, docs/webhook/v1)
