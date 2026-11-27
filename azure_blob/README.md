# azure_blob: Azure Blob Storage

`hosts:` carries the account pattern `<account>.blob.core.windows.net` and the Entra token host, so the token goes only to the
storage account entered in `account`. **Requires the rangka-os release carrying contract 0082** (per-account hosts). Status:
**Spec**, checked against nothing live (no Azure account). Mostly experimental: only JSON documents are in `actions:`; files,
XML listings, Shared Key and SAS stay blocked (see Needs from the kernel).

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
   Enter `account` first: a key cannot be saved before the account is set.
2. Entra admin center > App registrations: register an app, give it the role **Storage Blob Data Contributor** (write) or
   **Storage Blob Data Reader** (read) on the container or account.
3. Get the first tokens outside Rangka with scopes `https://storage.azure.com/.default offline_access`, and paste
   `client_id`, `client_secret` (if any), `access_token`, `refresh_token`, `account` into the connector. The kernel refreshes at
   `https://login.microsoftonline.com/organizations/oauth2/v2.0/token` (fixed, multi-tenant `organizations`: a personal
   Microsoft account or a tenant that needs its own endpoint is not served).
4. Changing `account` later deletes the stored keys (they belong to the account they were entered for), so enter them again.
   Keys are saved for the account shown in the form.

Sovereign and China clouds (`blob.core.usgovcloudapi.net`, `blob.core.chinacloudapi.cn`, and their Entra hosts) are not covered: the host suffix is fixed to `.blob.core.windows.net`.

## Needs from the kernel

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
