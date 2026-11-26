# Paxel

Same-day and next-day parcel delivery by Paxel couriers. Source: the public Postman collection "PAXEL ECOMMERCE V3 -
BLIBLI" (an API and webhook spec for eCommerce merchants). Actions: rates by city, create shipment, track shipment, list
shipments by created date, cancel shipment. One trigger, `shipment_status`.

## Auth setup (owner)
The collection says "for staging and production host please contact our support". Ask Paxel Support
(https://www.paxel.co/contact-us.php, or corporate sales salescorp@paxel.co) for: the host (staging and production),
the API key (header `X-Paxel-API-Key`, form `ECOM....`) and the API secret. Enter host (without `https://` and `/v1`),
API key and API secret. Add the production host to `hosts` in `connector.rk` when you get it.

## Webhook
Give Paxel this URL: `/hooks/<org>/paxel/shipment_status`. One URL carries every status (RPC created, RTP, COL, PAPV
picked up, PRJL, POD, COD, PDO delivered, UNDLM, HAPH, RAP, RTN). `delivered`, `failed`, `picked_up` and `status` come
from a re-read of the shipment (`confirm: track_shipment`), not from the pushed body. Pushed values for people to read:
`driver_name`, proof photo and signature URLs, `collect_money_raw` (COD). The spec has no tracking URL and no plate.
After create shipment (whose answer is not documented) take the `airwaybill_code` from the RPC push or from
`get_shipments_by_date`, matched on `reference` (invoice number). Key work on `shipment_ref` + `status`.

## Needs from the kernel
- Webhook check: `X-Paxel-Signature` = SHA-256 of last 6 characters of `airwaybill_code` + first 2 characters of
  `latest_status` + API secret. Needs substring of body fields in `verify.signature.concat`. See
  `experimental.webhook_verify`.
- Request signature `X-Paxel-Signature` on create and cancel: the collection gives no formula. Ask Paxel; until then
  `create_shipment` and `cancel_shipment` cannot be sent (`experimental.request_signature`). Rates, tracking and list
  need only the API key and work.

## Unconfirmed
Base paths (`/v1` for rates, tracking, list, cancel; `/v3` for create, from the variable name `ecom-url-v3`), whether
tracking returns codes (PDO) or words (Delivered; the flags accept both), the `dimension` format, the `payment_type`
codes (only `CRD` is shown), and what the `Authorization` header on the push holds.

## Sources
- https://documenter.gw.postman.com/view/metadata/T1LLE85x (collection JSON: https://documenter.getpostman.com/api/collections/5240660/T1LLE85x)
- https://www.paxel.co/contact-us.php
