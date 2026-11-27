# freshdesk: Freshdesk tickets

Every Freshdesk account is at `https://<domain>.freshdesk.com`; `hosts:` carries that pattern, so the API key goes only to the
account entered in `domain`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). Status: **Spec**,
checked against synthetic fixtures only (no Freshdesk account). Still experimental: Basic auth with a fixed password and a poll
over a top-level array.

## What it covers

| | Name | Freshdesk API |
| --- | --- | --- |
| Action | `create_ticket {subject, description, requester_email, requester_name, external_ref, status, priority, source}` | `POST /api/v2/tickets` |
| Action | `get_ticket {ticket_ref}` | `GET /api/v2/tickets/{id}` |
| Action | `reply_ticket {ticket_ref, body, agent_id}` (public, emailed) | `POST /api/v2/tickets/{id}/reply` |
| Action | `add_note {ticket_ref, body, private, agent_id}` | `POST /api/v2/tickets/{id}/notes` |
| Trigger | `ticket_event` (webhook from an automation rule) | Trigger Webhook action |

Use case: a customer complaint about an invoice. `create_ticket` puts the invoice or order number in a tag (`external_ref`, max 32
characters) and in the description, because Freshdesk tickets have no external id field. The returned `ticket_ref` goes in the planned
helpdesk module's `helpdesk_ticket.external_ref` (rangka-apps issue #129). Freshdesk has no idempotency key: creates retry on 429 only.

## Webhook (ticket updates)

Freshdesk does not sign webhooks, so the check is a shared token (rule 11: the flags are real only because of it).
1. Admin > Workflows > Automations > Ticket Updates > New rule > action **Trigger Webhook**: method POST, URL
   `https://<your-rangka-host>/hooks/<org>/freshdesk/ticket_event`, content type JSON, **Advanced** body
   `{"ticket_id": "{{ticket.id}}", "event": "{{Triggered event}}"}` (event is optional; the placeholder is the one Freshdesk's article names).
2. Turn on **Add custom headers** and enter `X-Rangka-Token: <random-text>` on one line, no spaces between entries. Put the same text in the
   connector's `webhook_token`.
3. The trigger does not trust the body: it re-reads the ticket (`confirm: get_ticket`) and emits `status`, `priority`, `subject`, `updated_at` and
   `resolved` (status 4 or 5) from Freshdesk's answer. The owner's rule decides which updates fire it. A Ticket Creation rule can use the same URL.

## Setup (API key)

Profile Settings > Your API Key. Build the pasted credential without typing the key on a command line; run this, enter the key at the first
prompt and `X` at the second, then clear the terminal:
`read -rs U; read -rs P; printf '%s:%s' "$U" "$P" | base64 -w0; unset U P`
Fill `domain` with the account name only (`toko-contoh` for `toko-contoh.freshdesk.com`, no `https://`, no `.freshdesk.com`)
and paste the output into `basic_credentials`. Fill `domain` first: a key cannot be saved before the account is set.
Changing `domain` later deletes the stored keys (they belong to the account they were entered for), so enter them again. Keys
are saved for the account shown in the form.

## Needs from the kernel

- **Basic auth with a fixed password X** (`experimental.basic_user`).
- **Poll over a top-level array**: `GET /api/v2/tickets?updated_since=...` answers a bare JSON array, which a poll cannot walk, so there is
  no poll trigger (`experimental.poll_updated`).

## Sources

- https://developer.freshdesk.com/api/ (create, view, reply, note, authentication, rate limits)
- https://support.freshdesk.com/en/support/solutions/articles/132589 (Trigger Webhook: custom headers, JSON body)
- https://support.freshdesk.com/en/support/solutions/articles/50000009511-automation-examples-using-webhooks
