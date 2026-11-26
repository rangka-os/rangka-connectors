# Resend

Kirim email transaksional (biasa atau template Resend), ikuti event email, dan terima email masuk.
Actions: `send_email`, `send_template_email`, `get_received_email`. Trigger: `email_event` (all event types, filter on `type`). All request bodies are JSON.

## Setup
1. Resend > API Keys: store the key in `api_key` (Full access to read inbound email).
2. Resend > Webhooks: URL `https://<site>/hooks/<org>/resend/email_event`, tick the event types you need (email.delivered, email.bounced, email.complained, email.opened, email.clicked, email.received). Store the Signing Secret (whsec_...) in `webhook_secret` (not used yet).
3. Inbound: after `email.received`, call `get_received_email` with `message_ref` for html, text and attachments.

## Needs from the kernel
Resend signs webhooks with Svix: HMAC-SHA256 over `svix-id.svix-timestamp.raw body`, key = base64-decoded part of `whsec_...`, header `svix-signature` = `v1,<base64>` (possibly several). `verify.signature.lines` cannot express it: no raw-body placeholder, lines are joined with newlines, no base64-decoded key, no multi-signature header. Resend offers no static header or basic-auth option. So (rule 11) `delivered`, `bounced`, `complained`, `opened`, `clicked` are the constant `false == true`; read `type` instead and do not act on money or stock from this trigger. The real flags and the verify are under `experimental`.
Needed: a raw-body placeholder with a "." join in `lines`, a base64-decoded key option, multi-signature headers, a timestamp freshness window.

## Sources
https://resend.com/docs/api-reference/emails/send-email, https://resend.com/docs/api-reference/emails/retrieve-received-email, https://resend.com/docs/webhooks/event-types, https://resend.com/docs/webhooks/verify-webhooks-requests, https://resend.com/docs/webhooks/emails/delivered (bounced, clicked, received)
