# Vonage

SMS API, Verify v1 and balance. Docs: https://developer.vonage.com/en/api/sms

## Covers
- Actions: `send_sms`, `get_balance` (EUR), `send_otp` and `check_otp` (Verify API v1, `request_id` ties them together).
- Trigger `delivery_receipt`: SMS delivery receipt (JSON POST).

## Setup (owner)
1. API Dashboard > Getting started: copy the **API key** and **API secret** (HTTP Basic).
2. Register `/hooks/<org>/vonage/delivery_receipt` under Settings > SMS settings > Delivery receipts (or per send via `callback`). Vonage retries until it gets 200 or 204.
3. In the same settings, set the delivery receipt method to **POST-JSON**. Look for the GET / POST / POST-JSON choice (the delivery-receipts guide read does not name the options, so confirm the labels in your dashboard). The kernel hook parses a JSON POST only; GET or form receipts emit nothing.

## Needs from the kernel
- Receipt verification: SMS-API DLR signing is not confirmed either way. Vonage's signed-webhook guide (HS256 JWT in `Authorization`, key = the signature secret in the dashboard) lists Messages, Dispatch, Verify and Voice, not SMS, and the legacy SMS-API `sig` HMAC for DLRs is unconfirmed. The kernel would need JWT HS256 verification, or the legacy `sig` scheme if Vonage documents it for DLRs. Until then `delivered` and `failed` are constant false; raw `status` and `err_code` are emitted. Real expressions are in `experimental.flags`.

## Open points
- Verify v2 (JWT application auth) is not covered. Verify v1 is documented without a deprecation notice.
- The receipt method options (GET, POST, POST-JSON) are not named in the docs pages read; the owner must pick POST-JSON (Setup step 3).
- `msisdn` and `to` in the receipt are emitted raw, without claiming which is the sender.

## Sources
https://developer.vonage.com/en/api/sms, https://developer.vonage.com/en/messaging/sms/guides/delivery-receipts, https://developer.vonage.com/en/api/account, https://developer.vonage.com/en/api/verify
