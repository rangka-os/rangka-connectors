# Lion Parcel

Direct client API of Lion Parcel (Indonesia): corporate rate check, STT booking (the order and its waybill), tracking, and a
status webhook.

Status: Spec (public API reference at docs.lionparcel.com; synthetic fixtures in `fixtures/`; no account used).

## Covers

- Trigger `status_updated` (webhook, one URL): emits `shipment_ref`, `waybill` (the STT number, null before one exists),
  `shipment_id`, `reference` (our `stt_no_ref_external`), `status` (the code in the body), `reason`, `remarks`,
  `confirmed_status`, and the flags `delivered`, `failed`, `on_the_way`.
- Actions: `get_rates` (client rate check), `create_booking` (STT Booking for Client), `get_tracking`.
- Not covered: pickup-collection flow (Create Shipment PICKUP, Request Pickup, Cancel Shipment by shipment id), CBP and POS
  booking, COD International, label PDFs, STT Detail. **No cancel action**: the only documented cancel is for a pickup-flow
  `shipment_id` that is not yet an STT; the docs give no cancel for an STT made by `/client/booking`. Ask Lion Parcel.

## Setup (owner)

1. Contact the Lion Parcel Sales/Integration team (docs.lionparcel.com, "Contact Sales"). They issue a staging token, and
   after UAT the live tokens by email: one per purpose (rate check, create order, tracking) and per 3LC area. Each branch or
   fulfilment centre needs its own booking credential. Fill `rate_token`, `booking_token`, `tracking_token` (all Bearer).
2. Choose the environment (sandbox or production).
3. Give Lion Parcel the webhook URL: `https://<your-rangka-host>/hooks/<org>/lion_parcel/status_updated`.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-stg-middleware.thelionparcel.com`; production uses `api-middleware.lionparcel.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Flow

`get_rates` returns one row per product with `total_tariff`; the flow picks `product` and passes it, with the commodity code,
to `create_booking`. The answer holds `data.stt[0].stt_no`, emitted as `shipment_ref` and `waybill`. `reference` is sent as
`stt_no_ref_external`: Lion Parcel refuses a reused one, so a retry cannot ship twice. `get_tracking` takes the STT number,
our reference or a shipment id (`q`).

## How the webhook is trusted

The docs show no signature. They say only that if the client wants a token in the headers, Lion Parcel sends "the same token
used when the Order was Created", without naming the header, so the spec does not compare it (`experimental.webhook_token`:
ask Lion Parcel for the header name, then verify `header` + `equals: auth.booking_token`). Meanwhile the trigger uses
`confirm: get_tracking`: it re-reads the status from Lion Parcel for the STT or shipment id in the body, and the `delivered`,
`failed` and `on_the_way` flags come from that answer (`confirmed_status`), never from the body. `status` is the raw body code.
Status codes come from the docs' Status Tracking page, not the webhook page (which shows only SHPCRT, BKD and a few sample bodies): `POD` is delivered; `DEX`, `RTS`, `RTSHQ`, `SCRAP`, `CNX`, `CSTCNC`,
`ADMCNC`, `CRRNFD`, `MISSING`, `DAMAGE` count as failed (`DEX` is retryable).

## Needs from the kernel

Nothing blocking. Optional: the webhook header token (`experimental.webhook_token`) once Lion Parcel names the header.

## Notes to confirm

- The docs' landing page shows tracking as `/v3/stt/track/q=<no>` while the API Tracking page documents
  `GET /v3/stt/track?q=`; the spec follows the API Tracking page.
- The booking body example has `stt_is_dfod`; the field table lists `stt_is_woodpacking` only. `stt_is_dfod` is not sent.

## Sources

- https://docs.lionparcel.com/api/api-reference-en/introduction/introduction (index at https://docs.lionparcel.com/llms.txt)
- Base URL, Authentication, Client Rate Check, STT Booking for Client, API Tracking, Webhook Collection, Sample Webhook,
  Status Tracking, Cancel Shipment API (all under `/api/api-reference-en/`)
