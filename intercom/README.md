# intercom: Intercom tickets

Status: **Spec**, checked against synthetic fixtures only (no Intercom workspace). Intercom has fixed regional hosts, so nothing blocks it.

## What it covers

| | Name | Intercom API |
| --- | --- | --- |
| Action | `create_ticket {ticket_type_id, contact_email, subject, description, external_ref, company_id}` | `POST /tickets` |
| Action | `get_ticket {ticket_ref}` | `GET /tickets/{id}` |
| Action | `reply_ticket {ticket_ref, body, message_type}` (`comment` to the customer, `note` internal) | `POST /tickets/{id}/reply` |
| Trigger | `ticket_event` (webhook, signed) | topics `ticket.*` |

Use case: a customer complaint about an invoice. `create_ticket` puts the invoice or order number in the description (`[Rangka: INV-...]`), because
Intercom has no external reference field on a ticket; the returned `ticket_ref` (the ticket `id`, not the Inbox number) goes in the planned helpdesk
module's `helpdesk_ticket.external_ref` (rangka-apps issue #129), which holds the invoice link. `ticket_event` emits `event_ref`, `topic`, `ticket_ref`,
`status` (submitted, in_progress, waiting_on_customer, resolved) and the flags `resolved`, `closed`, `customer_replied`, `agent_replied`; flows filter on
`topic`. For `ticket.closed` Intercom nests the ticket, so `status` is null there.
Intercom has no idempotency key: creates and replies retry on 429 only.

## Setup (owner)

1. Developer Hub > New app (or your private app). Authentication: copy the access token. Permissions: Read and write tickets, Read conversations, Read and list contacts.
2. Basic info: copy the Client secret. Fill `access_token`, `client_secret`, `api_host` (`api.intercom.io` US, `api.eu.intercom.io` EU, `api.au.intercom.io` AU, per the
   workspace's data region) and `admin_id` (the admin shown as author of replies).
3. The contact must already exist in Intercom (matched by email). `ticket_type_id` comes from Settings > Ticket types.
4. Webhooks (Developer Hub > Webhooks): endpoint `https://<your-rangka-host>/hooks/<org>/intercom/ticket_event`, topics `ticket.created`, `ticket.state.updated`,
   `ticket.contact.replied`, `ticket.admin.replied`, `ticket.note.created`, `ticket.resolved`, `ticket.closed`. Intercom signs each with `X-Hub-Signature: sha1=<hex>`
   (HMAC-SHA1 of the raw body, client secret as key); the kernel checks it (`hmac-sha1`, hex, prefix `sha1=`). Intercom resends after 5 seconds without a 200.

## Needs from the kernel

Nothing blocks the actions or the trigger. Scopes are set in the Developer Hub (token permissions), not per request.

## Sources

- https://developers.intercom.com/docs/references/rest-api/api.intercom.io/tickets/createticket
- https://developers.intercom.com/docs/references/rest-api/api.intercom.io/tickets/getticket
- https://developers.intercom.com/docs/references/rest-api/api.intercom.io/tickets/replyticket
- https://developers.intercom.com/docs/references/webhooks/webhook-models
- https://developers.intercom.com/docs/webhooks/webhook-notifications
