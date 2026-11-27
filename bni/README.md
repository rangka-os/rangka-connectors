# BNI (SNAP BI)

Balance inquiry, account inquiry (BNI and other banks), transfer to a BNI account, transfer to another bank, and transfer
status, through BNI Digital Services SNAP BI. The shared SNAP description (headers, token, signature, response codes,
`latestTransactionStatus`) is in [`../snap_bi/README.md`](../snap_bi/README.md).

**Status: spec only. The kernel cannot call it yet** (see "Needs from the kernel").

## Actions

| Action | Path | SNAP code |
| --- | --- | --- |
| `balance_inquiry` | `/snap-service/v1/balance-inquiry` | 2001100 |
| `account_inquiry_internal` | `/snap-service/v1/account-inquiry-internal` | 2001500 |
| `account_inquiry_external` | `/snap-service/v1/account-inquiry-external` | 2001600 |
| `transfer_intrabank` | `/snap-service/v1/transfer-intrabank` | 2001700 |
| `transfer_interbank` | `/snap-service/v1/transfer-interbank` | 2001800 |
| `transfer_status` | `/snap-service/v1/transfer/status` | 2003600 |

Amounts are SNAP text (`"100000.00"`), passed as `amount_value`; answers emit whole rupiah plus `*_raw`.
`transfer_status` emits `paid_out`, `failed`, `refunded` from `latestTransactionStatus` (00, 06 or 05, 04). A transfer
answer of 2001700 or 2001800 is acceptance only: a flow books the money from `transfer_status`.

## Set up (owner)

1. Register an application in BNI Digital Services (Menu Applications): you get the client ID, API key and API secret.
2. Generate an RSA key pair, give BNI the public key, keep the private key (PEM) for the `private_key` field.
3. Ask BNI for the `CHANNEL-ID` and for production access (contract). Sandbox host `sandbox.bni.co.id`, production
   `api.bni.co.id`.
4. Until the kernel fetches the B2B token, paste a fresh `access_token` (short lived) for tests.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox.bni.co.id`; production uses `api.bni.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## No trigger

BNI publishes no SNAP VA payment notification and no SNAP bank statement in the public SDK or portal pages we could read,
so there is no webhook and no `statement` action. If BNI gives the owner those specs under contract, add them here.

## Needs from the kernel

All of these also apply to `bri` and the SNAP banks; the complete list is in `../snap_bi/README.md`.

- B2B token: `POST /snap/v1/access-token/b2b`, header `X-SIGNATURE` = base64(SHA256withRSA(private key,
  `clientId|timestamp`)), timestamp `yyyy-MM-ddTHH:mm:ss+07:00`. Described in `experimental.token`.
- Service signature: `X-SIGNATURE` = base64(HMAC-SHA512(api_secret, `METHOD:path:token:lowercase-hex(sha256(minified
  body)):timestamp`)). `auth.sign` with `hmac-sha512` cannot express it: lines are joined with a newline, not `:`;
  `{request.digest}` is base64, not hex; the body is hashed as sent, not minified; `{request.timestamp}` is UTC `Z`, not
  `+07:00`; no placeholder for the access token. Described in `experimental.sign`.
- Verified in `rangka-os/kernel/internal/connectors/sign.go` (`canonical`, `digest`, `signRequest`).

## Contract 0077 (request signing): what closed, what remains

rangka-os contract 0077 (needs the release that carries it) changed the picture for SNAP BI, but this connector's behaviour
is unchanged: it stays under `experimental:` and no action is promoted.

Closed by 0077:
- The B2B token signature is expressible: `auth.sign` with `alg: rsa-sha256`, `key: private_key`, `encoding: base64`,
  `header: X-SIGNATURE`, `timestamp_offset: '+07:00'`, `lines: ['{auth.client_id}|{request.timestamp}']`.
- Gaps 1 to 4 of the transaction signature (`snap_bi/README.md` section 5): one line with `:` literals replaces the newline
  join, `{request.digest_hex}` is the lowercase hex SHA-256, the body the kernel sends is already compact JSON (the "minified
  body"), and `timestamp_offset` gives the `+07:00` timestamp.

Remaining:
- **Token fetch and store**: the B2B token must be requested with that RSA signature, kept as a secret and refreshed before
  `expiresIn` (an `auth.token` step, its own contract), and the transaction signature needs a placeholder for the stored token
  (gap 5).
- **Per-action signing**: `auth.sign` signs every action of the connector; SNAP signs the token request with RSA and the
  transaction calls with HMAC-SHA512, so an action-level `sign:` is needed.
- The query string is not part of `{request.target}` (matters where a call has a query).
- Inbound notification verification (RSA/HMAC over the callback) is still missing; money flags stay `false == true` (rule 11).

## Sources

- BNI API documentation (login-walled): https://digitalservices.bni.co.id/documentation/public/en
- BNI official SDK, the public statement of paths and headers: `bnipython` 0.8.9 (https://pypi.org/project/bnipython/),
  https://github.com/bni-api/bni-python-sdk, `SnapBI` class, `utils.py` (signature), `httpClient.py` (token call)
- BI SNAP developer site: https://apidevportal.bi.go.id/snap/api-services
