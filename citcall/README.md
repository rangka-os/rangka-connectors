# Citcall

Missed-call OTP, SMS and SMS OTP over the Citcall HTTP API v3. Docs: https://docs.citcall.com

## Covers
- Actions: `send_miscall_otp` (answer carries `token`, the caller number the user's phone shows; the flow compares the user's typed last digits with it), `send_sms`, `send_sms_otp`. `message_ref` is also sent as `client_id` and comes back in the callback.
- `notify_sms`: the same SMS call shaped for the kernel's `notify` channel `sms` (rangka-os contract 0136 §4). It takes
  exactly what the kernel fills for an `sms` step (`to`, `text` and the message id in `message_ref`) and sends from the
  approved sender id in the keys (`sender_id`). In `system.rk`:
  ```yaml
  notify:
    sms: {call: citcall.notify_sms, ref: message_ref}
  ```
  The kernel's message id is the same for the same step and number, so a rerun of the step sends once (the action's
  idempotency is `input.message_ref`); it is also Citcall's `client_id` and comes back in the delivery report.
- Trigger `delivery_report`: one trigger for miscall and SMS reports (`kind` = miscall | sms).
- No verify-OTP or balance endpoint exists in the docs, so there are none here.

## Setup (owner)
1. Log in at portal.citcall.com and create an **API key** (sent as `Authorization: Apikey <key>`).
2. In dashboard.citcall.com whitelist the server IP and set the default callback URL to `/hooks/<org>/citcall/delivery_report`.
3. SMS needs an approved sender id: `send_sms` takes it per message, `notify_sms` reads it from the key field `sender_id`.

## Needs from the kernel
- Callback verification: Citcall documents no signature or secret, so `delivered` and `failed` are constant false (raw `result`, `description`, `call_status` are emitted). Real flags are in `experimental.flags` once the `result` values are confirmed against a real callback.

## Mock

`citcall/mock/citcall_mock.py serve` (dummy key from `CITCALL_MOCK_API_KEY`, 127.0.0.1 only) answers `/v3/sms`,
`/v3/smsotp` and `/v3/motp` as the docs describe (`Apikey` header; `rc` 96, 98, 42, 44, 14 refusals with HTTP 200; 450
per SMS part), keeps every message, and posts delivery reports to the callback URL (`/simulate/deliver/<trxid>`).
`tests/check_citcall_mock.py` builds every request from `connector.rk` and checks the answers, the refusals and the
reports. With `RANGKA_BIN` and `RANGKA_OS` set it also runs a real kernel: a throwaway site with
`notify.sms.call: citcall.notify_sms` and a flow whose `sms` step fires on a record update; the kernel's call to
`citcall.pub` goes through a local HTTPS proxy (a throwaway CA in `SSL_CERT_FILE`, `HTTPS_PROXY`) to the mock, which
checks the key, the number, the sender id, the text and the kernel's message id; the same step again sends nothing.

## Sources
https://docs.citcall.com (Authorization, API reference, Callback, Response Code)
