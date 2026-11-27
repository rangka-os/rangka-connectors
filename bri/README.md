# BRI (BRIAPI SNAP BI)

Balance inquiry, account inquiry and transfer to a BRI account through BRIAPI SNAP BI. The shared SNAP description is in
[`../snap_bi/README.md`](../snap_bi/README.md).

**Status: spec only. The kernel cannot call it yet** (see "Needs from the kernel").

## What was read

The BRI developer portal (developers.bri.co.id) sits behind a bot filter that refused most page reads. Fully read:
Intrabank Transfer v1.0 (`account-inquiry-internal`, `transfer-intrabank`: fields, headers, response codes, sandbox host
`sandbox.partner.api.bri.co.id`). Path only: balance inquiry `/snap/v1.0/balance-inquiry` (fields taken from the SNAP
standard). Not read, so not in the connector: bank statement (search results show v2.x, `snap/v2.0/bank-statement`, with
`fromDateTime` and `toDateTime` mandatory), interbank transfer (`api-account-inquiry-external-interbank-transfer`),
transaction status inquiry (`api-transaction-status-inquiry`), BRIVA and Transfer to VA SNAP pages, and any VA payment
notification (inbound). Read them from a browser with the owner's portal login before adding actions or a trigger; an
inbound notification must come with its signature rule (rule 11) before it may carry `paid`.

**Versions: v1.0 is likely superseded; v2.0 is the first thing to check.** The paths in the connector are v1.0, as read.
BRI has pages for `/intrabank/snap/v2.0/account-inquiry-internal` (version table of 29 Jan 2024,
https://developers.bri.co.id/en/snap-bi/api-account-inquiry-internal-intrabank-transfer-v11), Fund Transfer Internal v3.0
and Interbank Transfer v3.0. These were not readable (bot filter, also with a browser User-Agent), so the connector keeps
v1.0 and nothing newer is guessed. Check them with the owner's portal login and update paths and fields before a real call.

## Actions

`balance_inquiry`, `account_inquiry_internal`, `transfer_intrabank`. Amounts are SNAP text (`"100000.00"`) in
`amount_value`; answers emit whole rupiah plus `*_raw`. Any answer BRI does not list (500, 504) is pending, not failed:
check with BRI before sending the same transfer again (no status action yet).

## Set up (owner)

1. Create an application on developers.bri.co.id and request SNAP BI products: client ID, client secret, `X-PARTNER-ID`.
2. Generate an RSA key pair, give BRI the public key, keep the private key (PEM) for `private_key`.
3. Get the 5-character `CHANNEL-ID` from BRI, and confirm with BRI that the production host in `environments:` is the one for your account.
4. Until the kernel fetches the B2B token, paste a fresh `access_token` for tests.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox.partner.api.bri.co.id`; production uses `partner.api.bri.co.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

Same gaps as `bni`: B2B token with SHA256withRSA (`experimental.token`) and the service signature (`experimental.sign`:
HMAC-SHA512 over `METHOD:path:token:hex(sha256(minified body)):timestamp`). `auth.sign` cannot express it (newline join,
base64 digest, body not minified, UTC `Z` timestamp, no token placeholder; checked in `sign.go`). Full list in
`../snap_bi/README.md`.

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

- https://developers.bri.co.id/en/snap-bi/intrabank-transfer (read)
- https://developers.bri.co.id/en/snap-bi/apidocs-balance-inquiry-snap-bi (path from search result)
- https://developers.bri.co.id/en/snap-bi/api-account-inquiry-internal-intrabank-transfer-v11 (v2.0, not read)
- https://developers.bri.co.id/en/snap-bi/api-bank-statement-snap-bi, .../api-transaction-status-inquiry,
  .../api-account-inquiry-external-interbank-transfer, .../apidocs-virtual-accounttransfer-va-snap-bi (not read)
