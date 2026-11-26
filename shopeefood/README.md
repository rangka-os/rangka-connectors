# ShopeeFood (research note)

## Status

No connector. ShopeeFood has no public developer documentation that this task could find, so no `connector.rk`
exists and nothing here is guessed. Not to be confused with `shopee/` (Shopee Open Platform, marketplace orders): its
API (open.shopee.com) covers Shopee marketplace shops, not ShopeeFood outlets, and its docs do not mention food orders.

## What exists

- Merchants run ShopeeFood in the Shopee Partner app (registration and order handling are done there; Shopee's help centre
  pages describe only that, with no API).
- Searches of Shopee's developer site, Shopee help centre and POS vendors found no ShopeeFood order, menu or webhook
  reference. The only integrations seen are built by POS vendors: Klikit describes "give us your ShopeeFood merchant
  credentials, our team sets up the API connection in about 24 hours" and, for Malaysia, direct API access "with select POS
  systems" at an enterprise tier. That is a vendor claim, not a ShopeeFood statement.

## How to get access

1. Ask ShopeeFood's partner or business team (through your account manager, or the Shopee Partner app support) whether
   your business can be a POS integration partner, and for the partner API document under NDA.
2. Or route through a POS vendor that already holds the integration (the partner route), and read orders from that
   vendor's own API.

## What the connector would do

Same shape as `grabfood` and `gofood`: a webhook or poll trigger emitting `order_ref`, `sold`, `cancelled`, `completed` and
the lines (SKU, quantity, note); `accept_order`, `reject_order`, `mark_order_ready`; item stock; store open/close.
Orders map to a draft `pos_sale` (`order_type` online, `send_kitchen` checked) and its kitchen ticket as in
`../grabfood/README.md` "Mapping to the cashier". Money in whole rupiah; the platform commission booked at
settlement, never at the order.

## Sources

- https://klikit.io/en/learn/shopeefood-integration-indonesia (POS vendor route)
- https://klikit.io/en/integrations/shopee-food
- https://help.shopee.com.my/1/article/103654-%5BShopeeFood-Merchant%5D-How-do-I-operate-ShopeeFood-Business-on-Shopee-Partner-App
- https://open.shopee.com (Shopee Open Platform: marketplace shops only)
