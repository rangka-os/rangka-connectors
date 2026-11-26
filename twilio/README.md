# twilio: WhatsApp, SMS and voice through Twilio

Status: only `get_message` and `get_call` (both GET) run today. `whatsapp_send_template`, `whatsapp_send_text`, `sms_send` and
`voice_call` are under `experimental.actions` (Twilio's REST API takes form-encoded bodies only; the kernel sends JSON). All five
triggers are under `experimental.triggers`: Twilio posts form-encoded webhooks and the kernel hook reader refuses non-JSON
bodies, so they can never fire today.

Covers (the sends and triggers are experimental, see Status): `whatsapp_send_template` (ContentSid + ContentVariables), `whatsapp_send_text`
(24-hour session), `get_message`, and the triggers `whatsapp_message_received` and `whatsapp_message_status`
(flags `delivered`, `read`, `failed`, stable `message_ref` = MessageSid).

SMS (`sms_` prefix): action `sms_send` (From = auth `sms_from`, or input `messaging_service_sid`), triggers `sms_message_received` and
`sms_message_status` (`delivered`, `failed`, `message_ref`), both confirmed with `get_message`.
Voice (`voice_` prefix): actions `voice_call` (Calls.json, inline `twiml` or `twiml_url`, optional `status_callback`) and `get_call`,
trigger `voice_call_status` (`call_ref` = CallSid, `answered`, `completed`, `failed`, `duration_seconds`), confirmed with `get_call`.
Twilio status values: calls queued, ringing, in-progress, completed, busy, failed, no-answer, canceled; SMS queued, sent, delivered, undelivered, failed.

## Setup (pemilik usaha)

1. Twilio Console: copy Account SID and Auth Token; get a WhatsApp sender (+62...) approved, and create templates in the
   Content Template Builder (their SID starts with HX; they must be approved by Meta).
2. Fill the connector fields: Account SID, Auth token, WhatsApp sender.
3. Webhook URLs (Twilio gives two places, so two triggers):
   - Sender > "When a message comes in": `/hooks/<org>/twilio/whatsapp_message_received`
   - Sender > "Status callback URL" (or pass `status_callback` per send): `/hooks/<org>/twilio/whatsapp_message_status`
   - SMS: sender or Messaging Service "incoming" URL: `/hooks/<org>/twilio/sms_message_received`; status callback (or `status_callback` on `sms_send`): `/hooks/<org>/twilio/sms_message_status`
   - Voice: `status_callback` on `voice_call` (or the number's status callback): `/hooks/<org>/twilio/voice_call_status`. Choose events with `status_callback_event` (initiated, ringing, answered, completed; empty means completed only)
   - Optional auth fields `sms_from` (Twilio number) and `voice_from` (Twilio number or verified caller ID), E.164.
4. A status trigger fires once per status change of the same message_ref; keep one claim per message_ref.

## How the webhook is trusted

Twilio signs with X-Twilio-Signature (HMAC-SHA1 of URL + sorted form parameters). The kernel cannot express that, so each
trigger fetches the message by MessageSid with the account's credentials (`confirm: get_message`); flags come from
that answer (SMS the same; voice fetches the Call with `get_call`, which is eventually consistent so a very early read can lag). Only `profile_name` comes from the posted body (a label).

## Needs from the kernel

- Form/multipart request bodies (rule 14): needed by the four send/call actions; Twilio has no JSON variant.
- Form-encoded webhook bodies, without which no trigger here can receive anything (`experimental.webhook_body_encoding: form`): Twilio posts `application/x-www-form-urlencoded`; the hook handler today reads JSON only.
- Form-encoded request bodies (`experimental.request_body_encoding: form`).
- X-Twilio-Signature check (`experimental.webhook_verify`), after which `confirm` could be dropped.
- Basic auth with the first auth field as user and the secret one as password is assumed, as in `stripe/`.

## Sources

https://www.twilio.com/docs/whatsapp/api, https://www.twilio.com/docs/content/send-templates-created-with-the-content-template-builder,
https://www.twilio.com/docs/messaging/api/message-resource, https://www.twilio.com/docs/messaging/guides/webhook-request,
https://www.twilio.com/docs/messaging/guides/track-outbound-message-status, https://www.twilio.com/docs/usage/webhooks/webhooks-security
https://www.twilio.com/docs/voice/api/call-resource, https://www.twilio.com/docs/voice/twiml

## Sample (experimental actions and triggers)

Fixtures of the experimental actions (API answers) and triggers (posted form fields plus the `confirmed` get_message / get_call answer), with the values the flags take.

### sms_message_received

```json
{
 "MessageSid": "SMcontoh0000000000000000000000004",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "+6281200000001",
 "To": "+6281200000000",
 "Body": "Ya",
 "NumMedia": "0",
 "confirmed": {
  "status": "received",
  "direction": "inbound",
  "from": "+6281200000001",
  "to": "+6281200000000",
  "body": "Ya",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000004", "text": "Ya", "kind": "text", "delivered": false, "read": false, "failed": false}`

### sms_message_status

```json
{
 "MessageSid": "SMcontoh0000000000000000000000003",
 "SmsSid": "SMcontoh0000000000000000000000003",
 "MessageStatus": "delivered",
 "SmsStatus": "delivered",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "confirmed": {
  "status": "delivered",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "body": "Kode contoh 123456",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000003", "status": "delivered", "delivered": true, "failed": false, "error_code": null}`

### sms_message_status_failed

```json
{
 "MessageSid": "SMcontoh0000000000000000000000003",
 "SmsSid": "SMcontoh0000000000000000000000003",
 "MessageStatus": "undelivered",
 "SmsStatus": "undelivered",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "confirmed": {
  "status": "undelivered",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "body": "Kode contoh 123456",
  "error_code": 30003,
  "error_message": "Unreachable destination handset"
 }
}
```

Expected emit/output: `{"status": "undelivered", "delivered": false, "failed": true, "error_code": 30003}`

### sms_message_status_sent

```json
{
 "MessageSid": "SMcontoh0000000000000000000000003",
 "SmsSid": "SMcontoh0000000000000000000000003",
 "MessageStatus": "sent",
 "SmsStatus": "sent",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "confirmed": {
  "status": "sent",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "body": "Kode contoh 123456",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"status": "sent", "delivered": false, "failed": false}`

### sms_send

```json
{
 "sid": "SMcontoh0000000000000000000000003",
 "status": "queued",
 "to": "+6281200000001",
 "from": "+6281200000000",
 "body": "Kode contoh 123456",
 "error_code": null,
 "error_message": null,
 "direction": "outbound-api"
}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000003", "status": "queued"}`

### voice_call

```json
{
 "sid": "CAcontoh0000000000000000000000005",
 "status": "queued",
 "to": "+6281200000001",
 "from": "+6281200000000",
 "direction": "outbound-api",
 "duration": null
}
```

Expected emit/output: `{"call_ref": "CAcontoh0000000000000000000000005", "status": "queued"}`

### voice_call_status

```json
{
 "CallSid": "CAcontoh0000000000000000000000005",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "CallStatus": "completed",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "Direction": "outbound-api",
 "CallDuration": "12",
 "confirmed": {
  "status": "completed",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "duration": "12"
 }
}
```

Expected emit/output: `{"call_ref": "CAcontoh0000000000000000000000005", "status": "completed", "answered": true, "completed": true, "failed": false, "duration_seconds": "12"}`

### voice_call_status_no_answer

```json
{
 "CallSid": "CAcontoh0000000000000000000000005",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "CallStatus": "no-answer",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "Direction": "outbound-api",
 "CallDuration": "0",
 "confirmed": {
  "status": "no-answer",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "duration": "0"
 }
}
```

Expected emit/output: `{"status": "no-answer", "answered": false, "completed": false, "failed": true}`

### voice_call_status_ringing

```json
{
 "CallSid": "CAcontoh0000000000000000000000005",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "CallStatus": "ringing",
 "From": "+6281200000000",
 "To": "+6281200000001",
 "Direction": "outbound-api",
 "CallDuration": null,
 "confirmed": {
  "status": "ringing",
  "direction": "outbound-api",
  "from": "+6281200000000",
  "to": "+6281200000001",
  "duration": null
 }
}
```

Expected emit/output: `{"status": "ringing", "answered": false, "completed": false, "failed": false}`

### whatsapp_message_received

```json
{"MessageSid": "SMcontoh0000000000000000000000001", "AccountSid": "ACcontoh0000000000000000000000001", "From": "whatsapp:+6281200000001", "To": "whatsapp:+6281200000000", "Body": "Terima kasih", "NumMedia": "0", "ProfileName": "Pelanggan Contoh", "WaId": "6281200000001",
 "confirmed": {"status": "received", "direction": "inbound", "from": "whatsapp:+6281200000001", "to": "whatsapp:+6281200000000", "body": "Terima kasih", "error_code": null, "error_message": null}}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000001", "from": "whatsapp:+6281200000001", "text": "Terima kasih", "kind": "text", "profile_name": "Pelanggan Contoh", "delivered": false, "read": false, "failed": false}`

### whatsapp_message_status

```json
{
 "MessageSid": "SMcontoh0000000000000000000000002",
 "MessageStatus": "delivered",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "whatsapp:+6281200000000",
 "To": "whatsapp:+6281200000001",
 "ChannelPrefix": "whatsapp",
 "confirmed": {
  "status": "delivered",
  "direction": "outbound-api",
  "from": "whatsapp:+6281200000000",
  "to": "whatsapp:+6281200000001",
  "body": "Pesanan siap",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000002", "status": "delivered", "delivered": true, "read": false, "failed": false, "error_code": null}`

### whatsapp_message_status_failed

```json
{
 "MessageSid": "SMcontoh0000000000000000000000002",
 "MessageStatus": "undelivered",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "whatsapp:+6281200000000",
 "To": "whatsapp:+6281200000001",
 "ChannelPrefix": "whatsapp",
 "ErrorCode": "63016",
 "confirmed": {
  "status": "undelivered",
  "direction": "outbound-api",
  "from": "whatsapp:+6281200000000",
  "to": "whatsapp:+6281200000001",
  "body": "Pesanan siap",
  "error_code": 63016,
  "error_message": "Failed to send freeform message because you are outside the allowed window"
 }
}
```

Expected emit/output: `{"status": "undelivered", "delivered": false, "read": false, "failed": true, "error_code": 63016}`

### whatsapp_message_status_read

```json
{
 "MessageSid": "SMcontoh0000000000000000000000002",
 "MessageStatus": "read",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "whatsapp:+6281200000000",
 "To": "whatsapp:+6281200000001",
 "ChannelPrefix": "whatsapp",
 "confirmed": {
  "status": "read",
  "direction": "outbound-api",
  "from": "whatsapp:+6281200000000",
  "to": "whatsapp:+6281200000001",
  "body": "Pesanan siap",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"status": "read", "delivered": true, "read": true, "failed": false}`

### whatsapp_message_status_sent

```json
{
 "MessageSid": "SMcontoh0000000000000000000000002",
 "MessageStatus": "sent",
 "AccountSid": "ACcontoh0000000000000000000000001",
 "From": "whatsapp:+6281200000000",
 "To": "whatsapp:+6281200000001",
 "ChannelPrefix": "whatsapp",
 "confirmed": {
  "status": "sent",
  "direction": "outbound-api",
  "from": "whatsapp:+6281200000000",
  "to": "whatsapp:+6281200000001",
  "body": "Pesanan siap",
  "error_code": null,
  "error_message": null
 }
}
```

Expected emit/output: `{"status": "sent", "delivered": false, "read": false, "failed": false}`

### whatsapp_send_template

```json
{"sid": "SMcontoh0000000000000000000000002", "account_sid": "ACcontoh0000000000000000000000001", "status": "queued", "direction": "outbound-api", "from": "whatsapp:+6281200000000", "to": "whatsapp:+6281200000001", "body": null, "error_code": null, "error_message": null}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000002", "status": "queued"}`

### whatsapp_send_text

```json
{"sid": "SMcontoh0000000000000000000000002", "account_sid": "ACcontoh0000000000000000000000001", "status": "queued", "direction": "outbound-api", "from": "whatsapp:+6281200000000", "to": "whatsapp:+6281200000001", "body": "Halo", "error_code": null, "error_message": null}
```

Expected emit/output: `{"message_ref": "SMcontoh0000000000000000000000002", "status": "queued"}`
