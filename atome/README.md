# Atome

Atome buy-now-pay-later (Indonesia; the same API serves SG, MY, TH and PH): create a payment, send the customer to
Atome's page, get a callback when the payment changes, check a payment, cancel it before it is paid, refund it after.

Covers (Atome Payment API v2, online integration): `create_payment`, `get_payment`, `cancel_payment`,
`refund_payment`, and the trigger `payment_notified`. `paid` is true only when Atome's own `get_payment` answer says
PAID with no refund on it; `refunded` is true for a full or partial refund. Amounts are whole rupiah (minimum
Rp50,000 per payment).

## Owner setup

1. Ask your Atome account manager for a test and a live account: Atome issues a user name and password (HTTP Basic),
   a callback signing secret, and turns on your country.
2. Make the credential: `echo -n 'username:password' | base64`. Put the result in `credentials`, the signing secret in
   `callback_secret`.
3. Give Atome the callback address (also sent as `callback_url` of every `create_payment`):
   `https://<your host>/hooks/<org>/atome/payment_notified`. Atome's outbound IPs are listed on
   https://doc.apaylater.com/v2/ for your firewall.
4. A flow that records money starts with `if: event.paid` and holds `gateway_ref` in `gateway_ref_claim`.

A payment expires after 12 hours. For a new page after an expired or cancelled one, call `create_payment` again with
`attempt` 2 to 9 (the reference id becomes `<invoice>_<attempt>`).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api.apaylater.net`; production uses `api.apaylater.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Basic auth with a password: the `basic` type sends the first secret as the user name with an empty password, so the
  credential is pasted as one base64 secret and sent in an `Authorization: Basic` header. A `basic` type with a user
  name and a password field would make that one step simpler.
- Not a gap but to confirm with the account manager: the encoding of the `X-Signature` HMAC (hex is assumed; set
  `verify.signature.encoding: base64` if Atome says so). A wrong encoding refuses every callback (401), it never
  accepts a bad one.

## Sources

- https://doc.apaylater.com/v2/ and its OpenAPI file https://doc.apaylater.com/v2/swagger.yaml (read 26 Nov 2026)
