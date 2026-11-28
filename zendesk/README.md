# zendesk: Zendesk Support tickets

Every Zendesk account is at `https://<subdomain>.zendesk.com`; `hosts:` carries that pattern, so the API token goes only to
the account entered in `subdomain`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). Status:
**Spec**, checked against synthetic fixtures only (no Zendesk account). Still experimental: the webhook signature and a built
`<email>/token` Basic user name.

## What it covers

| | Name | Zendesk API |
| --- | --- | --- |
| Action | `create_ticket {subject, description, requester_email, requester_name, external_id, priority, tags}` | `POST /api/v2/tickets` |
| Action | `get_ticket {ticket_ref}` | `GET /api/v2/tickets/{id}` |
| Action | `add_comment {ticket_ref, body, public}` | `PUT /api/v2/tickets/{id}` with `ticket.comment` |
| Action | `list_changed_tickets {start_time, cursor}` (the poll's action) | `GET /api/v2/incremental/tickets/cursor` |
| Trigger | `ticket_changed` (poll, every 5 minutes) | incremental ticket export |

Use case: a customer complaint about an invoice. A flow calls `create_ticket` with `external_id` = the invoice or order
number and keeps the returned `ticket_ref` in the planned helpdesk module's `helpdesk_ticket.external_ref` (rangka-apps
issue #129). `ticket_changed` emits `ticket_ref`, `external_id`, `status`, `solved`, so a flow finds the helpdesk ticket by
`external_id` or `ticket_ref` and mirrors the status. `add_comment` with `public: false` is an internal note.
The first poll starts at 00:00 UTC of today; later polls send the cursor. The export is admin only and limited to 10 requests a minute.
Zendesk has no idempotency key for ticket creation: creates retry on 429 only.

## Setup (owner)

1. Admin Center > Apps and integrations > APIs > Zendesk API > enable token access > Add API token. Copy it once.
2. Build the pasted credential without typing the token on a command line (it would stay in shell history). Run this, type the
   email as `you@example.com/token` at the first prompt and the token at the second, then clear the terminal:
   `read -rs U; read -rs P; printf '%s:%s' "$U" "$P" | base64 -w0; unset U P`
3. Fill `subdomain` with the account name only (`toko-contoh` for `toko-contoh.zendesk.com`, no `https://`, no `.zendesk.com`)
   and paste the output into `basic_credentials`. Fill `subdomain` first: a key cannot be saved before the account is set.
4. Changing `subdomain` later deletes the stored keys (they belong to the account they were entered for), so paste the
   credential again. Keys are saved for the account shown in the form.

## Needs from the kernel

- **Basic auth with a built user name** `<email>/token` (`experimental.basic_user`).

## Webhook (requires the rangka-os release carrying contract 0086)

`ticket_webhook` takes a Zendesk webhook. Create the webhook in Admin Center > Apps and integrations > Webhooks (endpoint
`https://<your site>/hooks/<org>/zendesk/ticket_webhook`, method POST, JSON), reveal its signing secret and put it in
`signing_secret`. Then add a trigger or automation that calls it with the body:

    {"ticket_id": "{{ticket.id}}", "external_id": "{{ticket.external_id}}", "subject": "{{ticket.title}}",
     "status": "{{ticket.status}}", "priority": "{{ticket.priority}}", "updated_at": "{{ticket.updated_at_with_timestamp}}"}

The signature is checked: base64 HMAC-SHA256 of `X-Zendesk-Webhook-Signature-Timestamp` followed by the raw body. Zendesk
documents no tolerance and no timestamp format, so the connector reads the timestamp as RFC 3339 and refuses one more
than 15 minutes off; this format is an assumption: confirm it with one real delivery. A wrong guess refuses every delivery (fails closed, 401); if so, remove `timestamp` and `max_age`. `solved` comes from the signed body.
The poll `ticket_changed` stays available. Like the rest of the connector, the webhook is blocked by the per-account host
only for API calls; receiving works without it.

## Sources

- https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/
- https://developer.zendesk.com/api-reference/ticketing/ticket-management/incremental_exports/
- https://developer.zendesk.com/documentation/webhooks/verifying/
