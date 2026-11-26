# damcorp: research note

## Status

**Research note, no connector.rk.** No public API documentation was found, so no endpoint, field or signature is written
down. Nothing in this folder is a guess about Damcorp's API.

## What exists

PT Dam Korporindo Digital (Damcorp, damcorp.id) is an Indonesian Official Business Solution Partner of WhatsApp Inc since 2018
(its own site; a subsidiary of PT M Cash Integrasi Tbk). Products listed on the site: WhatsApp Business, Super API, Volta
Chat, Idol Tech Partner. The site is marketing only: no developer portal, API reference, sandbox or OpenAPI file is linked.
Pages checked on 26 Nov 2026: the home page, `onboarding-steps.html` (a Tech Provider onboarding guide: Meta Business Account, Meta App, WhatsApp product, solution request, "Damcorp Panel Setup"; no API calls, endpoints or webhook details) and `blog.damcorp.id` (answered 530 from Cloudflare, error 1016, nothing readable). Probed hosts that did not resolve: developers.damcorp.id, docs.damcorp.id, api-docs.damcorp.id. A web search for Damcorp
developer docs returned only company profiles and Meta's own docs.

## How to get access

Contact Damcorp sales (WhatsApp number and contact form on damcorp.id). As with other Indonesian BSPs, the API reference is
most likely given to customers after onboarding (a signed agreement and WABA setup), not published.

## What the connector would do

Same shape as `whatsapp_business` and `infobip` once the reference is in hand:

- actions `send_template` (to, template, language, parameters, message_ref) and, if offered, `send_text` (24-hour window);
- triggers `message_received` and `message_status` with `delivered`, `read`, `failed` and a stable `message_ref`;
- the BSP's own webhook verification (signature or token). If there is none, the flags stay constant false (rule 11) and
  the real expressions go under `experimental:`.

Questions to put to Damcorp: base URL and auth scheme, whether the payloads are Meta Cloud API passthrough (then the
`whatsapp_business` shapes apply) or their own, whether inbound and status events use one URL or several, webhook
verification, whether a caller message id is accepted for idempotency.

## Sources

- https://damcorp.id (company page, read 26 Nov 2026)
- https://www.mcash.id (parent group, mentions the WhatsApp Business solution)
