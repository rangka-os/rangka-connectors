# Outlook (Microsoft Graph, delegated)

Mail and calendar of the signed-in Microsoft 365 / Outlook.com user through Microsoft Graph v1.0. Spec only (`Spec`): not run
against a real tenant yet. Delegated permissions only (the user's own mailbox, `/me`).

## Outlook (this connector) or Email (IMAP/SMTP)?

- Use **outlook** for Microsoft 365 / Exchange Online and Outlook.com mailboxes. It signs in with Entra ID OAuth, needs no
  app password, also does the calendar (Teams meeting links) and reads new mail with a delta poll.
- Use **email** (IMAP/POP3 + SMTP, password) for any other provider (hosting, Zoho, Gmail app password) and for on-premises
  Exchange. For Microsoft 365 it relies on basic auth (user name and app password), which Microsoft is retiring for Exchange
  Online (IMAP/POP/SMTP AUTH); the kernel has no XOAUTH2 mail, so do not start new Microsoft 365 setups on `email`.

## What it covers

| Action / trigger | Graph call | Delegated scope (least privileged first) |
|---|---|---|
| `send_mail` | `POST /me/sendMail` (202, no body) | `Mail.Send` |
| `list_messages` | `GET /me/mailFolders/{folder}/messages` | `Mail.ReadBasic` (no body), `Mail.Read` |
| `get_message` | `GET /me/messages/{id}` | `Mail.ReadBasic` (no body), `Mail.Read` |
| trigger `new_mail` (poll 5 min) | `GET /me/mailFolders/inbox/messages/delta` | `Mail.ReadBasic`, `Mail.Read` |
| `create_event`, `create_event_with_teams` | `POST /me/events` (Teams: `isOnlineMeeting` + `onlineMeetingProvider: teamsForBusiness`) | `Calendars.ReadWrite` |
| `update_event` | `PATCH /me/events/{id}` | `Calendars.ReadWrite` |
| `delete_event` | `DELETE /me/events/{id}` (204) | `Calendars.ReadWrite` |
| `list_calendar_view` | `GET /me/calendarView` | `Calendars.ReadBasic`, `Calendars.Read` |
| trigger `event_changed` (poll 5 min) | `GET /me/calendarView/delta` | `Calendars.Read` |

Plus `offline_access` for the refresh token. One set for everything: `offline_access Mail.Send Mail.Read Calendars.ReadWrite`
(prefix `https://graph.microsoft.com/` is optional for these Graph names).

Notes
- `send_mail` has no idempotency key in Graph: `request_ref` is the kernel's dedupe key; retries only on 429. Delivery is not
  confirmed by the 202. Messages are limited to 4 MB including attachments.
- Events: `transaction_id` is Graph's `transactionId` (idempotency). `start`/`end` are `{dateTime, timeZone}`. Teams meetings
  are work or school accounts only.
- `new_mail` first poll reads only mail received since the start of today (UTC); later polls read changes. Read/unread
  changes and moves arrive too: flows filter on `is_read` and `removed` and key on `message_id` + `change_key`.
- `event_changed` first poll covers one month back to six months ahead; Graph encodes that window in the delta token, so after
  about six months clear the cursor (below) to move the window.
- Delta states can expire (HTTP 410). Clear the cursor and the next poll starts again:
  `delete from rk_poll_cursors where org_id = '<org>' and connector = 'outlook' and trigger in ('new_mail','event_changed');`

## Setup for the owner

1. Entra admin center > App registrations > New registration. Supported account types: **multi-tenant** ("Accounts in any
   organizational directory"). The app registration MUST be multi-tenant: the token URL is fixed to `/organizations` (the
   kernel cannot put a tenant in it), which refuses a single-tenant registration. Work or school accounts only: personal
   Outlook.com accounts are not served by this token URL. Add a redirect URI.
2. API permissions > Microsoft Graph > Delegated: the scopes above and `offline_access`. Create a client secret (or enable
   public client flows and leave the secret empty).
3. Sign in once: open
   `https://login.microsoftonline.com/organizations/oauth2/v2.0/authorize?client_id=<id>&response_type=code&redirect_uri=<uri>&scope=offline_access%20Mail.Send%20Mail.Read%20Calendars.ReadWrite`,
   approve, exchange the `code` at `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (`grant_type=authorization_code`)
   and paste `refresh_token` and `access_token` into the connector. The kernel refreshes the access token itself.
   The kernel's refresh sends no `scope`, and a Microsoft refresh token is bound to one resource: request ALL the Graph scopes
   together in this one consent (do not mix other resources such as another API), and when you add scopes later get a new
   refresh token and replace the stored one.
4. Work or school tenants may need an admin to consent to the scopes.

## Webhook URL

`/hooks/<org>/outlook/mail_notification` receives Microsoft Graph change notifications (Outlook mail; up to 7 days per subscription). Requires the rangka-os release carrying
contract 0086.

- Set the `client_state` field to a random secret string (up to 128 characters), then create the Graph subscription (POST
  `https://graph.microsoft.com/v1.0/subscriptions`) with that same value as `clientState` and the hook URL as `notificationUrl`.
  The kernel refuses a secret in a request body, so create the subscription outside Rangka.
- Graph validates the URL with a POST carrying `?validationToken=`; the kernel answers it with the token as `text/plain` and
  starts nothing (it must happen within 10 seconds, so the site must be reachable when you create the subscription).
- Every notification is accepted only when each item in `value` carries the `clientState` (constant-time compare); Graph offers
  no signature. The notification only says that something changed; read the item or use the poll.
- Subscriptions expire and must be renewed with PATCH before then; Graph reports it in lifecycle notifications.

## Needs from the kernel

- **Full-URL delta cursor.** Graph wants the whole `@odata.deltaLink` for the next round. poll.go can store any text as a
  cursor and follows `@odata.nextLink` as an absolute URL on the same host, but the first request of a poll cannot be an
  absolute URL from the cursor (URL placeholders are path-escaped; the page-URL override applies to later pages only). So the
  cursor holds only the `$deltatoken` value, cut with `replace()`, and is sent as the `$deltatoken` query. The calendar link
  form (`.../me/calendarView/delta?$deltatoken=`) is verbatim in the docs; the mail link form varies in the docs
  (`mailFolders/inbox`, `mailfolders('inbox')`, an id) and three are handled. If the link has another shape (a folder id, `/users/<id>`, `/beta`, extra
  parameters, different casing) the cursor expression returns '' when `://` is still in the result, so the old cursor is kept: the
  poll then reads the same round again every time and never advances (first poll: it never stores a cursor). It does not fail,
  and nothing resets it, so watch for a trigger that keeps re-emitting. The kernel dedupes by emitted fields, which hides most
  repeats. Percent escapes in the token are decoded for %3D %2B %2F %3B %23 %25 (the renderer encodes the query once more, render.go
  Encode); any other escape would be double-encoded, which Graph refuses. `$deltatoken` is sent as `%24deltatoken` (the renderer
  encodes the key); that Graph accepts this is unverified. Wanted: a cursor used as the request URL, or a
  CEL query-parameter extractor.
- **Subscription with a secret in the request body** (`experimental.notifications`): the secret `clientState` is refused in a request body, so the owner creates and renews the subscription outside Rangka.
- **Delegated only, on purpose (contract 0084).** The rangka-os release carrying contract 0084 can run client credentials with the tenant in
  the token URL, but a connector holds one grant and every action here is on `/me` (mail, calendar), which an app-only token cannot use
  (it needs `/users/{id}/...` and application permissions such as `Mail.Send`). So this connector stays on a pasted refresh token; an
  app-only Outlook would be a separate connector with a mailbox field and `/users/{auth.mailbox}` paths (`experimental.app_only`).
  The consent flow (a button that signs the owner in) is not run (`experimental.consent`).
- **410 on an expired delta state** should reset the cursor (`experimental.on_error`).
- Existing connector note: `google_calendar` maps its poll action's output (`output:` with `next_sync_token`) but its trigger reads
  `cursor: nextSyncToken` and `next: nextPageToken`: with `output:` set the kernel keeps only the mapped keys (call.go mapOutput),
  so those would be empty. Not changed here. This connector leaves `output:` off its poll actions for that reason.

## Sources

- https://learn.microsoft.com/en-us/graph/api/user-sendmail
- https://learn.microsoft.com/en-us/graph/api/user-list-messages, https://learn.microsoft.com/en-us/graph/api/message-get
- https://learn.microsoft.com/en-us/graph/api/message-delta, https://learn.microsoft.com/en-us/graph/delta-query-messages
- https://learn.microsoft.com/en-us/graph/api/user-post-events, https://learn.microsoft.com/en-us/graph/api/event-update, https://learn.microsoft.com/en-us/graph/api/event-delete
- https://learn.microsoft.com/en-us/graph/api/user-list-calendarview, https://learn.microsoft.com/en-us/graph/api/event-delta, https://learn.microsoft.com/en-us/graph/delta-query-events
- https://learn.microsoft.com/en-us/graph/api/subscription-post-subscriptions, https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks

## Fix round 1

- Both delta cursors return '' (keep the old cursor) when `://` remains after the prefix is cut (`contains()` exists in
  rangka-os/kernel/internal/cel/eval.go), instead of storing a URL.
- Percent escapes %3D %2B %2F %3B %23 %25 (and lowercase) are decoded in both cursors, %25 last. Other escapes are not.
- `save_to_sent_items`, `is_all_day` and `is_online_meeting` are `type: bool`; a whole-string placeholder keeps the typed value
  in a JSON body (render.go template), so Graph gets a JSON boolean.
- README: refresh scope and per-resource refresh token note; `%24deltatoken` unverified.
