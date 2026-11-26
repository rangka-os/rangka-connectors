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

## Sources

- https://permatabank.com/id/digital-channel/permataapi (PermataAPI page, 403 to fetch)
- https://permatabank.com (PermataAPI RIPLAY PDF, not readable)
- developers.permatabank.com (lookup failed, unverified: may or may not exist)
- DOKU's Permata VA SNAP page (third-party, not Permata's own documentation)
- https://apidevportal.bi.go.id/snap/api-services (the standard)
