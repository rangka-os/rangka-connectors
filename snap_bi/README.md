# SNAP BI (Standar Nasional Open API Pembayaran): shared standard for the bank connectors

Read by `bca`, `mandiri`, and the other bank and aggregator connectors (BRI, BNI, CIMB, Permata, BSI, Jago, ...).
There is no connector here, only the standard and the list of what the 0.5 kernel can and cannot express.

## Owner and sources
SNAP was issued by Bank Indonesia (launched 17 Aug 2021). Since 1 Sep 2023 Bank Indonesia has handed management of
SNAP, including the Developer Site, to ASPI (Asosiasi Sistem Pembayaran Indonesia) as self-regulatory organisation
(BI press release and press coverage: https://www.bi.go.id/id/layanan/Standar/SNAP, Metro TV, Republika, Fortune IDN of
1-2 Sep 2023). Treat ASPI's developer site as current: https://apidevportal.aspi-indonesia.or.id (its service list: balance
information, transaction history, credit transfer, debit transfer, security, registration, administration);
apidevportal.bi.go.id/snap is historical. The per-service pages of the ASPI site did not render for the research (service codes, bodies). What follows is therefore
cross-checked from banks and aggregators that implement SNAP: BCA (https://developer.bca.co.id/en/Dokumentasi), BRI
(https://developers.bri.co.id/en/snap-bi/apidocs-balance-inquiry-snap-bi), Faspay
(https://docs.faspay.co.id/merchant-integration/api-reference-1/snap/signature-snap), NICEPay
(https://docs.nicepay.co.id/en/nicepay-api-snap-payout-balance-inquiry-disbursement), Midtrans
(https://docs.midtrans.com/reference/error-mapping), Durianpay. Where only one source gave a value it says so. Each bank
sets its own base URL, path prefix (BCA `/openapi/v1.0/...`, BRI `/snap/v1.0/...`), partner and channel values.

## 1. B2B access token (asymmetric)
`POST {base}/.../v1.0/access-token/b2b`, body `{"grantType":"client_credentials"}`.
Headers: `X-TIMESTAMP` (ISO 8601 with offset, `2026-11-20T10:00:00+07:00`), `X-CLIENT-KEY` (client id),
`X-SIGNATURE` = Base64(SHA256withRSA(partner private key, `clientId|X-TIMESTAMP`)); the partner registers the matching
public key (x.509) with the bank. Answer: `accessToken`, `tokenType` (Bearer), `expiresIn` (BCA: 900 seconds).

## 2. Transaction signature (symmetric), every service call
`Authorization: Bearer <accessToken>` and
`X-SIGNATURE` = Base64( HMAC-SHA512(client secret, StringToSign) ) with

    StringToSign = HTTPMethod ":" EndpointUrl ":" AccessToken ":" Lowercase(HexEncode(SHA-256(minify(RequestBody)))) ":" X-TIMESTAMP

EndpointUrl is the relative path with percent-encoded, sorted query parameters; an empty body hashes the empty string
(BCA). Some partners (Faspay, for its own inbound scheme) use the asymmetric variant (`METHOD:path:hex(sha256(body)):ts`
signed SHA256withRSA, no token); do not mix the two.
Headers on every call: `X-TIMESTAMP`, `X-SIGNATURE`, `X-PARTNER-ID` (partner id, often the client id),
`X-EXTERNAL-ID` (unique reference per request, numeric and unique per day at BCA), `CHANNEL-ID` (bank/channel value,
BCA `95051` KlikBCA Bisnis, `95231` Virtual Account), `Content-Type: application/json`, optional `ORIGIN`.
Money is `{"value":"10000.00","currency":"IDR"}`: a string with two decimals.

## 3. Services (path suffix, service code)
| Service | Path (v1.0 unless noted) | Service code | Sources |
|---|---|---|---|
| Balance inquiry | `/balance-inquiry` | 11 | BRI, NICEPay, Durianpay, Finpay, BCA error list (`4001100`) |
| Bank statement | `/bank-statement` (BRI v2.0) | 14 | BCA (`4291400`, `5001400`, success sample `2001400`) |
| Intrabank transfer | `/transfer-intrabank` | 17 | BCA (`2001700`), BRI |
| Interbank transfer | `/transfer-interbank` | 18 | BCA (`2001800`), Durianpay |
| Interbank transfer RTGS | bank specific | 22 | BCA (transfer status serviceCode list) |
| Interbank transfer SKN | bank specific | 23 | BCA (transfer status serviceCode list) |
| Internal account inquiry | `/account-inquiry-internal` | 15 | BCA (`2001500`) |
| Transfer status inquiry | `/transfer/status` | 36 | BCA (`2003600`), Durianpay |
| VA inquiry (bank to partner, inbound) | `/transfer-va/inquiry` | 24 | BCA (`2002400`) |
| VA payment flag (inbound) | `/transfer-va/payment` | 25 | BCA (`2002500`) |
| VA status (outbound) | `/transfer-va/status` (BCA v2.0) | 26 | BCA (`2002600`) |
| VA payment from intrabank | `/transfer-va/payment-intrabank` (BCA v2.0) | 32 | BCA (`2003200`), Midtrans |
| Payment to VA from intrabank (status serviceCode) | | 33 | BCA transfer status list |
| VA notify payment intrabank | `/transfer-va/notify-payment-intrabank` | 34 | BCA (`2003400`) |

BCA's balance success sample shows `2001400`; the standard and BCA's own error list say `2001100`. Confirm in the sandbox
and never gate logic on that code. Every code here was read on BCA's documentation page
(https://developer.bca.co.id/en/Dokumentasi, 27 Nov 2026) or in the bank/aggregator pages named in section "Owner and
sources"; confirm against the ASPI developer site before relying on one for another bank.

## 4. Response codes
`responseCode` is 7 digits: HTTP status (3) + service code (2) + case code (2). Success `200` + service + `00`
(`2001100` balance, `2002500` VA payment). `202` + service + `00` is "request in progress" (BCA `2023300`).
Case codes seen in sources (Midtrans/NICEPay mapping, BCA): `00` bad request or unauthorized (`400xx00`, `401xx00`),
`01` invalid field value, not found or duplicate (`400xx01`, `404xx01`, `409xx01`), `02` amount below minimum or missing
field, `09` dormant account, `11` account not found (`404xx11`), `14` insufficient funds (`403xx14`), `18` closed
account (`403xx18`), `500xx01`/`500xx02` server or unreachable service, BCA statement limit `4291400`. The full table is
on the ASPI site and each bank's own list; never assume a code means the same thing across banks.
A 5xx or timeout on a transfer means unknown: BCA says to check the account statement (or run the transfer status
inquiry) before retrying (`5001701`, `5001801`); NICEPay and Midtrans say the same.

## 5. What the 0.5 kernel can express
Source: rangka-os/kernel/internal/connectors/sign.go and rangka-os/schema/0.5/connector.json `auth.sign`.
`alg` allows `hmac-sha512`, `encoding` allows `base64`, a `header`, a `prefix` and `lines`, so the shape of the symmetric
signature exists. It cannot be written, because of five gaps:

1. Lines are joined with `\n`, SNAP joins with `:`.
2. `{request.digest}` is base64(SHA-256(body)); SNAP wants lowercase hex.
3. The body is hashed as sent; SNAP hashes the minified JSON.
4. `{request.timestamp}` is UTC `2006-01-02T15:04:05Z`; SNAP needs `X-TIMESTAMP` in ISO 8601 with offset
   (`+07:00`), and the same value inside the string.
5. There is no placeholder for the bearer access token (and the token is a short-lived value the kernel would have to
   fetch and refresh).

Not expressible at all: the B2B token (SHA256withRSA signature, no asymmetric signing, no token endpoint refresh that
signs; `auth.type: oauth2` refreshes with `grant_type=refresh_token` only). Every SNAP connector therefore keeps the
signature, the timestamp header and the token under `experimental:` and lists "Needs from the kernel" as this section.
Inbound SNAP webhooks (VA inquiry and payment, transfer notifications) are signed with the same recipe and cannot be
verified: per rule 11 their money flags are the constant `"false == true"`, raw amounts are emitted as `*_raw`
(`"10000.00"` strings), and flows take money from a status action.

## 6. Notes for other banks
BSI's interface may be proprietary rather than SNAP (unconfirmed). Vendors that do publish SNAP-shaped APIs (BRI, BNI,
Permata, CIMB, Jago through partners) should reuse the table above and the five gaps. Banks without public docs get a
research note and no `connector.rk` (see `../mandiri/README.md`).
