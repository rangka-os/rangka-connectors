# Bank Jago: research note

## Status
Research note only. No `connector.rk`. Bank Jago has no public developer portal or published API documentation that
I could find (27 Nov 2026). Nothing here is an endpoint spec.

## What exists
- No official developer portal, OpenAPI file or sandbox. Directory sites (openbankingtracker, apitracker) list no
  Bank Jago API products; the apitracker pages are placeholders. The API Evangelist repo is a third-party profile.
- Bank Jago is a SNAP BI participant in the sense that payment gateways accept it as a bank: Duitku lists it for
  SNAP virtual accounts (bank code 93600542) and NICEPAY maps it for SNAP payouts (conventional and the Sharia unit
  are separate codes). These are the aggregators' integrations, not Jago's own docs.
- Any direct API is therefore partner-only (contractual, by agreement), most likely through Jago's business /
  partnerships team or a BaaS program. Unconfirmed.

## How to get access
1. Ask Jago's business or partnerships team for API / SNAP onboarding (corporate account, "Jago for Business" or
   a BaaS partner agreement).
2. If granted, expect the standard SNAP onboarding: public key exchange, IP whitelist, callback URL, client id,
   sandbox and production URLs.
3. For collection or payouts today, use a gateway that already supports Jago (see DOKU, Duitku, NICEPAY, Xendit
   connectors).

## What the connector would do
Same set as `bsi/README.md`: balance, statement, transfer, transfer status, VA notification (money flags
`"false == true"` under rule 11 until the signature is verifiable), SNAP `{value, currency}` amounts emitted as
whole rupiah plus `*_raw`.

## Needs from the kernel
The shared SNAP BI gaps (SHA256withRSA B2B token, HMAC-SHA512 transaction signature that `auth.sign` lines cannot
express). Details in `bsi/README.md` and the SNAP standard at `snap_bi/README.md`.

## Sources
- https://www.openbankingtracker.com/provider/bank-jago
- https://docs.duitku.com/snap-api/en/ (Jago bank code)
- https://docs.nicepay.co.id/en/nicepay-code-api-snap-bank-code (Jago / Jago Syariah codes)
- https://apidevportal.bi.go.id/snap/ (SNAP standard)
