# Citcall

Missed-call OTP, SMS and SMS OTP over the Citcall HTTP API v3. Docs: https://docs.citcall.com

## Covers
- Actions: `send_miscall_otp` (answer carries `token`, the caller number the user's phone shows; the flow compares the user's typed last digits with it), `send_sms`, `send_sms_otp`. `message_ref` is also sent as `client_id` and comes back in the callback.
- Trigger `delivery_report`: one trigger for miscall and SMS reports (`kind` = miscall | sms).
- No verify-OTP or balance endpoint exists in the docs, so there are none here.

## Setup (owner)
1. Log in at portal.citcall.com and create an **API key** (sent as `Authorization: Apikey <key>`).
2. In dashboard.citcall.com whitelist the server IP and set the default callback URL to `/hooks/<org>/citcall/delivery_report`.
3. SMS needs an approved sender id (`sender_id`).

## Needs from the kernel
- Callback verification: Citcall documents no signature or secret, so `delivered` and `failed` are constant false (raw `result`, `description`, `call_status` are emitted). Real flags are in `experimental.flags` once the `result` values are confirmed against a real callback.

## Sources
https://docs.citcall.com (Authorization, API reference, Callback, Response Code)
