# GoSend (Gojek) - research note

## Status
No connector. GoSend's business API is partner-only: no endpoint reference is public.

## What exists
- GoSend API integration lets a partner (marketplace, e-commerce, ERP) book Instant (24 hours) and Same Day (8:00 to
  17:00) deliveries, and GoSendCar for items over 20 kg, from its own system, with price and distance from latitude and
  longitude (street addresses are not accepted), a "Pick Up" trigger that searches a driver, a booking details API for
  status, cancellation until a driver has picked the item, and webhooks that push order status to the partner.
- The GK order number (format `GK-11-7xxxxx`) doubles as the airway bill.
- Staging environment: https://ecommercetools-integration.gojek.com/ . Third-party directories mention
  `api.gojekapi.com` as the base URL; that is not from Gojek and is not used here.

## How to get access
Contact the Gojek Business Development team (apigosend.support@gojek.com, copy gosend.partnership@gojek.com). They set
up a staging environment and give a Client ID and Pass Key. Integration typically takes 1 to 2 months, the integration
fee cannot be waived, standard insurance covers goods up to IDR 10 million (claim within 7 days).
GoBiz Open API (OAuth 2.0 at accounts.go-jek.com) is a different, merchant-side system, not GoSend booking.

## What the connector would do
Same shape as `lalamove` and `grabexpress`: get price, book (idempotent on Rangka's reference), cancel, booking details
(status, driver name and plate, tracking link), and one status webhook trigger with `delivered`, `failed`, `picked_up`
and `shipment_ref`. Auth would be Client ID and Pass Key headers. Paths, fields and webhook verification are not public,
so none are guessed. Until then use `biteship`, which already lists GoSend as one of its couriers.

## Sources
- https://www.gojek.com/en-id/gosend/api/faq
- https://www.gojek.com/en-id/gosend/integrate/
