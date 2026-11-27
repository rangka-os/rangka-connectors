# Resend

Kirim email transaksional (biasa atau template Resend), ikuti event email, dan terima email masuk.
Actions: `send_email`, `send_template_email`, `get_received_email`. Trigger: `email_event` (all event types, filter on `type`). All request bodies are JSON.

## Setup
1. Resend > API Keys: store the key in `api_key` (Full access to read inbound email).
2. Resend > Webhooks: URL `https://<site>/hooks/<org>/resend/email_event`, tick the event types you need (email.delivered, email.bounced, email.complained, email.opened, email.clicked, email.received). Store the Signing Secret (`whsec_...`, keep the prefix) in `webhook_secret`. Requires the rangka-os release carrying contract 0086.
3. Inbound: after `email.received`, call `get_received_email` with `message_ref` for html, text and attachments.

## Webhook verification
Resend signs webhooks with Svix: HMAC-SHA256 over `svix-id.svix-timestamp.raw body`, keyed with the base64-decoded part of
`whsec_...`, header `svix-signature` = `v1,<base64>` (possibly several). The kernel checks it, refuses a timestamp more than 5 minutes
off, and a `svix-id` seen with another body (replay). The flags `delivered`, `bounced`, `complained`, `opened`, `clicked` follow
`type` and describe an email outcome, not money. Nothing else is needed from the kernel.

## Sources
https://resend.com/docs/api-reference/emails/send-email, https://resend.com/docs/api-reference/emails/retrieve-received-email, https://resend.com/docs/webhooks/event-types, https://resend.com/docs/webhooks/verify-webhooks-requests, https://resend.com/docs/webhooks/emails/delivered (bounced, clicked, received)
