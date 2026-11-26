# WhatsApp Business (Meta Cloud API)

Covers: template messages, Flows (send a flow, receive its answer) and catalogue commerce (single and multi product
messages, the order a customer sends back).

## Setup
1. Meta for Developers > your app > WhatsApp > API Setup: copy the access token and Phone number ID.
2. App settings > Basic: copy the App secret (the kernel checks X-Hub-Signature-256 with it).
3. WhatsApp > Configuration > Webhook: callback URL `/hooks/<org>/whatsapp_business/message_received`, verify token
   = the generated one; subscribe to `messages`.
4. For commerce, connect a catalogue to the number; for Flows, create and publish the flow in WhatsApp Manager.

## Triggers and the single callback URL
Meta allows one callback URL per app and sends text, flow answers (`interactive.nfm_reply`) and orders (`type: order`)
in the same `messages` webhook. The kernel runs only the trigger named in the URL, so everything is on
`message_received`: it emits `type`, `reply_type`, `flow_response_json` (a JSON text; the flow identity is the
`flow_token` inside it, `nfm_reply.name` is always "flow"), `order_ref`, `catalog_id`, `order_text` and
`product_items`, null when the message is another kind. Flows filter on `type` and `reply_type`.

## Needs from the kernel
- A trigger-level `when:` filter or fan-out, so flow answers and orders can be their own triggers
  (`flow_response_received`, `order_received`, sketched under `experimental.triggers_split`).
- A JSON decode in emit, so `flow_response_json` need not be parsed by the flow.

## Sources
- https://developers.facebook.com/docs/whatsapp/cloud-api
- https://developers.facebook.com/docs/whatsapp/flows/gettingstarted/sendingaflow
- https://developers.facebook.com/docs/whatsapp/flows/gettingstarted/receiveflowresponse
- https://developers.facebook.com/docs/whatsapp/cloud-api/messages/multi-product-messages
