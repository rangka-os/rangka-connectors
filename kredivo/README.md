# Kredivo

Kredivo pay-later and instalments (30 days, 3 to 24 months): `create_checkout` makes the payment page, Kredivo pushes
a notification, `update_status` confirms it, `get_status` checks an order when no push arrived, `cancel_transaction` is
Kredivo's refund (full, or partial with an amount).

The trigger `payment_notified` confirms every push with Kredivo's `v2/update` call before any flow runs, because the
push's `signature_key` is opaque and `update` is Kredivo's own way to verify it. `paid` is true only when that answer
says settlement with fraud status accept. `refunded` is true when the status is `cancel` (a merchant cancellation, see
the header of `connector.rk`: Kredivo says `cancel` also for a page cancelled before payment).

## Owner setup

1. Email Kredivo merchant operations (merchops@finaccel.co) for a sandbox server key, then, before go-live, for the
   live key and the live endpoint.
2. Put the key in `server_key` and `staging.kredivo.com` (test) or the live host in `api_host`. Add the live host to
   `hosts:` in `connector.rk` (only the staging host is public).
3. Push address, also sent as `push_url` of every `create_checkout`:
   `https://<your host>/hooks/<org>/kredivo/payment_notified`.
4. `amount` must equal the sum of `items`; fees and discounts are items with the ids `shippingfee`, `adminfee`,
   `taxfee`, `discount`, `additionalfee`, `insurancefee`, `mixpayment`.
5. A flow that records money starts with `if: event.paid` and holds `gateway_ref` in `gateway_ref_claim`.

## Needs from the kernel

- Secret in a request body: Kredivo wants `server_key` in the JSON body of `checkout_url`, `transaction/status` and
  `cancel_transaction`. The validator refuses a secret in a body (`secret_misplaced`) and `allow_secret_in` only knows
  the query string. `experimental.body_secret` in `connector.rk` says what the kernel must add; until then those three
  actions are sent without the key and Kredivo answers an error. `update_status`, and so the trigger, needs no key.
- Acknowledgement body: Kredivo expects `{"status": "OK", "message": "..."}` in reply to a push. The kernel answers
  plain text today (`internal/api/hooks.go`). Confirm with Kredivo whether a bare 200 is enough.
- Open question: the example push carries `signature_key` percent-encoded (`%2F`, `%3D`); `update` is sent it in the
  query string. If the kernel encodes the query value again, Kredivo will see `%252F` and answer an error: then the
  value must be sent as received.

## Sources

- https://doc.kredivo.com/ (Merchant API: Checkout, Confirm Transaction, Additional APIs; read 26 Nov 2026)
