# mailchimp: contacts, tags and campaigns in Mailchimp audiences

**PRIMARY RISK, UNVERIFIED: the host.** The current reference shows only `https://api.mailchimp.com/3.0`, but the official clients and older guides use `https://<dc>.api.mailchimp.com/3.0` (dc = the key suffix, e.g. `us19`), and no source read says the bare host accepts a key. Test the bare host with a real key first (`GET /3.0/ping`). The connector declares the bare host and has a `dc` auth field for when the kernel allows a per-account host.

Status: **Spec, experimental for the webhook**. Add or update a contact in an audience (list) with merge fields and tags, read it, unsubscribe or archive it, set tags, send a campaign, start a classic automation. Checked against synthetic fixtures only (no Mailchimp account yet).

## What it covers

| | Name | Mailchimp API |
| --- | --- | --- |
| Action | `audiences_list {count, offset}` | `GET /3.0/lists` |
| Action | `member_upsert {list_id, email, status_if_new, status, merge_fields, tags, language, ip_signup, consented_at}` | `PUT /3.0/lists/{list_id}/members/{email}` |
| Action | `member_get {list_id, email}` | `GET .../members/{email}` |
| Action | `member_unsubscribe {list_id, email}` | `PATCH .../members/{email}` status `unsubscribed` |
| Action | `member_archive {list_id, email}` | `DELETE .../members/{email}` |
| Experimental action | `member_tags_set {list_id, subscriber_hash, tags, is_syncing}` (needs md5) | `POST .../members/{subscriber_hash}/tags` |
| Action | `campaign_send {campaign_id}` (whole audience, cannot be undone) | `POST /3.0/campaigns/{id}/actions/send` |
| Action | `automation_start {workflow_id}` | `POST /3.0/automations/{id}/actions/start-all-emails` |
| Webhook | subscribe, unsubscribe, cleaned (bounce) | not receivable yet, see below |

## Setup for the owner

1. Mailchimp > Profile > Extras > API keys > Create A Key. Paste it into the connector field `api_key`. The key has full access to the account.
2. Fill `dc` with the key suffix (e.g. `us19`); it is not used until the kernel supports a per-account host. The get, update, archive and upsert member paths take the email in place of Mailchimp's MD5 hash; always pass it in lowercase. Adding tags works today through the `tags` input of `member_upsert`; removing tags and `member_tags_set` need md5 (below).
3. `member_upsert` defaults `status_if_new` to `pending`: Mailchimp sends its confirmation email (double opt-in). Use `subscribed` only for a contact who already agreed.

## Personal data and consent (UU PDP)

Email addresses, names and tags are personal data under UU PDP (Law 27/2022). Add a contact only when the person agreed to receive marketing email (opt-in), keep the proof (`ip_signup`, `consented_at`, the date and wording of the form), and honour an unsubscribe or a deletion request: `member_unsubscribe` keeps the address marked as unsubscribed so it is not re-added; a permanent erasure is Mailchimp's delete-permanent action, not in this connector.

## Needs from the kernel

- **List webhook (blocks the trigger).** Mailchimp posts `application/x-www-form-urlencoded` (`type`, `fired_at`, `data[email]`, `data[merges][FNAME]` ...), which the kernel refuses; so no trigger is declared. The planned trigger and its emit are under `experimental.webhook`. Register `/hooks/<org>/mailchimp/list_event` as the callback URL of the audience (Audience > Settings > Webhooks) once supported: one URL receives every ticked event, so one trigger with a `type` flows filter on (rule 12).
- **Webhook signature.** Optional HMAC: header `X-Mailchimp-Signature: t=<unix>,v1=<hex>`, HMAC-SHA256 of `<t>.<raw body>` with the secret shown once at creation. `verify:` cannot express the `t=,v1=` header and the timestamp-prefixed message. Until then the webhook would be unverified and must not drive anything that matters.
- **Per-account (data-center) host.** Unverified whether the bare host works; if a key is refused there, every action is blocked until `hosts:` or the URL accepts `{auth.dc}`, as for infobip.
- **MD5 of the lowercase email.** The tags endpoint documents only the subscriber hash, so `member_tags_set` is under `experimental.actions`.

## Sources

- https://mailchimp.com/developer/marketing/api (every page read as .md)
- https://mailchimp.com/developer/marketing/api-concepts/authentication
- https://mailchimp.com/developer/marketing/api-concepts/webhooks
- https://mailchimp.com/developer/marketing/api-concepts/rate-limits-and-timeouts
