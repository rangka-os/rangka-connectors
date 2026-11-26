# twilio: WhatsApp through Twilio

Covers the WhatsApp channel only: `whatsapp_send_template` (ContentSid + ContentVariables), `whatsapp_send_text`
(24-hour session), `get_message`, and the triggers `whatsapp_message_received` and `whatsapp_message_status`
(flags `delivered`, `read`, `failed`, stable `message_ref` = MessageSid). SMS and voice are added later in this folder.

## Setup (pemilik usaha)

1. Twilio Console: copy Account SID and Auth Token; get a WhatsApp sender (+62...) approved, and create templates in the
   Content Template Builder (their SID starts with HX; they must be approved by Meta).
2. Fill the connector fields: Account SID, Auth token, WhatsApp sender.
3. Webhook URLs (Twilio gives two places, so two triggers):
   - Sender > "When a message comes in": `/hooks/<org>/twilio/whatsapp_message_received`
   - Sender > "Status callback URL" (or pass `status_callback` per send): `/hooks/<org>/twilio/whatsapp_message_status`
4. A status trigger fires once per status change of the same message_ref; keep one claim per message_ref.

## How the webhook is trusted

Twilio signs with X-Twilio-Signature (HMAC-SHA1 of URL + sorted form parameters). The kernel cannot express that, so each
trigger fetches the message by MessageSid with the account's credentials (`confirm: get_message`); flags come from
that answer. Only `profile_name` comes from the posted body (a label).

## Needs from the kernel

- Form-encoded webhook bodies (`experimental.webhook_body_encoding: form`): Twilio posts `application/x-www-form-urlencoded`; the hook handler today reads JSON only.
- Form-encoded request bodies (`experimental.request_body_encoding: form`).
- X-Twilio-Signature check (`experimental.webhook_verify`), after which `confirm` could be dropped.
- Basic auth with the first auth field as user and the secret one as password is assumed, as in `stripe/`.

## Sources

https://www.twilio.com/docs/whatsapp/api, https://www.twilio.com/docs/content/send-templates-created-with-the-content-template-builder,
https://www.twilio.com/docs/messaging/api/message-resource, https://www.twilio.com/docs/messaging/guides/webhook-request,
https://www.twilio.com/docs/messaging/guides/track-outbound-message-status, https://www.twilio.com/docs/usage/webhooks/webhooks-security
