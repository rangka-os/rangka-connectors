# PermataBank API (research note)

## Status

No `connector.rk`. We found no public developer portal or API documentation for PermataBank that we could open. Searches return only a
RIPLAY product summary PDF ("PermataAPI",
https://permatabank.com/sites/default/files/2024-07/RIPLAY%20Umum%20-%20PermataAPI.pdf, which refused our download with
HTTP 403) and aggregators (Faspay, WINPAY) that list a Permata virtual-account channel. Nothing there gives paths, headers
or schemas, and we could not confirm that PermataAPI itself is SNAP BI. Not guessed.

## What exists

- PermataAPI looks like a corporate, partner-gated service: access and the specification come through the bank under
  contract.
- Aggregators already integrate a Permata VA (Faspay channel code 402, Dynamic VA), so a company that only needs to be paid
  by Permata VA can use the `faspay` connector instead.

## How to get access

Ask a Permata relationship manager or the corporate banking desk for PermataAPI onboarding: contract, sandbox
credentials, the specification, and (if it is SNAP) the RSA public-key registration SNAP needs.

## What the connector would do

If PermataAPI is SNAP BI: the core set (balance inquiry, account inquiry, transfer intrabank/interbank, transfer status,
VA payment notification) described in [`../snap_bi/README.md`](../snap_bi/README.md), once the specification is available
and the kernel can do the SNAP RSA token and the HMAC-SHA512 service signature.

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

- https://permatabank.com/id/digital-channel/permataapi (PermataAPI page, 403 to fetch)
- https://permatabank.com (PermataAPI RIPLAY PDF, not readable)
- developers.permatabank.com (lookup failed, unverified: may or may not exist)
- DOKU's Permata VA SNAP page (third-party, not Permata's own documentation)
- https://apidevportal.bi.go.id/snap/api-services (the standard)
