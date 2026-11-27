# Everpro

Multi-courier shipping through Everpro's partner Open API.

## What it covers

Actions: `search_locations`, `get_rates`, `create_order` (idempotent on `client_order_no`, our reference; COD in whole rupiah), `request_awb`, `get_awb`, `get_order`, `get_tracking`, `cancel_order`.
Triggers (one URL each, as Everpro takes a URL per callback): `tracking_updated` (flags `delivered`, `failed`, `on_the_way`; `shipment_ref`, `waybill`), `awb_assigned`, `last_mile`. The bulk-order callback is not declared.

## Setup for the owner

1. Everpro gives the client key, client secret, the production host and the callback key at onboarding (contact Everpro). Sandbox host: `client-api-sandbox.everpro.id`.
2. Enter `client_key` and `client_secret` (and `api_host`). Leave `access_token` and `expires_at` empty: the kernel posts the JSON
   `{client_key, client_secret}` to `https://<api_host>/auth/v1/token`, reads `data.token` and `data.expires` (24 hours) and
   renews the token itself. Requires the rangka-os release carrying contract 0084 (OAuth2 grants).
3. Everpro dashboard > Pengaturan > Konfigurasi: set the callback URLs `/hooks/<org>/everpro/tracking_updated` and `/hooks/<org>/everpro/awb_assigned`. If the dashboard offers a single callback URL, register `tracking_updated` only (it carries the status flags). The last mile URL (`/hooks/<org>/everpro/last_mile`, JNE, JNT, SiCepat, SAP, IDX only) is set by Everpro Support.
4. Enter the callback key (header `x-everpro-key`) as the callback key; the triggers compare it.

## Needs from the kernel

- Nothing for the token. Only the sandbox host is in `hosts:` because it is the only one the docs name: add the production
  host Everpro gives you to `hosts:` before going live.
- `data.expires` has no unit in the docs; it is read as seconds (86400 is the documented 24 hour life).

## To confirm on a sandbox

- The create-order answer is documented without a `data` wrapper; the generate-AWB endpoint lists no body.

## Sources

- https://developer.everpro.id/ (Open API 1.0.0; callbacks AWB, Tracking, Last Mile)
- https://developer.everpro.id/prepaid/ (prepaid flavour, not used)
