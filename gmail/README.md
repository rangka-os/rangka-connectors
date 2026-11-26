# gmail

Gmail API v1 (Google): send, search and read mail, and pick up new mail by polling the mailbox history.
Docs: https://developers.google.com/gmail/api/reference/rest

| Piece | What | OAuth scope |
|---|---|---|
| trigger `message_received` | polls users.messages.list every 5 minutes with the query setting (default `in:inbox newer_than:1d`) | gmail.readonly |
| `send_message` | users.messages.send with a base64url RFC 2822 `raw` | gmail.send |
| `list_messages` | users.messages.list with a Gmail search `q` | gmail.readonly |
| `get_message` | users.messages.get (`full`, `metadata`, ...) | gmail.readonly |
| `list_history`, `get_profile` | history records since a `startHistoryId`; the mailbox's current `historyId` | gmail.readonly |

## gmail or email?

- Use `email/` (IMAP/SMTP with an app password) when the mailbox is Gmail with an app password, or any other provider
  (hosting, Zoho, Microsoft 365). It needs no Google Cloud project, builds the message for you and keeps attachments.
  It is the simpler choice and the one that works today.
- Use `gmail/` when you must use OAuth (Workspace blocks app passwords), want Gmail search queries (`q`),
  labels and thread ids, or only the narrow `gmail.send` scope rather than a full mailbox password.

## Setup for the owner

1. Google Cloud Console: create a project, enable Gmail API, configure the OAuth consent screen, create an OAuth client
   (type Web application).
2. Get a refresh token for the scopes `https://www.googleapis.com/auth/gmail.send` and
   `https://www.googleapis.com/auth/gmail.readonly` (authorization URL with `access_type=offline&prompt=consent`;
   Google's OAuth Playground can do it once). Paste client ID, client secret, access token, refresh token.
3. No webhook URL to register: the connector polls. Each poll lists mail matching the `query` setting (default
   `in:inbox newer_than:1d`); a message already emitted is not emitted again (the kernel keeps event keys 30 days). Keep the
   window longer than the longest time the kernel may be down.

## Needs from the kernel

- **Consent flow**: the 0.5 kernel stores a pasted token and refreshes it (`grant_type=refresh_token`); it does not run
  the authorization-code consent. The owner pastes the first refresh token.
- **Message builder**: no RFC 2822/MIME builder and no base64url function in CEL. `send_message` takes a ready `raw`;
  to, subject and body inputs need a kernel builder (`experimental.send_builder`).
- **Pub/Sub push**: Gmail `users.watch` delivers through Cloud Pub/Sub with a signed JWT (RS256); the kernel cannot
  verify it, so there is no push trigger (`experimental.push`). Polling history is used instead.
- **History poll** (`experimental.history_poll`): a `startHistoryId` cursor would not miss mail outside a time window, but poll
  input cannot read auth fields and settings hold only defaults, so the owner's start id has nowhere to live. Until the
  poll can read it, the trigger lists messages by query. `list_history` stays as an action.

## Sources

- https://developers.google.com/gmail/api/reference/rest/v1/users.messages/send
- https://developers.google.com/gmail/api/reference/rest/v1/users.messages/list
- https://developers.google.com/gmail/api/reference/rest/v1/users.messages/get
- https://developers.google.com/gmail/api/reference/rest/v1/users.history/list
- https://developers.google.com/gmail/api/guides/push
