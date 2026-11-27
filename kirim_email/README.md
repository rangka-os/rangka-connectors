# kirim_email: subscribers in Kirim.Email lists

Status: **Spec, BLOCKED until the kernel can compute the per-request `Auth-Token` and `Timestamp` headers** (the form body is covered by rangka-os contract 0083: `subscriber_add` declares `request.encoding: form`) (Indonesian email marketing service). Lists, add / read / remove a subscriber with tags and custom fields. Checked against one synthetic fixture only (no account yet).

## What it covers

| | Name | Kirim.Email Marketing API (`https://api.kirim.email/v3`) |
| --- | --- | --- |
| Action | `lists_get {limit, offset}` | `GET /list` |
| Experimental action | `subscriber_add {list_id, email, full_name, tags, fields}` (form body, under `experimental.actions`) | `POST /subscriber/` |
| Action | `subscriber_get {email}` | `GET /subscriber/email/{email}` |
| Experimental action | `subscriber_delete {email}` (list id location unknown) | `DELETE /subscriber/email/{email}` |

No trigger: the marketing API collection documents no webhook (its "New Automation" external triggers are GET reads). Documented but left out: broadcasts (create, update, delete), subscriber update, forms, landing pages, subscriber fields. The collection shows no response example for the subscriber methods, so those actions have no `output`.

## Setup for the owner

Get the username and API key from the Kirim.Email application page. The connector fields are `username` (header `Auth-Id`) and `api_key`.

## Personal data and consent (UU PDP)

Email, name and phone are personal data under UU PDP (Law 27/2022). Add a subscriber only with their consent (opt-in), keep the proof, and delete or stop mailing on request.

## Needs from the kernel

- **Per-request token.** `Auth-Token` is the hex HMAC-SHA256, keyed by the API key, of `<username>::<api key>::<unix time>`, with the same unix time in a `Timestamp` header. `auth.sign` joins lines with a newline and `{request.timestamp}` is UTC text, not epoch seconds (`experimental.sign`).
- Form request bodies: covered by contract 0083. `subscriber_add` declares `encoding: form` and its `fields` JSON input flattens to `fields[no_hp]`; it stays experimental only because of the token above.
- `subscriber_delete` is under `experimental.actions`: the collection says it deletes by email and list id but not where the list id goes; destructive, so confirm on an account first.

## Sources

- https://docs.kirim.email/developer/ (links to the Marketing API)
- https://documenter.getpostman.com/view/23706886/2s83zduQge (the API reference, redirected from https://www.kontakapi.com/)

## Sample (not a fixture)

`POST /subscriber/` form fields: `lists=19`, `full_name=Contoh`, `email=budi@contoh.example`, `fields[no_hp]=+6281200000001`, `tags=pelanggan, promo`.
