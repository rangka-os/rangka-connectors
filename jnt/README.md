# J&T Express Indonesia: research note

## Status

Research note, no `connector.rk`. The portal documents field names publicly, but every endpoint URL is "shown on the dashboard after login" (a per-client value), so the host and paths cannot be written without guessing. Fields below are what the public page says; the order and cancel signature is not expressible in schema 0.5 (see Needs from the kernel).

## What was read

https://developer.jet.co.id/documentation, about 600k characters, mostly embedded images. Read in parts: characters 0-100000 (overview, flow, Order API intro), 100000-200000 (Order request), 200000-300000 (Tracking request), 300000-400000 (Tracking response, Tariff Check), 400000-500000 (Cancel Order), 500000-600000 (only base64 image data, nothing readable). Not read: the last 2457 characters. No push/webhook/callback section was found in anything read. The Order API response field that carries the waybill was not found in the readable text (only the price API response `is_success`, `message`, `content` was seen), so it is an open point.

## What exists

Flow: cooperation agreement, test integration, district/city mapping by J&T, production. Test and production credentials and endpoints come from the client dashboard.

- **Order** (POST `application/x-www-form-urlencoded`): body `data_param` (JSON) and `data_sign`. `data_param`: username, api_key, orderid, shipper_name, shipper_contact, shipper_phone, shipper_addr, origin_code, receiver_name, receiver_phone, receiver_addr, receiver_zip, destination_code, receiver_area, qty, weight, goodsdesc, servicetype, insurance, orderdate, item_name, cod, sendstarttime, sendendtime, expresstype, goodsvalue. J&T returns the waybill.
- **Tracking** (POST, Basic authorization, raw text body; the Basic credentials are not explained in the text): fields `awb` (AWB number) and `eccompanyid` (from the dashboard). Answer: `error_id`, `error_message`, `awb`, `orderid`, `detail` (shipped_date, services_code, services_type, actual_amount, weight, qty, itemname, detail_cost {shipping_cost, add_cost, insurance_cost, cod, return_cost}, sender {name, addr, city}, receiver {name, addr, zipcode, city}, driver {name}, delivDriver {name, phone}) and `history` (date_time, city_name, status, status_code, storeName, nextSiteName, note, receiver, driverName, driverPhone, presenter). Errors: `error_id` "404" with "Invalid AWB number" or "Authorization failed". The status values are not listed.
- **Tariff check** (POST form): `data` and `sign`. `data`: weight (double), sendSiteCode, destAreaCode (both upper case, case-sensitive), cusName, productType ("EZ"). `sign = base64(md5(data + key))`.
- **Cancel order** (POST form): `data_param` {"detail":[{username, api_key, orderid (max 20), remark (max 30, reason)}]} and `data_sign`.
- Signature everywhere except tracking: `base64_encode(md5($data_param . $key))`.

## How to get access

Sign the cooperation agreement with J&T, then read the endpoints and keys in the portal dashboard. Without a contract: `biteship/` (courier code `jnt`).

## What the connector would do

`get_rates` (tariff), `create_order` (idempotent on `orderid`), `cancel_order`, `get_tracking`, and a status trigger only if J&T offers a push (none documented).

## Needs from the kernel (if built)

Checked against `rangka-os/schema/0.5/connector.json`: `auth.sign.alg` is one of hmac-sha256, sha256, hmac-sha1, sha1, hmac-sha512, sha512 (no MD5), and the signature goes in a header (`sign.header`), not in a form field. J&T needs base64(md5(body JSON + key)) as the form field `data_param`/`data_sign` or `data`/`sign`. Not expressible: it would go under `experimental:`. Tracking (Basic authorization, no signature) is expressible once the host is known. The per-client host is also a kernel gap (owner-declared host, see `anteraja/`).

## Sources

- https://developer.jet.co.id/documentation
- https://biteship.com/en/produk/api/jnt
