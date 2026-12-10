# Flip for Business

Pays suppliers and staff from the business's Flip deposit to Indonesian bank accounts and e-wallets, one transfer per
payout line, and reports each line's outcome by callback, so a payroll or supplier batch closes itself (issue
rangka-connectors#23, part 2).

Status: community. Written from Flip's public docs (the OpenAPI the pages embed); no Flip account was used. Every
request, signature and callback is checked against a local mock (`flip/mock/flip_mock.py`, `tests/check_flip_mock.py`),
never against Flip.

## What it covers
- Action `bank_account_inquiry` (not signed): the holder's name and whether the account can receive money
  (`payable`), before the owner approves a line.
- Action `get_balance` (not signed): the deposit, before a batch goes out.
- Action `create_disbursement` (signed): one transfer; `payout_ref` input = the payout line's number, sent as
  Flip's `idempotency-key`. Never retried by the kernel (see Decisions).
- Trigger `disbursement_done` (webhook): Flip's DONE or CANCELLED callback, with `payout_ref` (Flip's id, as text),
  `external_id` (the line), `batch_ref`, `status`, `paid_out`, `failed`, `amount`, `fee`, `reason`, `bank_code`,
  `account_number`, `done_at`, `receipt`.

## Setup (owner)
1. Flip for Business dashboard > Manage API: copy the Secret Key and the Validation Token (one pair per environment).
2. Make an RSA 2048 key pair and email the public key to Flip as its signature page says
   (https://docs.flip.id/docs/money-transfer/signature/); paste the private key PEM into `private_key` (it only signs).
3. Set the Transaction callback URL to `https://<site>/hooks/<org>/flip/disbursement_done`.
4. The connector starts in the `sandbox` environment (`api-sandbox.flip.id`); switch to `production` (`bigflip.id`)
   with the production keys when the sandbox run is done.

## Decisions
- **Flip, not Xendit, for payouts.** Xendit's current Payouts API (v3) needs a recipient type, relationship, address,
  source of funds, purpose code and a routing type whose Indonesian values sit in an embedded table that is not
  readable from its docs; Xendit's batch payouts are a dashboard upload. Flip's Money Transfer API is a single call
  per transfer to any Indonesian bank or e-wallet with documented bank codes, a sandbox with dummy accounts, an
  idempotency key and a validation-token callback.
- **One transfer per line, idempotency-key = the line's number** (`PAY-2026-00012-3`: letters, digits, hyphens). A
  repeat of the key answers the first transfer and pays nothing more, so a flow may run again safely. A CANCELLED
  transfer frees its key (Flip's idempotent-request page): after the owner fixes the account, the same line goes out
  again as a new transfer with a new `payout_ref`, and its own callback closes the line.
- **No kernel retry on `create_disbursement`.** A 5xx or a timeout may still have made the transfer; the flow's next
  job sends the same key, which Flip answers with the first transfer.
- **`batch_ref`** is the key up to its last hyphen: every event of `PAY-2026-00012-1..n` says `PAY-2026-00012`, so a
  flow finds the batch without a lookup table. A key without a hyphen (a single supplier payment) has `batch_ref` null.
- **The callback is the outcome.** Flip sends DONE and CANCELLED once each (retried 5 times, 2 minutes apart, and
  resendable from the dashboard). `paid_out` only for DONE, `failed` only for CANCELLED (amount and fee are back in the
  deposit). The token check (`body: form`, `verify.field: token`, `equals: validation_token`, contract 0086) is what
  Flip offers to authenticate it.
- **Reading `data` as text.** The callback's `data` is the transaction as a JSON string and the expression dialect has
  no JSON decoder, so each emitted value is the text after `"<key>":` up to the next `,` or `}` (spaces and `\/`
  handled). Only keys whose values hold no comma or quote are emitted; `remark` and `recipient_name` are left out.
- **`amount_text`.** Flip signs every value as a string, so the body sends the amount as text, filled from `amount`
  (input default `string(int(input.amount))`). A flow sets `amount` only.
- **No `payout_ref` from `create_disbursement`.** Flip's id is a 19-digit JSON number in that answer and the kernel
  reads answer numbers as 64-bit floats (1234567890123456789 becomes 1234567890123456800). The line's own number is
  the key until the callback brings the id as text.

## Flow (rangka-apps, not in this repo)
Approval comes before money: a payout batch is submitted, the owner approves it, then each line is sent.

```yaml
# payout_batch submitted -> owner approves -> one transfer per line
on: payout_batch.submitted
steps:
  - approve: {role: owner, message: "'Kirim ' + string(doc.line_count) + ' transfer, total Rp' + string(doc.total)"}
    as: ok
  - {find_all: payout_line, where: "batch == doc.name && status == 'approved'", as: lines}
  - for_each: lines
    as: l
    do:
      - call: flip.create_disbursement
        with: {payout_ref: l.name, account_number: l.account_number, bank_code: l.bank_code, amount: l.amount, remark: l.remark}
      - {update: l, set: {status: "'sent'"}}
---
# a callback closes its line; the last line closes the batch
on: flip.disbursement_done
idempotency: event.payout_ref + ':' + event.status
steps:
  - {find: payout_line, where: "name == event.external_id", as: l}
  - update: l
    if: l != null
    set: {status: "event.paid_out ? 'paid' : 'failed'", gateway_ref: event.payout_ref, fee: event.fee, failure_reason: event.reason}
  - {find_all: payout_line, where: "batch == event.batch_ref && status != 'paid' && status != 'failed'", as: open}
  - {find: payout_batch, where: "name == event.batch_ref", as: b}
  - update: b
    if: b != null && size(open) == 0
    set: {status: "'reconciled'"}
```

## Needs from the kernel
- **Signed GETs**: an `auth.sign` placeholder for "the query parameters as compact JSON" (`{"id":"..."}`, `{}`
  without any) so `GET /v3/get-disbursement` and `GET /v3/disbursement` can be signed. Until then a missed callback is
  resent from Flip's dashboard; the check shows the request the kernel would send is refused.
- **A JSON decoder in the expression dialect** (`json_decode(data)`), so emit reads the callback by path instead of
  by text.
- **Exact large integers** in answers (decode with `json.Number`), so `create_disbursement` can return Flip's id.

## Open questions (confirm in Flip's sandbox)
- That Flip's callback `data` is compact `json_encode` output with string `id` and `amount`, as its OpenAPI says (the
  text reading also accepts spaced JSON and numbers).
- That bank account inquiry and balance answer without `X-Signature` once signing is on (they are not on Flip's list).

## Sources
- https://docs.flip.id/docs/api/flip-for-business-api-documentation/ (base URLs)
- https://docs.flip.id/docs/api/create-disbursement/, /docs/api/get-disbursement/, /docs/api/account-inquiry/,
  /docs/api/get-balance/ (the embedded OpenAPI), read 10 Dec 2026
- https://docs.flip.id/docs/money-transfer/signature/, /docs/handling-notification/, /docs/idempotent-request/,
  /docs/money-transfer/destination-bank/, /docs/money-transfer/list-dummy-acc/
- rangka-os contracts 0077, 0079, 0086, 0087.
