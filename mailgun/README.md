# Mailgun

Requires the rangka-os release that carries contract 0087 (Basic auth with a user name and a password: `auth.basic`).

Send email (with attachments) and follow delivery, bounce, complaint and open events.

Status: Spec (synthetic fixtures; no account used). `send_email` runs as a `multipart` request (`request.encoding: multipart`, `arrays: repeat`) and **requires the rangka-os release carrying contract 0083**. The triggers `email_event` and `inbound_message` run, verified (contract 0086).

## Covers

- Action `send_email` (`POST /v3/{domain}/messages`, multipart form data). Input `attachments` (`type: file`) takes an attachment id of the org or a list of ids and is sent as repeated `attachment` file parts (Mailgun requires multipart for attachments). Mailgun has no idempotency key for sending; `message_ref` is sent as `v:message_ref`
  and returns in every event, and only a 429 is retried.
- Trigger `email_event` (webhook, verified). Emits `event_ref`, `message_ref`, `message_id`, `event`, `severity`, `recipient`,
  `reason`, `smtp_code`, `timestamp` and the flags `delivered`, `bounced` (permanent failure), `complained`, `opened`. The flags
  describe an email outcome, not money; do not book money or stock from them.
- Trigger `inbound_message` (webhook, verified, form body): a Route `forward()` delivery; emits `message_ref` (the signature
  token), `sender`, `recipient`, `subject`, `text` (stripped-text) and `message_id`. Attachments are dropped (text fields only).

Requires the rangka-os release carrying contract 0086. **Verification:** the HMAC-SHA256 signature of `timestamp + token`
(hex, with the webhook signing key) is checked, the timestamp must be within 15 minutes, and a token seen with one body is
refused with another body (Mailgun's signature does not cover `event-data`, so the kernel's replay store closes that gap).
Unverified: if Mailgun reuses the original signature when it retries, a retry later than the 15-minute window is refused (401). To widen the window, raise `max_age` on `email_event` and `inbound_message` in `connector.rk` (at most `24h`); the replay check still stops a token being used with another body.
Set `webhook_signing_key` to Settings > API security > HTTP webhook signing key (the same key for events and Routes).

## Setup (owner)

1. Mailgun > Settings > API security: copy the Private API key and paste it into `api_key`. The kernel sends
   `Authorization: Basic base64("api:" + key)` itself (`auth.basic`, contract 0087). It is only needed once `send_email` runs;
   the webhook trigger does not use it.
2. Fill `api_host` (`api.mailgun.net` US, `api.eu.mailgun.net` EU, `api.au.mailgun.net` contract accounts), `domain`, and `webhook_signing_key` (HTTP webhook signing key).
3. Sending > Webhooks: add `https://<your-rangka-host>/hooks/<org>/mailgun/email_event` for Delivered, Permanent failure,
   Temporary failure, Opened, Complained and Unsubscribed. For inbound mail create a Route with the action
   `forward("https://<your-rangka-host>/hooks/<org>/mailgun/inbound_message")`.

## Needs from the kernel

- Nothing for Basic: `auth.basic` (contract 0087) sends `api` as the user name and `api_key` as the password.

## Sample (send_email)

```
POST https://api.mailgun.net/v3/mg.contoh.id/messages   (multipart form data, Basic api:KEY)
from=Toko Contoh <toko@mg.contoh.id>&to=pelanggan@contoh.id&subject=Faktur&text=Halo&v:message_ref=INV-2026-00007
-> 200 {"id": "<20261127100000.1.CONTOH0000000001@mg.contoh.id>", "message": "Queued. Thank you."}
```

## Sources

- https://documentation.mailgun.com/docs/mailgun/api-reference/send/mailgun/messages/post-v3--domain-name--messages
- https://documentation.mailgun.com/docs/mailgun/user-manual/tracking-messages/
- https://documentation.mailgun.com/docs/mailgun/user-manual/webhooks/securing-webhooks
