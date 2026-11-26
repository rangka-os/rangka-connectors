> **Peringatan / Warning.** Gateway ini TIDAK RESMI: bukan produk Meta, dan WhatsApp dapat memblokir nomor yang dipakai. Untuk pesan penting bisnis pakai konektor resmi `whatsapp_business` atau `rangka_whatsapp`. Jangan kirim pesan massal ke orang yang belum setuju menerimanya.
> This gateway is UNOFFICIAL: it is not a Meta product and WhatsApp can ban the number it uses. For business-critical messages use the official `whatsapp_business` or `rangka_whatsapp` connectors. Never send bulk messages to people who did not opt in.

# woowa: research note

## Status

**Research note, no `connector.rk`.** No public API reference with endpoints, auth and payloads could be read for Woowa, so nothing is specified.

## What exists

Woowa (woo-wa.com, Indonesia) sells several unofficial WhatsApp products: Woowa Eco, Woowandroid and Woowa CRM (the Google Form add-on
guide names three different credentials for them: a Key for Eco, a CS ID for Woowandroid, a Device ID or Device Key for CRM). The site's
menu has an "API Doc" entry pointing to http://api.woo-wa.com/. Fetched on 26 Nov 2026, that page is an empty API-collection viewer: its only
embedded Postman collection is an example webhook request (`POST {{base_url}}/webhook` with `key`, `action` set/get/unset and `url`) under another
vendor's collection name and a placeholder base URL, so it cannot be cited as Woowa's contract. Integration guides (Zapier, Google Forms,
WooCommerce) show that Eco has a "Set Webhook" button per licence and that its webhook posts incoming messages as JSON, but give no payloads.
Sending, device status and message status endpoints are not documented anywhere public that was found.

## How to get access

Register at https://app.woo-wa.com (Eco licences; the dashboard v2 is at go.woo-wa.com), connect a number, and ask Woowa support for the API
documentation of the product in use. The Key (Eco) is shown in the dashboard.

## What the connector would do

Category `messaging`, icon `whatsapp-line`, `experimental.risk.level: unofficial`: send text, send media, an inbound message webhook (one
trigger, no documented signature, so no delivered/read/failed flags under rule 11), device status, and a conservative `limits.rate` of about 6
messages a minute. Add it once Woowa publishes (or support supplies) the reference, with the endpoints and payloads quoted from it.

## Sources

- https://woo-wa.com/ and https://woo-wa.com/integrasi-produk/zapier/ (webhook set-up steps)
- http://api.woo-wa.com/ ("API Doc" link of the site; no usable reference)
- Woowa Google Form add-on guide (credentials per product): https://docs.google.com/document/d/1f8PG_xbnIF2unwzKHKvNUaRukbL_PXJmBV26VFYBHsw
