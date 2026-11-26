# azure_blob: Azure Blob Storage

**BLOCKED until the kernel supports a per-account or wildcard host (see Needs from the kernel).** Status: **Spec**, checked
against nothing live (no Azure account). Mostly experimental: only JSON documents are in `actions:`.

## What it covers

| | Name | Azure API |
| --- | --- | --- |
| Action | `put_json_blob {container, blob_name, document, if_none_match}` | Put Blob, `PUT /<container>/<blob>`, `x-ms-blob-type: BlockBlob`, 201 empty |
| Action | `get_json_blob {container, blob_name}` | Get Blob, `GET /<container>/<blob>` |
| No trigger | | Blob events come through Event Grid (signed subscription handshake), not covered |

The body is a JSON document and the blob gets the type `application/json`: the kernel sends JSON only. A file (PDF, image)
cannot be stored (see below). `get_json_blob` returns the JSON object itself; a blob that is not JSON comes back as
`{response: "<text>"}`.

## Setup for the owner

1. Azure portal: create or pick a storage account and container. Note the account name (without `.blob.core.windows.net`).
2. Entra admin center > App registrations: register an app, give it the role **Storage Blob Data Contributor** (write) or
   **Storage Blob Data Reader** (read) on the container or account.
3. Get the first tokens outside Rangka with scopes `https://storage.azure.com/.default offline_access`, and paste
   `client_id`, `client_secret` (if any), `access_token`, `refresh_token`, `account` into the connector. The kernel refreshes at
   `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (fixed, multi-tenant `organizations`: a personal
   Microsoft account or a tenant that needs its own endpoint is not served).

## Needs from the kernel

- **Per-account host (blocks the connector).** Same gap as `infobip`: `<account>.blob.core.windows.net` is the only
  documented host; `hosts:` needs a wildcard (`*.blob.core.windows.net`) or an auth-derived host.
- **Binary request body** (Put Blob of a file) and **binary answer** (Get Blob of a file): the kernel marshals JSON and reads
  answers as JSON or text (rule 14).
- **XML answers**: List Blobs has no JSON form; the kernel keeps a non-JSON answer as one text.
- **Shared Key** (HMAC-SHA256 with the base64 account key over a canonical string) and **SAS token** (a whole token
  appended to the query) are not expressible. Entra OAuth is the supported route; client credentials are not.
- Response headers (ETag, version id of Put Blob) are unreadable; the action returns nothing.

## Sources

- https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob
- https://learn.microsoft.com/en-us/rest/api/storageservices/get-blob
- https://learn.microsoft.com/en-us/rest/api/storageservices/list-blobs
- https://learn.microsoft.com/en-us/rest/api/storageservices/delegate-access-with-shared-access-signature
