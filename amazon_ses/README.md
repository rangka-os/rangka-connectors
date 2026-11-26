# Amazon SES

Status: Spec, experimental only. The 0.5 kernel cannot sign SES v2 requests or verify SNS messages, so `connector.rk`
declares no trigger and no runnable action; the whole design is under `experimental:`.

Do not enter AWS access keys in this connector yet: nothing runs, so there is nothing for them to do.

## What works today: SES SMTP through the `email` connector

Use the existing `email` connector (SMTP send, no events):

1. SES console > SMTP settings > Create SMTP credentials (these are NOT your IAM access keys). Verify the sender identity.
2. Fill the `email` connector: `username` = SMTP user name, `password` = SMTP password, `from_address` = verified identity,
   `smtp_host` = `email-smtp.<region>.amazonaws.com` (for example `email-smtp.ap-southeast-1.amazonaws.com`),
   `smtp_port` = `587` with `smtp_tls` = `starttls` (or `465` with `tls`). Leave the receive fields empty.
3. Flows call `send_email` of the `email` connector. Bounces and complaints are not reported back this way.

## Needs from the kernel

- **AWS SigV4** (`experimental.sign`): for service `ses`, region from `auth.region`, to call
  `POST /v2/email/outbound-emails` (`experimental.actions.send_email`, output `MessageId`).
- **SNS verification** (`experimental.sns_verify`): SES events (Send, Delivery, Bounce, Complaint, Open, Click, Reject) go to
  an SNS topic and from there to an HTTPS subscription. SNS signs each message with an X.509 certificate (RSA, SHA1 or
  SHA256 by `SignatureVersion`); the kernel has no asymmetric verification. The subscription also needs a GET to
  `SubscribeURL` to confirm. Until then the events trigger (`experimental.trigger`) must not feed flows, and its flags
  `delivered`, `bounced`, `complained`, `opened` are only real after verification (rule 11).
- The SES event is a JSON string inside SNS `Message`; the kernel must parse it before `emit`.
- Inbound email: a receipt rule can publish to SNS (up to 150 KB, the same signed message) or store to S3; there is no
  inbound trigger beyond that.

## Setup (once the kernel supports it)

IAM user with `ses:SendEmail`; fill `access_key_id`, `secret_access_key`, `region`, `from_address`. Create a configuration set
with an SNS event destination and put its name in `configuration_set`; subscribe
`https://<your-rangka-host>/hooks/<org>/amazon_ses/email_event`. `message_ref` travels as the EmailTags entry `message_ref`.
SES has no idempotency key for sending.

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
