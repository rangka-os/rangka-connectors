# TikTok Ads (Events API 2.0)

Requires the rangka-os release that carries contract 0087 (`sha256()` for the flow that hashes email and phone).

Covers: one action, `send_event`, reporting Purchase (formerly CompletePayment) or Lead (formerly SubmitForm) conversions
to `POST https://business-api.tiktok.com/open_api/v1.3/event/track/`.

## Setup
1. TikTok Events Manager: create a web event source, copy the Pixel code; generate a long-term Events API access token.
2. Paste the token and the pixel code. The token goes in the `Access-Token` header.
3. TikTok returns `code` other than 0 in the answer body on failure; check it in the flow.

## Personal data and hashing
No plain email or phone input: TikTok wants SHA-256 hashes. Pass `email_sha256` / `phone_sha256` already hashed (lowercase hex);
at least one of the two is required for TikTok to match the event. Never send unhashed email or phone to TikTok. `ttclid` is not hashed.

The flow does the hashing with the kernel's `sha256()` (contract 0087; lower-case hex, null for null or an empty text):

```yaml
input:
  email_sha256: "sha256(customer_email.trim().lowerAscii())"
  phone_sha256: "sha256(phone_e164)"   # the number already in E.164, e.g. +6281200000000
```
`sha256()` runs in the kernel only, not in a field a paired device computes.

## Lead Generation (instant forms)
Not implemented: no public API or webhook documentation for instant-form leads could be read (TikTok's developer portal
renders client-side; only Leads Manager download and partner connectors were found). Add it when the endpoint and its
signature are confirmed.

## Needs from the kernel
- Nothing for hashing: `sha256()` is a kernel function (contract 0087).

## Caveat
The portal pages were not readable here. The endpoint, `Access-Token` header, `event_source`/`event_source_id`, `data[]`,
`user.ttclid`, `user.email`, `event_id` and `test_event_code` come from partner guides. UNVERIFIED (marked inline in the
connector): `user.phone_number`, `data[].event`, `event_time`, `page.url`, `properties.currency`/`value` and the event
names Purchase/Lead (Rudderstack only). Check them against a live test event.

## Sources
- https://business-api.tiktok.com/portal/docs?id=1771101276978178
- https://business-api.tiktok.com/portal/docs?id=1771101303285761
- https://docs.tealium.com/server-side-connectors/tiktok-events-connector
- https://www.rudderstack.com/docs/destinations/streaming-destinations/tiktok-ads/cloud-mode/index.md

## Sample answer

`send_event` answers `{"code": 0, "message": "OK", "request_id": "contoh-1", "data": {}}` (synthetic); `code` other than 0 is
an error even with HTTP 200.
