# Verihubs (e-KYC)

Identity checks through Verihubs: NIK, name and birth date against the authoritative partner, face against the KTP photo,
and liveness. Every call answers at once and the public docs show no callback, so there is no trigger and no webhook URL.

## Covers
- `verify_nik` (flag `verified`: NIK, name and birth date all matched; individual `*_match` fields too).
- `compare_faces` (`verified` is Verihubs's `similarity_status` at the chosen threshold: basic, moderate, high).
- `check_liveness` (`verified`: the face is live, not a spoof).

## Setup for the owner
1. Client Dashboard Verihubs > Application: create an application, copy the App-ID and API-Key. A Sandbox App-ID returns
   dummy all-true answers for `verify_nik`: use it to build flows, switch to the production pair for real checks.
   Face calls need a production App-ID even in Testing mode (which has a quota, then 403).
2. Put both in the connector's auth fields. `reference_id` must be unique per check: use the application number.

## UU PDP
A NIK, a name, a birth date and face images are personal data, and face images are biometric (specific) data under UU
27/2022. Ask explicit consent before the check, use it for that purpose only, send only the fields needed, do not keep
the NIK or images in flow data or logs (the outputs here carry results and references only), and sign a processing
agreement with Verihubs.

## Needs from the kernel
Nothing. Verihubs's signed SDK "verify result" is not covered: its page was not readable, so no endpoint is guessed.

## Sources
- https://docs.verihubs.com/docs/id-verification-request-response
- https://docs.verihubs.com/docs/compare
- https://docs.verihubs.com/docs/liveness
