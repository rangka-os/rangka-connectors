# Telegram Bot

Receive messages, edited messages, channel posts and button presses of a Telegram bot, send messages, photos and
documents, and register the bot's webhook.

## Covers
- Trigger `update_received` (webhook, one URL per bot for every update type): emits `update_ref` (update_id), `kind`
  (`message`, `edited_message`, `channel_post`, `callback_query`, `other`), `chat_id`, `chat_type`, `from_id`, `message_id`,
  `text`, `callback_id`, `callback_data`. A flow filters on `kind`.
- Actions `send_message` (text, optional `parse_mode`, inline buttons in `reply_markup`, `silent`), `send_photo` and
  `send_document` (a file by https URL, with a caption), each answering `message_id` and `chat_id`; `get_me` (a read the
  owner's test runs: `bot_id`, `username`, `name`). 429 is retried. The Bot API has no idempotency key.
- Action `set_webhook` registers the bot's webhook (`url`, optional `allowed_updates` and `drop_pending`) with the
  webhook secret as `secret_token`; it answers `ok`, `set` and Telegram's `description`. Running it again replaces the
  webhook.
- No money flags.

## Setup for the owner
1. Create the bot with @BotFather and keep its token.
2. Pick a secret token: 1 to 256 characters of `A-Z a-z 0-9 _ -`. Paste it in "Secret token webhook".
3. Paste the bot token in "Bot token" (it is used to send).
4. Register the webhook once: call `set_webhook` from a flow (a `call:` step, for example when the shop's Telegram
   settings are saved) with `url: https://<host>/hooks/<org>/telegram/update_received`. It sends the secret token from step 2 as `secret_token`,
   so updates arrive with it. Allowed ports: 443, 80, 88, 8443. A webhook and `getUpdates` cannot be used together.
   Or register it by hand (the URL carries your token, do not paste it in a ticket or a chat):
   `curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" -H 'Content-Type: application/json' -d '{"url":"https://<host>/hooks/<org>/telegram/update_received","secret_token":"<SECRET>"}'`
5. Telegram sends the secret in `X-Telegram-Bot-Api-Secret-Token`; the kernel compares it and refuses an update without it.
   It is a static shared secret, not an HMAC of the body. Telegram resends an update until it gets a 2xx; key flows on
   `update_ref`.

## How the token is sent
The Bot API takes the bot token only in the URL path, `https://api.telegram.org/bot<token>/<method>` (no header, no
query form). Each action declares `secret_in_path: auth.bot_token` (rangka-os contract 0161): the token goes only to
`api.telegram.org` over https, once in the path, and the kernel writes the URL as `/bot[redacted:bot_token]/...` in
errors, the audit, the job queue and `rangka connector test`. Needs rangka-os with contract 0161.

## How the webhook secret is sent
`setWebhook` takes the webhook secret only as `secret_token` in its body. `set_webhook` declares
`secret_in_body: [auth.webhook_secret]` (rangka-os contract 0163): the secret is the whole value of that one key, goes
only to `api.telegram.org` over https, is scrubbed from errors, outputs and the audit, and `rangka connector test` shows
it as `[redacted:webhook_secret]`. Pick a long secret (32 characters or more): the kernel scrubs a vendor's echo of a
secret by value, and a value under 4 characters is too short to scrub. Needs rangka-os with contract 0163.

## Limits
About 30 messages per second per bot, one per second to one chat, 429 with `retry_after`. Photo by URL up to 10 MB, document
by URL up to 50 MB.

## Sources
- https://core.telegram.org/bots/api (getMe, sendMessage, sendPhoto, sendDocument, setWebhook, Update, Message, CallbackQuery)
- https://core.telegram.org/bots/webhooks
- https://core.telegram.org/bots/faq (broadcast limits)
