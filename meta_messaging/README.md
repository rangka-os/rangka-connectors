# Meta messaging (Messenger and Instagram DM)

Covers: send text and URL attachments on Messenger (Send API, Page access token) and on Instagram DM (Instagram API
with Instagram Login), and one inbound trigger for both.

## Setup (owner)
1. Meta for Developers > your app > add Messenger and Instagram. Link the Facebook Page; for Instagram, use a
   professional account.
2. Messenger: generate a Page access token (needs `pages_messaging`); copy the Page ID. Instagram: generate an
   Instagram User access token (needs `instagram_business_manage_messages`); copy the Instagram professional account ID.
3. App settings > Basic: copy the App secret (the kernel checks X-Hub-Signature-256 with it).
4. Webhooks: callback URL `/hooks/<org>/meta_messaging/message_received` for both the Page and the Instagram product,
   verify token = the generated one. Subscribe Page: `messages`, `messaging_postbacks`; Instagram: `messages`,
   `messaging_postbacks`.

## Trigger
One trigger, `message_received`, because Meta posts all fields to one URL. Emits `platform` (messenger | instagram),
`kind` (message | postback | other), `message_ref` (mid, the idempotency reference), `sender_ref` (PSID or IGSID, use
it as `recipient` when replying), `recipient_ref`, `account_ref`, `text`, `attachments` (type and payload.url),
`quick_reply_payload`, `postback_title`, `postback_payload`, `is_echo` (our own sent messages echoed back: filter
them out) and `at`. Reads, deliveries and reactions arrive as `kind: other`.

## 24-hour window and message tags
- A business may message a person only within 24 hours of that person's last message (up to 7 days after a
  click-to-message ad). Messenger `messaging_type`: `RESPONSE` (reply), `UPDATE` (proactive, inside the window),
  `MESSAGE_TAG` (outside the window, needs `tag`, non-promotional only). The documented tag is `HUMAN_AGENT` (a person
  answers within 7 days). Meta states that `CONFIRMED_EVENT_UPDATE`, `ACCOUNT_UPDATE` and `POST_PURCHASE_UPDATE` return
  error 100 from 27 April 2026.
- Instagram: replies only after the user wrote first; the doc does not state the human agent tag syntax, so the
  Instagram actions take no tag.

## Notes
- Instagram goes through graph.instagram.com with its own token; Messenger through graph.facebook.com.
- The Send API has no idempotency key; actions retry only on 429 and 503.
- Instagram webhook `entry.id` is the account ID; the doc's postback example calls it an IGSID, verify on a live payload.

## Needs from the kernel
- A trigger-level `when:` filter so `postback` and `message` could be separate triggers.
- Hash/compare of the raw body is assumed to match Meta's escaped-unicode signing form; verify with a live event.

## Sources
- https://developers.facebook.com/docs/messenger-platform/send-messages
- https://developers.facebook.com/docs/messenger-platform/webhooks
- https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/messaging-api
- https://developers.facebook.com/documentation/instagram-platform/webhooks/examples
