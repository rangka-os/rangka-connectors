# Telegram Bot

Receive messages, edited messages, channel posts and button presses of a Telegram bot. Sending is blocked (see below).

## Covers
- Trigger `update_received` (webhook, one URL per bot for every update type): emits `update_ref` (update_id), `kind`
  (`message`, `edited_message`, `channel_post`, `callback_query`, `other`), `chat_id`, `chat_type`, `from_id`, `message_id`,
  `text`, `callback_id`, `callback_data`. A flow filters on `kind`.
- No actions yet: `sendMessage`, `sendPhoto`, `sendDocument` and `setWebhook` are designed under `experimental.actions`
  in `connector.rk`.
- No money flags.

## Setup for the owner
1. Create the bot with @BotFather and keep its token.
2. Pick a secret token: 1 to 256 characters of `A-Z a-z 0-9 _ -`. Paste it in "Secret token webhook".
3. Register the webhook once (the kernel cannot call `setWebhook` yet, so use curl; the URL carries your token, do not paste it
   in a ticket or a chat):
   `curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" -H 'Content-Type: application/json' -d '{"url":"https://<host>/hooks/<org>/telegram/update_received","secret_token":"<SECRET>"}'`
   Allowed ports: 443, 80, 88, 8443. A webhook and `getUpdates` cannot be used together.
4. Telegram sends the secret in `X-Telegram-Bot-Api-Secret-Token`; the kernel compares it and refuses an update without it.
   It is a static shared secret, not an HMAC of the body. Telegram resends an update until it gets a 2xx; key flows on
   `update_ref`.

## Needs from the kernel
- **Secret in the URL path.** The Bot API takes the bot token only in the path, `https://api.telegram.org/bot<token>/<method>`
  (no header, no query form). The 0.5 validator rejects a secret in a URL (`secret_misplaced`; `allow_secret_in` covers the
  query string only), so the send actions cannot be declared and the connector is blocked for sending until the kernel allows
  a path secret for a declared host (with the scrubber covering it and the host check as for headers). The design is in
  `experimental.actions`.
- The bot token field exists but is not used yet.

## Limits
About 30 messages per second per bot, one per second to one chat, 429 with `retry_after`. Photo by URL up to 10 MB, document
by URL up to 50 MB.

## Sources
- https://core.telegram.org/bots/api (sendMessage, sendPhoto, sendDocument, setWebhook, Update, Message, CallbackQuery)
- https://core.telegram.org/bots/webhooks
- https://core.telegram.org/bots/faq (broadcast limits)
