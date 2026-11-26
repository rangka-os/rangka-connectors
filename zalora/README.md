# Zalora (research note)

## Status

Research note, no `connector.rk`. The authorization page of Zalora Indonesia's Seller Center API is public; the order,
product and settlement references redirect to the Seller Center login, so no order status, field or path could be read
and none is written here. Writing the adapter for `marketplace/README.md` needs those references (a seller account).

## What exists (read from the public page)

Source: https://sellercenter-api.zalora.co.id/doc/authorization (ZLR instance).

- Base: `https://sellercenter-api.zalora.co.id/`, resources at `/v2/<target-api>`.
- OAuth client-credentials: in Seller Center > Settings > OAuth Applications create an application (the creating user needs
  the Seller Full Access Role; the user's read/write/delete permissions bound what the app can do). Seller Center issues an
  Application ID and Application Secret.
- Token: `POST https://sellercenter.zalora.co.id/oauth/client-credentials` with `grant_type=client_credentials` and
  `Authorization: Basic base64(application_id:application_secret)`; the answer's `expires_in` is 3600 (one hour). Each call
  then sends `Authorization: Bearer <access_token>`.
- TLS: version 1.0 is unsupported since July 2023; use TLS 1.3.

Integrator-sourced, not from Zalora's own pages: an older signed API-key scheme (UserID email + API key, a SHA256-based
`Signature` per request) is described by integrators and by sibling Seller Center deployments; do not build on it without
Zalora's own documentation. Partners (Ginee, Anchanto, Unicommerce, Omisell) publish Zalora setup guides.

## How to get access

1. Seller Center as a full-access user: Settings > OAuth Applications, create the application, copy the ID and secret.
2. Open the order, product and finance API pages after login (or ask the Zalora channel team) to read the statuses and fields.

## What the connector would do

The shared contract of `marketplace/README.md`: `order_changed`, `order_settled`, `update_stock` (absolute quantity with
`revision`), `get_tracking`, no buyer data. Auth needs the client-credentials grant, which the kernel's `oauth2` does not run
(it refreshes a pasted refresh token only, `rangka-os/kernel/internal/connectors/oauth.go`): under `experimental:` and
"Needs from the kernel" (a client-credentials grant with Basic client authentication at a token URL on a different host
from the API, `sellercenter.` vs `sellercenter-api.`).

## Sources

- https://sellercenter-api.zalora.co.id/doc/authorization (public)
- https://ginee.com/id/help/how-to-integrate-zalora-to-ginee and https://support.anchanto.com/hc/en-us/articles/25927625233425-How-to-get-API-Keys-for-Zalora (integrator guides, not readable by the fetch tool)
