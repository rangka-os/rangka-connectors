# zendesk: Zendesk Support tickets

**BLOCKED until the kernel supports a per-account host.** Every Zendesk account is at `https://<subdomain>.zendesk.com`; the
connector declares no `hosts:`, so the kernel will refuse to send the API token. Status: **Spec**, checked against synthetic
fixtures only (no Zendesk account).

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
3. Fill `subdomain` and paste the output into `basic_credentials`.

## Needs from the kernel

- **Per-account host (blocks the connector)**: `*.zendesk.com` or an auth-derived host in `hosts:` (`experimental.hosts_needed`).
- **Basic auth with a built user name** `<email>/token` (`experimental.basic_user`).
- **Webhook signature** (no webhook trigger is declared, rule 11): Zendesk sends `X-Zendesk-Webhook-Signature` =
  base64(HMAC-SHA256(secret, timestamp header + raw body)) with the timestamp in `X-Zendesk-Webhook-Signature-Timestamp`.
  Signature `lines` are joined with a newline and can name only a digest of the body, so timestamp + raw body is not
  expressible (`experimental.webhook_verify`). The poll is the supported route meanwhile.

## Sources

- https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/
- https://developer.zendesk.com/api-reference/ticketing/ticket-management/incremental_exports/
- https://developer.zendesk.com/documentation/webhooks/verifying/
