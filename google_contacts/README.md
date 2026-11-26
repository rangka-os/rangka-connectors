# google_contacts

Google People API v1: the owner's contacts. Docs: https://developers.google.com/people/api/rest

| Piece | What | OAuth scope |
|---|---|---|
| trigger `contact_changed` | polls connections.list with `syncToken` every 15 minutes (changed and deleted contacts) | contacts.readonly |
| `list_connections` | people/me/connections, `requestSyncToken`, pages of 1000 | contacts.readonly |
| `search_contacts` | people:searchContacts, prefix match, 30 results at most | contacts.readonly |
| `create_contact` | people:createContact | contacts |
| `update_contact` | PATCH people/{id}:updateContact with `updatePersonFields` and the contact's etag | contacts |

Scope `https://www.googleapis.com/auth/contacts` covers all of them; use `contacts.readonly` for a read-only connector.

## Setup for the owner

1. Google Cloud Console: create a project, enable People API, configure the OAuth consent screen, create an OAuth client
   (Web application).
2. Get a refresh token for the scope above (authorization URL with `access_type=offline&prompt=consent`; the OAuth
   Playground can do it once). Paste client ID, client secret, access token and refresh token.
3. No webhook URL: the People API has no push, the connector polls.

## Behaviour to know

- The first poll has no sync token and returns every contact; treat it as an import, not as new customers.
- A sync token expires 7 days after the full sync (`EXPIRED_SYNC_TOKEN`); a poll that fails with it needs the cursor
  cleared for a new full sync.
- A deleted contact arrives with `deleted: true` and only its `contact_ref`.
- `update_contact` needs the current etag (read it from `list_connections` or `search_contacts` first); a stale etag is a 400.
- Google asks for an empty-query warm-up `search_contacts` call before searching.

## Needs from the kernel

- Consent flow (the kernel only refreshes a pasted token).
- Clearing the poll cursor after an `EXPIRED_SYNC_TOKEN` answer (`experimental.expired_sync`).

## Sources

- https://developers.google.com/people/api/rest/v1/people.connections/list
- https://developers.google.com/people/api/rest/v1/people/searchContacts
- https://developers.google.com/people/api/rest/v1/people/createContact
- https://developers.google.com/people/api/rest/v1/people/updateContact
