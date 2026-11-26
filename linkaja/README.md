# linkaja (research note)

## Status
No `connector.rk`. A web search found no public LinkAja developer portal; LinkAja is documented only by payment providers.

## What exists
- Through gateways: DOKU (https://developers.doku.com/accept-payments/direct-api/non-snap/e-wallet/linkaja), Xendit (https://docs.xendit.co/docs/linkaja), Faspay (https://docs.faspay.co.id/merchant-integration/api-reference-1/debit-transaction/e-money-channel-integration-guide/linkaja-integration-guide), Airwallex, PPRO, Antom, Rapyd. Each is that provider's API, not LinkAja's.
- Tazapay notes that LinkAja takes full refunds only.

## How to get access
Direct integration is by a business contract with LinkAja. Most merchants take LinkAja through Xendit or DOKU. Both Xendit and DOKU document LinkAja as a channel; `xendit/` and `doku/` are the connectors to extend if LinkAja is needed.

## What the connector would do
A direct one would create a payment (redirect or app link), check status and take a notification. Not specified until LinkAja shares docs.

## Sources
- The gateway pages above.
