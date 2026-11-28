# mailchimp: contacts, tags and campaigns in Mailchimp audiences

**PRIMARY RISK, UNVERIFIED: the host.** The current reference shows only `https://api.mailchimp.com/3.0`, but the official clients and older guides use `https://<dc>.api.mailchimp.com/3.0` (dc = the key suffix, e.g. `us19`), and no source read says the bare host accepts a key. Test the bare host with a real key first (`GET /3.0/ping`). The connector declares the bare host and has a `dc` auth field for when the kernel allows a per-account host.

Requires the rangka-os release that carries contract 0087 (`md5()`, `lowerAscii()` in an input default).

Status: **Spec** (the webhook trigger requires the rangka-os release carrying contract 0086). Add or update a contact in an audience (list) with merge fields and tags, read it, unsubscribe or archive it, set tags, send a campaign, start a classic automation. Checked against synthetic fixtures only (no Mailchimp account yet).

## What it covers

| | Name | Mailchimp API |
| --- | --- | --- |
| Action | `audiences_list {count, offset}` | `GET /3.0/lists` |
| Action | `member_upsert {list_id, email, status_if_new, status, merge_fields, tags, language, ip_signup, consented_at}` | `PUT /3.0/lists/{list_id}/members/{email}` |
| Action | `member_get {list_id, email}` | `GET .../members/{email}` |
| Action | `member_unsubscribe {list_id, email}` | `PATCH .../members/{email}` status `unsubscribed` |
| Action | `member_archive {list_id, email}` | `DELETE .../members/{email}` |
| Action | `member_tags_set {list_id, email, tags, is_syncing}` (the member hash is `md5(email.trim().lowerAscii())`, computed by the kernel) | `POST .../members/{subscriber_hash}/tags` |
| Action | `campaign_send {campaign_id}` (whole audience, cannot be undone) | `POST /3.0/campaigns/{id}/actions/send` |
| Action | `automation_start {workflow_id}` | `POST /3.0/automations/{id}/actions/start-all-emails` |
| Webhook | subscribe, unsubscribe, cleaned (bounce) | `list_event`, verified (see Webhook) |

## Setup for the owner

1. Mailchimp > Profile > Extras > API keys > Create A Key. Paste it into the connector field `api_key`. The key has full access to the account.
2. Fill `dc` with the key suffix (e.g. `us19`); it is not used until the kernel supports a per-account host. The get, update, archive and upsert member paths take the email in place of Mailchimp's MD5 hash; always pass it in lowercase. Tags are added with the `tags` input of `member_upsert`, or added and removed with `member_tags_set`, which hashes the email itself.
3. `member_upsert` defaults `status_if_new` to `pending`: Mailchimp sends its confirmation email (double opt-in). Use `subscribed` only for a contact who already agreed.

## Personal data and consent (UU PDP)

Email addresses, names and tags are personal data under UU PDP (Law 27/2022). Add a contact only when the person agreed to receive marketing email (opt-in), keep the proof (`ip_signup`, `consented_at`, the date and wording of the form), and honour an unsubscribe or a deletion request: `member_unsubscribe` keeps the address marked as unsubscribed so it is not re-added; a permanent erasure is Mailchimp's delete-permanent action, not in this connector.

## Webhook

`list_event` receives the audience webhook. Register `https://<your site>/hooks/<org>/mailchimp/list_event` in Audience > Settings >
Webhooks (or `POST /lists/{list_id}/webhooks`) and tick the events; one URL receives every event, so flows filter on `type`.

- **Signing must be on.** Mailchimp's HMAC is optional and its secret is shown once, when signing is enabled; put it in the
  `signing_secret` field. A webhook without signing is refused (401), because the trigger does not run unverified.
- The check: `X-Mailchimp-Signature: t=<unix>,v1=<hex>`, HMAC-SHA256 of `<t>.<raw body>`; a request more than 5 minutes off is
  refused.
- The body is read as form fields (`data[email]`, `data[merges][FNAME]` as sent). The docs page says urlencoded although its
  examples look like JSON: if a delivery shows JSON, switch the trigger to `body: json` and the emit paths to `data.email` and so on.
- Mailchimp checks a new URL with a GET that must answer 200; the trigger answers it with an empty 200 (the current docs page
  does not describe this check, so confirm it when you add the webhook).
- No money flows from this trigger: it reports audience changes only.

## Needs from the kernel

- **Per-account (data-center) host.** Unverified whether the bare host works; if a key is refused there, every action is blocked until `hosts:` or the URL accepts `{auth.dc}`, as for infobip.
- Nothing for the subscriber hash: `md5()` is a kernel function (contract 0087), so `member_tags_set` is an ordinary action.

## Sources

- https://mailchimp.com/developer/marketing/api (every page read as .md)
- https://mailchimp.com/developer/marketing/api-concepts/authentication
- https://mailchimp.com/developer/marketing/api-concepts/webhooks
- https://mailchimp.com/developer/marketing/api-concepts/rate-limits-and-timeouts
