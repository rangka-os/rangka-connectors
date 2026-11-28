# BPJS Kesehatan (VClaim)

Requires the rangka-os release that carries contracts 0077 and 0087 (request signing with `{request.epoch}`).

Membership eligibility and referral lookups through the BPJS Kesehatan VClaim web service. Status: Spec, partly
unverified (synthetic fixtures; no account used).

## Research note on sources

The official documentation is the Trust Mark catalogue (`dvlp.bpjs-kesehatan.go.id:8888/trust-mark/`), which needs a login
issued to registered facilities and vendors. It could not be read. The paths, header names, signature and decryption below
come from open-source bridging libraries that implement it and from two articles; confirm each against the catalogue.

## Source conflict: base path

The VClaim path prefix differs between sources: the `bridging-bpjs` library uses `/vclaim-rest/`, the medminutes.io article
names `/vclaim-rest-v2.0/`. The library is a small community package, not official, and neither source is the catalogue.
The spec uses `vclaim-rest` as the default of the setting `base_path` because the library is the only source showing full
request code, and the owner can set `vclaim-rest-v2.0` (or whatever the catalogue gives) without a spec change. The
development host `apijkn-dev.bpjs-kesehatan.go.id` is also unconfirmed (from a search summary).

## Covers

- No triggers (BPJS does not push).
- Actions: `vclaim_peserta_by_noka`, `vclaim_peserta_by_nik`, `vclaim_rujukan_by_nomor`. Each outputs `code`, `message`
  (metaData), `has_encrypted` and `encrypted` (the answer's `response` field: the encrypted text).
- Hosts: `apijkn.bpjs-kesehatan.go.id` (production), `apijkn-dev.bpjs-kesehatan.go.id` (development), set by the environment.

## Setup (owner)

1. Apply to BPJS Kesehatan for bridging; you receive `cons_id`, `secret_key` (consumer secret) and a `user_key` per service.
2. Fill the fields, and, if the catalogue says so, `base_path`.
3. Look up a participant only for a patient being served, with their consent (see below).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `apijkn-dev.bpjs-kesehatan.go.id`; production uses `apijkn.bpjs-kesehatan.go.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Personal data

Card numbers and NIK identify a patient and BPJS membership data is health-related personal data under UU PDP (UU 27/2022).
The facility is the data controller: tell patients, take consent or record the legal basis, restrict access to the staff
serving the patient, and never log NIK or card numbers. Not legal advice.

## Needs from the kernel

- Nothing for the per-request signature: `auth.sign` (contract 0087) sends `X-Timestamp` (epoch seconds) and `X-Signature` =
  base64(HMAC-SHA256(key = consumer secret, data = `cons_id&timestamp`)). UNVERIFIED against the Trust Mark catalogue (login
  required): two community sources agree (the bridging library and the medminutes.io blog). A clock difference of a few
  minutes makes BPJS reject the request.
- **Response decryption** (`experimental.decrypt`): `response` is AES-256-CBC (key = SHA-256 of `cons_id + secret +
  timestamp`, IV = first 16 bytes of that key) then LZ-String `decompressFromEncodedURIComponent`, giving JSON. Until the
  kernel can, flows only see `code` and `message`. The key material includes the request epoch (`cons_id + secret + timestamp`), which the kernel picks per call and flows cannot read, so even once a `decrypt` exists it must run kernel-side on the answer with that call's epoch.
- **PCare** (`experimental.pcare`): service `pcare-rest`, plus `X-Authorization: Basic base64(username:password:kdAplikasi)`,
  which a header template cannot build. PCare actions are not written until this exists.

## Sources

- https://dvlp.bpjs-kesehatan.go.id:8888/trust-mark/portal.html (login required, not read)
- https://github.com/indravscode/bridging-bpjs (BpjsService.php: headers, signature; PcareService.php: key, AES, LZ-String; VClaim/Peserta.php and Rujukan.php: paths)
- https://medminutes.io/blog/vclaim-bpjs-error-solusi-lengkap/ and https://medminutes.io/blog/cara-integrasi-vclaim-bpjs-simrs-rumah-sakit/ (general flow, clock tolerance claims differ: 2 vs 5 minutes, unconfirmed)
