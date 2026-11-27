# GrabExpress

On-demand and same-day parcel delivery with Grab drivers. Actions: get quotes, create delivery, get delivery (status,
driver, tracking URL), cancel. One trigger, `delivery_status`.

## Auth setup (owner)
1. Sign a partnership with Grab (GrabExpress API is not self-serve); Grab issues staging and production credentials.
2. Enter Client ID and Client secret, and the API address: `partner-api.grab.com/grab-express-sandbox` (staging) or
   `partner-api.grab.com/grab-express` (live).
3. Request a token: `POST https://partner-api.grab.com/grabid/v1/oauth2/token` with `client_id`, `client_secret`,
   `grant_type=client_credentials`, `scope=grab_express.partner_deliveries`. Paste the `access_token` into Access
   token. It lasts about 7 days (`expires_in` 604799): renew it by hand until the kernel does.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `grab-express-sandbox`; production uses `grab-express`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Webhook
Give Grab this merchant notification URL: `/hooks/<org>/grabexpress/delivery_status`. Grab posts on every state change.
`delivered`, `failed`, `picked_up` and `status` come from a re-read of the delivery (`confirm: get_delivery`), since the
public docs describe no signature. `driver_name`, `driver_plate`, `tracking_url` (appears after pickup, expires after
48 hours) are the pushed values, for people to read. Key work on `shipment_ref` + `status`.

## Needs from the kernel
- OAuth 2.0 client credentials token fetch and renewal (0.5 only refreshes a stored token with `refresh_token`).
  See `experimental.oauth`.
- Ask Grab what `Authorization-Id` / `Authorization` carry on the push (the docs mark them Not Required and give no value). If it is a fixed token the owner and Grab agree, add `verify: {header: authorization, equals: auth.webhook_token}` and the flags may read the push directly. Until that is confirmed the trigger stays on `confirm`.
- Optionally a fixed shared `Authorization` header on the push (`experimental.webhook_verify`), if Grab agrees one.

## Unconfirmed
The cancelled status is written `CANCELED` in the GET table and `CANCELLED` in the webhook table; both count as failed.
Service type codes beyond `INSTANT` are as listed in the Grab docs; the page read was truncated at its end.

`reference` (merchantOrderID) may be null: the docs write `merchantOrderID` in requests but `merchantOrderId` in the create response table. Key flows on `shipment_ref`.

## Sources
- https://developer.grab.com/docs/grab-express/
- https://developer.grab.com/products/express-api
