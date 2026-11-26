# BSI (Bank Syariah Indonesia): research note

## Status
Research note only. No `connector.rk`. I found no public developer documentation from BSI (no developer portal,
no OpenAPI, no sandbox page) in searches on 27 Nov 2026, so no endpoint, field or header is written down here.

## What exists
- BSI is a SNAP BI bank. Aggregators list it as a SNAP virtual account bank (DOKU documents "BSI Virtual Account"
  with `CHANNEL-ID: H2H`), and BSI's annual report says it is aligning with SNAP (open banking, QRIS).
- Those aggregator pages describe the aggregator's own request to BSI, not a BSI-published spec for balance,
  statement or transfer.
- One third-party open-source project describes BSI's collection interface as proprietary REST/JSON, not SNAP. This
  conflicts with the aggregator view, so treat BSI's real interface (SNAP or proprietary) as unconfirmed.
- Bank Indonesia publishes the generic SNAP standard (service specs, security standard) at
  https://apidevportal.bi.go.id/snap/ . It is the standard, not BSI's implementation: BSI's base URL, partner
  service id, public key exchange and onboarding are bank-specific.

## How to get access
1. Contact BSI corporate banking / cash management (transaction banking) and ask for API / host-to-host (H2H)
   onboarding as a corporate customer or as a PJP partner.
2. Onboarding under SNAP normally means: sign the agreement, give BSI your public key (and IP whitelist and callback
   URL), receive client id / partner id, BSI's public key and the sandbox and production base URLs.
3. Collection through a payment gateway that already integrates BSI (DOKU, Midtrans, Duitku, Xendit) needs no
   direct BSI access and is already covered by those connectors in this repo.

## What the connector would do
Once docs are in hand (SNAP BI style):
- Actions: balance inquiry, bank statement, transfer intrabank / interbank, transfer status, and virtual account
  inquiry/payment handling.
- Trigger: VA payment notification, with the SNAP signature checked. Under rule 11 the money flags would be the
  constant `"false == true"` until the kernel can verify the signature (see below); flows then confirm through the
  status action.
- Amounts: SNAP carries `{value: "10000.00", currency: "IDR"}` as a string. The connector would emit whole rupiah
  and a `*_raw` field with the original string.

## Needs from the kernel (shared with every SNAP BI bank; see `snap_bi/README.md` for the standard)
- B2B access token: `X-SIGNATURE` = SHA256withRSA(clientId + "|" + timestamp) with the partner's private key. The
  kernel has no asymmetric signing (rule 5): `experimental`.
- Transaction signature: HMAC-SHA512 over `METHOD:path:accessToken:hex(sha256(minified body)):timestamp`. The
  0.5 `auth.sign` cannot express it. Checked in `kernel/internal/connectors/sign.go`: lines are joined with "\n"
  (SNAP uses ":"), `{request.digest}` is base64 (SNAP wants lowercase hex), the body is hashed as sent (SNAP wants it
  minified), the timestamp is UTC `...Z` (SNAP uses `+07:00` ISO 8601), and there is no placeholder for the bearer
  token. An extension (separator, hex digest, token placeholder, timestamp format) would be needed.
- Incoming notification signature: the same HMAC (or RSA on the bank's side), so it is not verifiable today.

## Sources
- https://apidevportal.bi.go.id/snap/ (SNAP standard, Bank Indonesia)
- https://developers.doku.com/accept-payments/direct-api/snap/integration-guide/virtual-account/bsi-virtual-account
- https://docs.midtrans.com/reference/bsi-virtual-account
- https://github.com/artivisi/payment-gateway (third-party; says BSI is proprietary REST/JSON)
