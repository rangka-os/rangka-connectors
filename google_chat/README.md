# Google Chat

Post a message or a card into one Google Chat space through an incoming webhook, optionally in a thread.

## Covers
- Actions `post_message` (text, optional `thread_key` and `reply_option`) and `post_card` (cards v2: header, one text
  paragraph, one link button). Output: `message_name` and `thread_name` (a webhook answer fills only these two).
- No trigger. Receiving messages needs a Chat app (bot): see "Needs from the kernel".

## Setup for the owner
1. In the space: space name > Apps & integrations > Webhooks > Add webhook. Name it, copy the URL
   `https://chat.googleapis.com/v1/spaces/SPACE_ID/messages?key=KEY&token=TOKEN`.
2. Paste `SPACE_ID` in "ID ruang", `KEY` in "Kunci webhook" and `TOKEN` in "Token webhook".
3. Threads: use a `thread_key` of your own (for example an invoice number). The first post with a new key starts the
   thread, later posts with the same key and `reply_option` `REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD` (or
   `REPLY_MESSAGE_OR_FAIL`) land in it. Without `reply_option` every post starts a new thread.
4. No OAuth scope: a webhook needs no Google sign-in.

Why the URL is split: the whole webhook URL is a secret, but the kernel refuses a secret inside a URL and allows one in the
query string only with `allow_secret_in: [query]` (a warning on purpose). So the path part (`space_id`) is a plain field and
`key` and `token` are secret fields sent in the query, the only place Chat accepts them. Anyone with the token can post
into the space: rotate by deleting the webhook and adding a new one. Do not put the token in a flow log.

Limits: 1 request per second per space, shared by all webhooks in it. A webhook has no request id, so a retried post can
appear twice; retries are only on 429 and 503.

## Needs from the kernel
- Chat app events (message received, card clicked): Chat posts to the app's HTTPS endpoint with `Authorization: Bearer <JWT>`
  signed by Google. The 0.5 kernel cannot verify a JWT bearer (signature against Google's keys, `iss`, `aud`, `exp`), so no
  trigger is declared; the design is under `experimental.chat_app_events`. A trigger would emit no money flags.
- Posting as a Chat app (OAuth, scope `https://www.googleapis.com/auth/chat.messages.create`, or service account) is not
  covered; the webhook is enough for notifications.

## Sources
- https://developers.google.com/workspace/chat/quickstart/webhooks
- https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/create
- https://developers.google.com/workspace/chat/api/reference/rest/v1/cards
- https://developers.google.com/workspace/chat/verify-requests-from-chat
