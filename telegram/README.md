# Telegram Bot

Receive messages, edited messages, channel posts and button presses of a Telegram bot, and send messages, photos and
documents.

## Covers
- Trigger `update_received` (webhook, one URL per bot for every update type): emits `update_ref` (update_id), `kind`
  (`message`, `edited_message`, `channel_post`, `callback_query`, `other`), `chat_id`, `chat_type`, `from_id`, `message_id`,
  `text`, `callback_id`, `callback_data`. A flow filters on `kind`.
- Actions `send_message` (text, optional `parse_mode`, inline buttons in `reply_markup`, `silent`), `send_photo` and
  `send_document` (a file by https URL, with a caption), each answering `message_id` and `chat_id`; `get_me` (a read the
  owner's test runs: `bot_id`, `username`, `name`). 429 is retried. The Bot API has no idempotency key.
- `setWebhook` stays under `experimental.actions`: it sends the webhook secret in the body, which the kernel still
  refuses. Register the webhook once by hand (below).
- No money flags.

## Setup for the owner
1. Create the bot with @BotFather and keep its token.
2. Pick a secret token: 1 to 256 characters of `A-Z a-z 0-9 _ -`. Paste it in "Secret token webhook".
3. Paste the bot token in "Bot token" (it is used to send).
4. Register the webhook once (the kernel cannot call `setWebhook`, so use curl; the URL carries your token, do not paste it
   in a ticket or a chat):
   `curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" -H 'Content-Type: application/json' -d '{"url":"https://<host>/hooks/<org>/telegram/update_received","secret_token":"<SECRET>"}'`
   Allowed ports: 443, 80, 88, 8443. A webhook and `getUpdates` cannot be used together.
5. Telegram sends the secret in `X-Telegram-Bot-Api-Secret-Token`; the kernel compares it and refuses an update without it.
   It is a static shared secret, not an HMAC of the body. Telegram resends an update until it gets a 2xx; key flows on
   `update_ref`.

## How the token is sent
The Bot API takes the bot token only in the URL path, `https://api.telegram.org/bot<token>/<method>` (no header, no
query form). Each action declares `secret_in_path: auth.bot_token` (rangka-os contract 0161): the token goes only to
`api.telegram.org` over https, once in the path, and the kernel writes the URL as `/bot[redacted:bot_token]/...` in
errors, the audit, the job queue and `rangka connector test`. Needs rangka-os with contract 0161.

## Needs from the kernel
- A secret in a request body, for `setWebhook`'s `secret_token` (contract 0087 follow-up list).

## Limits
About 30 messages per second per bot, one per second to one chat, 429 with `retry_after`. Photo by URL up to 10 MB, document
by URL up to 50 MB.

## Sources
- https://core.telegram.org/bots/api (getMe, sendMessage, sendPhoto, sendDocument, setWebhook, Update, Message, CallbackQuery)
- https://core.telegram.org/bots/webhooks
- https://core.telegram.org/bots/faq (broadcast limits)
