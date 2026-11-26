# wati: WhatsApp through WATI

Spec for WATI (WhatsApp Business Solution Provider). Status: **Spec**, checked against synthetic fixtures only.

## What it covers

| | Name | WATI API |
| --- | --- | --- |
| Action | `send_template {to, template, broadcast_name, params, message_ref}` | `POST /api/ext/v3/messageTemplates/send` |
| Action | `send_session_text {to, text, message_ref}` (24-hour window) | `POST /{tenantId}/api/v1/sendSessionMessage/{target}` |
| Trigger | `message_event` (ONE trigger, `kind` = `message` or `status`) | `message`, `sentMessageDELIVERED_v2`, `sentMessageREAD_v2`, `templateMessageFailed`, `sessionMessageFailed` |

`message_ref` is sent as `local_message_id` / `localMessageId`; WATI echoes it in every status event, so it is the stable
reference of a sent message. Inbound messages use `whatsappMessageId`. WATI says plainly that `local_message_id` is not an
idempotency guarantee, so the kernel's idempotency key on `message_ref` is what prevents a double send.

HTTP 200 from a send is not success: read `success` / `error` (template) or `ok` (session text). Acceptance is not delivery.

## Setup for the owner

1. WATI > Connector > API > Create API Token (scopes `messagetemplatev3:write` and `conversations:write`, or `api`).
   The host depends on the region: `live-mt-server.wati.io` (Global), `eu-api.wati.io` (EU), `ksa-api.wati.io` (KSA).
   The Tenant ID is the number in your API docs URL. `channel` is only needed when the workspace has several numbers.
2. Webhook: WATI > Connector > Webhooks (or `POST /{tenantId}/api/v2/webhookEndpoints`). The documented model is one subscription
   = one URL plus a list of event types; several subscriptions with different URLs are not documented. So register ONE URL
   (the kernel runs only the trigger named in the URL):

   `/hooks/<org>/wati/message_event`  with event types `message`, `sentMessageDELIVERED_v2`, `sentMessageREAD_v2`,
   `templateMessageFailed`, `sessionMessageFailed`.

   Check the names with `GET /api/ext/v3/webhooks/event-types`, enable the subscription (status 1) and answer 2xx.
   The trigger emits `kind` (`message` for a customer message, `status` for an event on a message we sent); fields of the
   other shape are null. A flow starts with `if: event.kind == 'status'` or `'message'`. A per-type split (two triggers) is
   described under `experimental.webhook_split`, for when WATI documents several subscriptions with different URLs.

## Unverifiable webhooks: flags are constant false

WATI documents no signature, secret or custom header for webhooks, so the kernel cannot check who sent a call. Following
the catalogue ruling, `delivered`, `read` and `failed` of `message_event` are the constant false; flows read `event_type`
(`sentMessageDELIVERED_v2`...) and `status_string` (Delivered, Read, Failed) plus `failed_code` and `failed_detail`
as raw values and must not treat them as proof. The real flag expressions are under `experimental.flags`.

## Needs from the kernel

- A webhook check WATI can satisfy: none exists today (needs a signature or secret header on the WATI side).
- A workspace-specific API host (dedicated accounts) outside the three standard hosts in `hosts:`.

## Sources

- https://docs.wati.io/llms.txt (index), https://docs.wati.io/reference/authentication
- https://docs.wati.io/reference/messagetemplate_sendtemplatemessages
- https://docs.wati.io/reference/sendsessionmessage
- https://docs.wati.io/reference/introduction-1 (webhooks), message-received, sent-message-is-delivered, send-message-is-read,
  template-message-failed, session-message-failed (all under https://docs.wati.io/reference/)
- https://docs.wati.io/reference/createwebhookendpointv2
