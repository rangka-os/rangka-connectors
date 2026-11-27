# Vonage

SMS API, Verify v1 and balance. Docs: https://developer.vonage.com/en/api/sms

## Covers
- Status: `get_balance` (EUR), `send_sms`, `send_otp`, `check_otp` (Verify API v1, `request_id` ties them together) and the `delivery_receipt` trigger run. The three POST actions send form bodies (`request.encoding: form`) and **require the rangka-os release carrying contract 0083**. `delivered` and `failed` of the receipt stay constant false (see below).
- Trigger `delivery_receipt`: SMS delivery receipt (JSON POST).

## Setup (owner)
1. API Dashboard > Getting started: copy the **API key** and **API secret** (HTTP Basic).
2. Register `/hooks/<org>/vonage/delivery_receipt` under Settings > SMS settings > Delivery receipts (or per send via `callback`). Vonage retries until it gets 200 or 204.
3. In the same settings, set the delivery receipt method to **POST-JSON**. Look for the GET / POST / POST-JSON choice (the delivery-receipts guide read does not name the options, so confirm the labels in your dashboard). The kernel hook parses a JSON POST only; GET or form receipts emit nothing.

## Needs from the kernel
- Form request bodies: delivered by contract 0083 (`request.encoding: form`); nothing else is missing for the three actions.
- Receipt verification: SMS-API DLR signing is not confirmed either way. Vonage's signed-webhook guide (HS256 JWT in `Authorization`, key = the signature secret in the dashboard) lists Messages, Dispatch, Verify and Voice, not SMS, and the legacy SMS-API `sig` HMAC for DLRs is unconfirmed. The kernel would need JWT HS256 verification, or the legacy `sig` scheme if Vonage documents it for DLRs. Until then `delivered` and `failed` are constant false; raw `status` and `err_code` are emitted. Real expressions are in `experimental.flags`.
