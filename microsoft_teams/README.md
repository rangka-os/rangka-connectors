# Microsoft Teams

Posts to a Teams channel or chat through Microsoft Graph (delegated, the signed-in user is the sender), replies to a channel
message, and looks up team, channel and chat ids. No triggers yet (see "Needs from the kernel").

Actions: `post_channel_message`, `reply_to_channel_message`, `post_chat_message`, `list_joined_teams`, `list_channels`, `list_chats`.

## Auth setup (owner)
1. Microsoft Entra admin center > App registrations > New registration, **MULTI-TENANT** (supported account types: work or school accounts in any organizational directory; required, the token URL is fixed). Add a
   redirect URI you control for the one-time consent.
2. Certificates & secrets > New client secret. Paste client id and secret into the connector.
3. API permissions (Microsoft Graph, delegated) and grant consent: `ChannelMessage.Send` (channel post and reply),
   `ChatMessage.Send` (chat post), `Team.ReadBasic.All`, `Channel.ReadBasic.All`, `Chat.ReadBasic` (lists), plus `offline_access`.
**Own token (important):** this connector needs its OWN refresh token, minted with only the Graph scopes above. The kernel's refresh sends no scope, so a Power BI token fails with 401 here and a token minted with mixed resources returns only one resource's token. Never share tokens with `power_bi`.
4. Make the first access and refresh token once (authorization-code flow): open
   `https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize?client_id=<id>&response_type=code&redirect_uri=<uri>&scope=offline_access%20ChannelMessage.Send%20ChatMessage.Send%20Team.ReadBasic.All%20Channel.ReadBasic.All%20Chat.ReadBasic`
   (scopes prefixed with `https://graph.microsoft.com/`), sign in, then POST the returned `code` to `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (`grant_type=authorization_code`, `client_id`, `client_secret`, `code`, `redirect_uri`, same `scope`) and read `access_token` and `refresh_token` from the answer. Paste the
   `refresh_token` (and the `access_token`). The kernel refreshes it from then on.
Personal Microsoft accounts are not supported by these APIs. Teams must not be used as a log file (Microsoft terms).

## Webhook URL
`/hooks/<org>/microsoft_teams/change_notifications` receives Microsoft Graph change notifications (messages of a channel or chat). Requires the rangka-os release carrying
contract 0086.

- Set the `client_state` field to a random secret string (up to 128 characters), then create the Graph subscription (POST
  `https://graph.microsoft.com/v1.0/subscriptions`) with that same value as `clientState` and the hook URL as `notificationUrl`.
  The kernel refuses a secret in a request body, so create the subscription outside Rangka.
- Graph validates the URL with a POST carrying `?validationToken=`; the kernel answers it with the token as `text/plain` and
  starts nothing (within 10 seconds, so the site must be reachable when you create the subscription).
- Every notification is accepted only when each item in `value` carries the `clientState` (constant-time compare); Graph offers
  no signature. The notification only says that something changed; read the item with an action.
- Subscriptions expire and must be renewed with PATCH before then.

Inbound bot messages (Bot Framework JWT) stay experimental: the kernel does not verify that JWT.

## Needs from the kernel
- Delegated only, by Microsoft's design (contract 0084 adds client credentials, but posting to a channel or chat needs a signed-in user; the application permission exists only for migration). The token URL stays the multi-tenant `organizations` endpoint: a single-tenant app needs `{auth.tenant}` in `token_url`, which the kernel now allows but this connector does not use yet.
- Incoming webhooks (Workflows): Office 365 Connectors were retired in May 2026. The replacement is a Workflows flow with
  "When a Teams webhook request is received"; its URL carries a `sig=` secret in the query and a tenant-specific host
  (`*.logic.azure.com` or `*.environment.api.powerplatform.com`). Needs wildcard or auth-derived hosts in `hosts:` so the
  kernel may send a secret there. Modelled under `experimental.workflow_webhook` (adaptive card payload, 28 KB limit,
  4 requests per second). Sample body:
  `{"type":"message","attachments":[{"contentType":"application/vnd.microsoft.card.adaptive","contentUrl":null,"content":{"$schema":"http://adaptivecards.io/schemas/adaptive-card.json","type":"AdaptiveCard","version":"1.2","body":[{"type":"TextBlock","text":"Faktur contoh dibayar","wrap":true}]}}]}`
- Inbound bot messages: Bot Framework JWT (RS256 against the Bot Framework JWKS) verification. Experimental.
- Bot Framework JWT verification for inbound bot messages (`experimental.inbound_messages`).

## Sources
- https://learn.microsoft.com/en-us/graph/api/channel-post-messages?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/graph/api/chatmessage-post-replies?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/graph/api/chat-post-messages?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/graph/api/user-list-joinedteams?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/graph/api/channel-list?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/graph/api/chat-list?view=graph-rest-1.0
- https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook
