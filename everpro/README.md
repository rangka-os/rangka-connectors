# Everpro

Multi-courier shipping through Everpro's partner Open API.

## What it covers

Actions: `search_locations`, `get_rates`, `create_order` (idempotent on `client_order_no`, our reference; COD in whole rupiah), `request_awb`, `get_awb`, `get_order`, `get_tracking`, `cancel_order`.
Triggers (one URL each, as Everpro takes a URL per callback): `tracking_updated` (flags `delivered`, `failed`, `on_the_way`; `shipment_ref`, `waybill`), `awb_assigned`, `last_mile`. The bulk-order callback is not declared.

## Setup for the owner

1. Everpro gives the client key, client secret, the production host and the callback key at onboarding (contact Everpro). Sandbox host: `client-api-sandbox.everpro.id`.
2. Get a token with `POST /auth/v1/token` (`client_key`, `client_secret`); enter it as the access token. It lives 24 hours.
3. Everpro dashboard > Pengaturan > Konfigurasi: set the callback URLs `/hooks/<org>/everpro/tracking_updated` and `/hooks/<org>/everpro/awb_assigned`. If the dashboard offers a single callback URL, register `tracking_updated` only (it carries the status flags). The last mile URL (`/hooks/<org>/everpro/last_mile`, JNE, JNT, SiCepat, SAP, IDX only) is set by Everpro Support.
4. Enter the callback key (header `x-everpro-key`) as the callback key; the triggers compare it.

## Needs from the kernel

- Token exchange: the Bearer token comes from `POST /auth/v1/token` and expires daily. Until the kernel can run that exchange (`experimental.token_exchange`), the owner must paste a fresh token every day.

## To confirm on a sandbox

- The create-order answer is documented without a `data` wrapper; the generate-AWB endpoint lists no body.

## Sources

- https://developer.everpro.id/ (Open API 1.0.0; callbacks AWB, Tracking, Last Mile)
- https://developer.everpro.id/prepaid/ (prepaid flavour, not used)
