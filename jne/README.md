# JNE: research note

## Status

Research note, no `connector.rk`. JNE's own shipping API is not publicly documented, so no endpoint is written here.

## What exists

- JNE issues API credentials to partners after a business agreement, with separate sandbox and production sets (AfterShip's guide). The official WooCommerce plugin "JNE Shipping" sends requests to `shipping.jne.co.id` (per the plugin page, not confirmed against JNE documentation) and asks the owner for JNE API credentials. No public developer portal with tariff, cnote, tracking or cancel specs was found.
- Credentials (username, API key, client id, separate sandbox and production) are issued by a JNE sales representative after a business agreement.
- Third parties (AfterShip, ClickPost, Unicommerce) integrate it only under their own JNE contract.

## How to get access

Direct: contact the JNE sales or e-commerce partnership team for the API specification and sandbox credentials. Without a contract: use `biteship/` (courier code `jne`), which already covers rates, order, cancel, tracking and status webhooks.

## What the connector would do

`get_rates` (tariff), `create_order` (generate a cnote, idempotent on the Rangka reference), `cancel_order`, `get_tracking`, and a status trigger with `shipment_ref`, `waybill` and flags `delivered`, `failed`, `on_the_way`, if JNE offers a push.

## Sources

- https://wordpress.org/plugins/jne-shipping-official/
- https://support.aftership.com/en/shipping/article/get-credentials-to-access-jne-shipping-api-16vxst9
- https://biteship.com/en/produk/api/jne
