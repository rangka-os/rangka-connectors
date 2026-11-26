# jatis: research note

## Status

**Research note, no connector.rk.** The public material covers only the TD-Coster 3.0 WhatsApp Call addendum, not the core send
and webhook API. No endpoint, authentication or webhook verification for template or text messages could be read, so none is guessed.

## What exists

Jatis Mobile (jatismobile.com, jatismobile.id) is an Indonesian Business Solution Provider for WhatsApp Business API. Its
documentation host https://docs.jatismobile.com (a BookStack wiki, read without login on 26 Nov 2026) shows one shelf,
**TD-Coster 3.0**, with one book, "TD_External API Coster Whatsapp Call" (document TD-ITOPS-86, version 1.0, 26 Aug 2025).
It is an addendum for calling features, not the core message API. The public details:

- **Base URL:** `https://m2m.coster.id` (Coster is Jatis's messaging platform).
- **Path:** `/v1/{client_account_id}/calls`, used by the Interactive Messages API page for the examples below.
- **Interactive Messages payload** (outbound voice-call button and call-permission request):
  `xid` (a caller id such as `x.2024.03.0007` or a UUID), `channel_id` (`whatsapp-cloud`), `account_id`, `is_helpdesk`
  (false), `division_id`, `message_type` (`outbound`), and `data` = `{messaging_product: whatsapp, recipient_type:
  individual, type: interactive, to, interactive: {type, body, action}}`. Accept, reject and offer-call requests to the same
  path carry `{messaging_product, call_id | to, action: accept|reject|connect, session: {sdp_type, sdp}}`.
- **Webhooks:** the Whatsapp Inbound and Whatsapp Status pages show Meta's Cloud API shape
  (`entry[].changes[].value.messages[]` / `statuses[]`; call statuses RINGING, ACCEPTED, REJECTED).
- **Template External API:** only the new Voice Call and Call Permissions Request template components.

**Missing from the public pages:** the HTTP method, the authentication scheme and credential, the endpoints for ordinary
template and text messages, and any webhook verification. Without them no action can be written without guessing. A "WhatsApp
API Business Protocol v3.9.0" document circulates on third-party sites; its origin and currency are unverified and it is not used.
Jatis's own site says onboarding takes 1 to 7 working days through its BSP setup; Verloop's integration post says Jatis
gives customers the webhook and API documentation.

## SMS (checked 27 Nov 2026)

No public SMS API documentation was found. docs.jatismobile.com shows only the TD-Coster 3.0 WhatsApp Call book (no SMS pages), and a
web search for a Jatis SMS or HTTP API reference returned only other providers. Jatis does sell SMS (jatismobile.id), but its API,
authentication and delivery-report callback are not public, so no SMS action or trigger is guessed. Ask Jatis for the SMS HTTP API
and DLR documents together with the WhatsApp set below.

## How to get access

Contact Jatis Mobile (jatismobile.id) for BSP onboarding and ask for the current Coster External API documents for
WhatsApp (the full "TD_External API Coster Whatsapp" set, not only the Call addendum) plus credentials and the webhook setup.

## What the connector would do

Name its actions and triggers with the `whatsapp_` prefix (SMS joins in the same connector with an `sms_` prefix once Jatis supplies its documents: `sms_send` and `sms_delivery_report`, with the flags constant false unless the DLR callback can be verified, rule 11):

- `whatsapp_send_template`, and `whatsapp_send_text` if offered (24-hour window);
- `whatsapp_message_received` and `whatsapp_message_status` with `delivered`, `read`, `failed` and a stable `message_ref`.
  If Jatis passes Meta's payload through (as the published addendum suggests), the emit paths are those of
  `whatsapp_business` / `dialog360`;
- webhook verification as Jatis provides it. With none, the flags stay constant false (rule 11) and the real expressions go
  under `experimental:`. If one URL serves messages and statuses, one trigger with `kind` (see `dialog360`).

## Sources

- https://docs.jatismobile.com/books/td-external-api-coster-whatsapp-call (public pages: base-url, whatsapp-inbound, whatsapp-status)
- https://jatismobile.com/whatsapp/ and https://www.jatismobile.id/
- https://www.verloop.io/blog/jatis-integration/
