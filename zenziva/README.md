# Zenziva

Console API of Zenziva (Indonesia). Docs: https://www.zenziva.id/dokumentasi/

## Covers
- Active: `get_balance` (GET, userkey/passkey in the query: validator warning accepted), trigger `wa_status` (WhatsApp delivery status).
- Written out but NOT active (see "Needs from the kernel"): `send_sms` (masking), `send_otp` (priority lane), `send_voice` (text to voice). They sit under `experimental.actions_needing_body_secret` in `connector.rk`.

## Setup (owner)
1. In the Zenziva dashboard open Setting API and copy the **userkey** and **passkey**.
2. Enter the account's console host (the `{CONSOLE_BASEURL}` of your docs page, without `https://`) as `console_host`.
3. Webhook URL to register in the console for WhatsApp status: `/hooks/<org>/zenziva/wa_status`.

## Needs from the kernel
- `allow_secret_in: [body]`: the docs put userkey and passkey in the JSON body of the three POSTs and the 0.5 kernel refuses secrets in a body.
- An owner-declared host: `{CONSOLE_BASEURL}` is per account, so no `hosts:` is declared (same gap as `anteraja`).
- Callback verification: Zenziva documents no signature or secret, so `delivered` and `failed` are constant false; raw `status` is emitted.

## Open points
- The docs describe no delivery report for SMS, OTP or voice; only WhatsApp has a status callback.
- Success values other than `status: "1"` are not documented.
- The WhatsApp Unified API (`POST {WABA_BASEURL}/api/messages/v1/send`, `X-API-Key`) and the legacy WABA API use another host and auth; not covered.

## Sources
https://www.zenziva.id/dokumentasi/
