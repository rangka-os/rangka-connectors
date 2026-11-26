# gopay (research note)

## Status
No `connector.rk`. GoPay is already charged through `midtrans/` (action `charge_gopay`, status through `get_status`, notifications through the `payment_notified` trigger, `channel` = `gopay`). Use that connector.

## What exists
A web search for a Gojek or GoPay Indonesia direct merchant API with public developer docs found none. The results were the unrelated Czech GoPay gateway (doc.gopay.com), and Adyen and Airwallex pages. In Indonesia GoPay is offered to merchants through Midtrans (Midtrans belongs to the same group), Xendit, DOKU and other gateways.

## How to get access
Enable GoPay in the Midtrans dashboard (Settings > Payment channels), then use `midtrans/`. Anything beyond that (GoPay merchant account, GoPay tokenization) is signed with GoPay or Midtrans, not published openly.

## What the connector would do
Nothing on its own: duplicating `charge_gopay` would give two paths to the same money. Revisit only if GoPay publishes direct merchant docs.

## Sources
- `midtrans/connector.rk` (`charge_gopay`); https://docs.midtrans.com/
