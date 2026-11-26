# qontak: research note (no connector.rk yet)

## Status

Research note. Qontak (Mekari) has a public API reference, but it is served as a client-rendered Stoplight page that
could not be read from this environment (every page returns only its title). Endpoints, request fields, the webhook
payload and the verification rule were therefore not confirmed from the source, and none are guessed here.

## What exists

- Reference: https://docs.qontak.com (Omnichannel Hub). Pages found: Introduction, Send Message, Outbound Message,
  WhatsApp Outbound Message Bulk, Create Whatsapp Broadcast Direct.
- Hosts named on the introduction page (read): `https://api.mekari.com` (Mekari developer API), `https://service-chat.qontak.com`
  (chat/outbound), `https://app.qontak.com` (CRM). The introduction lists a Webhooks API ("register webhook to get
  notification through your system"), an Outbound Message API (WhatsApp) and a Bot Message API (session window).
- Mekari's own client library (https://github.com/mekari-engineering/qontak-api-js) describes the template broadcast
  call: required `to_name`, `to_number`, `message_template_id`, `channel_integration_id`, `language.code`, plus
  `parameters` (`header`, `buttons`, `body` entries of `key`, `value_text`, `value`); a delivery log with `status`
  (such as `read`), `whatsapp_message_id` and `whatsapp_error_message`; HMAC credentials (client id and secret) on
  `api.mekari.com`. Search snippets of the reference mention `POST /v1/broadcasts/whatsapp/direct` and
  `/v1/messages/whatsapp` (session) with a Bearer header. The two auth descriptions disagree, so neither is trusted.

## How to get access

A Qontak account with a WhatsApp channel integration (Channel Integration menu, Meta login) and API credentials from
the Qontak or Mekari developer settings.

## What the connector would do

Same set as the other BSPs: `send_template` (broadcast direct), `send_text` (session, needs a room id from the
inbound webhook), a `message_event` trigger for inbound messages and delivery status, with `delivered`, `read`,
`failed` flags and the WhatsApp message id as `message_ref`. Whether the flags may be real depends on how Qontak
authenticates its webhook, which is not yet known.

## To finish

Open the Stoplight pages in a browser (or take the Postman collection the introduction links to), copy the exact
auth scheme, endpoints, webhook payload and signature rule, then write connector.rk with fixtures as in `gupshup/`.

## Sources

- https://docs.qontak.com/docs/omnichannel-hub/183d86fcd6f8e-introduction
- https://docs.qontak.com/docs/omnichannel-hub/c6dae24692204-send-message
- https://docs.qontak.com/docs/omnichannel-hub/9532775264a4d-create-whatsapp-broadcast-direct
- https://github.com/mekari-engineering/qontak-api-js/blob/main/WhatsAppBroadcastAPI.md
