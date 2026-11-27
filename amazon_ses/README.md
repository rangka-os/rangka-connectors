# Amazon SES

Status: `send_email_text` and `send_email_html` run (AWS Signature Version 4 through `auth.sign`). The SNS events trigger is experimental only.

**Requires the rangka-os release that carries contract 0077** (connector request signing). On an older kernel the
`auth.sign` block is refused by the validator.

## Alternative: SES SMTP through the `email` connector

Use the existing `email` connector (SMTP send, no events):

1. SES console > SMTP settings > Create SMTP credentials (these are NOT your IAM access keys). Verify the sender identity.
2. Fill the `email` connector: `username` = SMTP user name, `password` = SMTP password, `from_address` = verified identity,
   `smtp_host` = `email-smtp.<region>.amazonaws.com` (for example `email-smtp.ap-southeast-1.amazonaws.com`),
   `smtp_port` = `587` with `smtp_tls` = `starttls` (or `465` with `tls`). Leave the receive fields empty.
3. Flows call `send_email` of the `email` connector. Bounces and complaints are not reported back this way.

## Regions

`hosts:` lists `email.<region>.amazonaws.com` for: ap-southeast-1 (Singapore), ap-southeast-3 (Jakarta), ap-southeast-2,
ap-south-1, ap-northeast-1, us-east-1, us-west-2, eu-west-1, eu-central-1. Put one of them in `region`. A region that is not
listed is refused at send time (the kernel has no region-derived hosts); add it to `hosts:` first.

## Setup

1. IAM user with `ses:SendEmail`; fill `access_key_id`, `secret_access_key`, `region`, `from_address`. `session_token` and `configuration_set` are optional (`session_token` only for
   temporary STS credentials).
2. `send_email_text` takes `to` (a list), `subject`, `text` and `message_ref`; `send_email_html` takes `html` plus a required plain-text
   fallback `text`. Two actions because SES rejects an empty Text or Html part and the renderer keeps an empty map. Subject and
   bodies are sent with `Charset: UTF-8`. `message_ref` travels as the EmailTags entry `message_ref`: SES accepts only letters,
   digits and `_ - . @` (max 256 characters), so flows must pass a safe value (an invoice number without `/`, `:` or spaces). SES has no idempotency key for sending, so only a 429 is retried.
3. Optional events: create a configuration set with an SNS event destination and put its name in `configuration_set`. The
   `email_event` trigger below is still experimental.

## Needs from the kernel

- **SNS verification** (`experimental.sns_verify`): SES events (Send, Delivery, Bounce, Complaint, Open, Click, Reject) go to
  an SNS topic and from there to an HTTPS subscription. SNS signs each message with an X.509 certificate (RSA, SHA1 or
  SHA256 by `SignatureVersion`); contract 0077 covers outgoing signatures only, so there is still no inbound RSA verification.
  The subscription also needs a GET to `SubscribeURL` to confirm. Until then the events trigger (`experimental.trigger`)
  must not feed flows, and its flags `delivered`, `bounced`, `complained`, `opened` are only real after verification (rule 11).
- The SES event is a JSON string inside SNS `Message`; the kernel must parse it before `emit`.
- Inbound email: a receipt rule can publish to SNS (up to 150 KB, the same signed message) or store to S3; there is no
  inbound trigger beyond that.

## Sample payload (SNS envelope, Delivery event)

```json
{"Type": "Notification", "MessageId": "contoh-0000-0001", "TopicArn": "arn:aws:sns:ap-southeast-1:111111111111:contoh",
 "Message": "{\"eventType\":\"Delivery\",\"mail\":{\"messageId\":\"contoh0001\",\"destination\":[\"pelanggan@contoh.id\"],\"tags\":{\"message_ref\":[\"INV-2026-00007\"]}},\"delivery\":{\"recipients\":[\"pelanggan@contoh.id\"]}}",
 "SignatureVersion": "2", "Signature": "contoh", "SigningCertURL": "https://sns.ap-southeast-1.amazonaws.com/contoh.pem"}
```

## Sources

- https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_SendEmail.html
- https://docs.aws.amazon.com/ses/latest/dg/event-publishing-retrieving-sns-contents.html
- https://docs.aws.amazon.com/sns/latest/dg/sns-verify-signature-of-message.html
- https://docs.aws.amazon.com/ses/latest/dg/receiving-email.html
- https://docs.aws.amazon.com/ses/latest/dg/send-email-smtp.html
