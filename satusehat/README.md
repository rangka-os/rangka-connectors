# SATUSEHAT (Kemenkes)

Kemenkes national health data exchange (FHIR R4). Status: Spec (synthetic fixtures in `fixtures/`; no account used).

## Covers

- No triggers: SATUSEHAT does not push events.
- Actions: `find_patient_by_nik`, `find_practitioner_by_nik` (return `ihs_number`, `found`, `total` only: no name, birth date or address),
  `create_encounter`, `create_observation` (vital signs: LOINC code, UCUM unit), `get_organization`, `get_location`.
- Hosts: staging `api-satusehat-stg.dto.kemkes.go.id`, production `api-satusehat.kemkes.go.id` (set by the environment).

## Setup (owner)

1. Register the clinic as a fasyankes in SATUSEHAT and create integration credentials in the developer portal. Staging first.
2. Fill `client_id`, `client_secret` and `organization_id` (the clinic's Organization IHS number).
3. Register the clinic's Locations (poli/ruang) in SATUSEHAT; `create_encounter` needs a `location_id`.
4. Flow order for a visit: `find_patient_by_nik` -> `find_practitioner_by_nik` -> `create_encounter` -> `create_observation`
   (one call per vital sign: heart rate LOINC 8867-4 `/min`, body temperature 8310-5 `Cel`).

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `api-satusehat-stg.dto.kemkes.go.id`; production uses `api-satusehat.kemkes.go.id`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Consent, UU PDP and the Kemenkes rules (read before going live)

This is patient health data, which UU No. 27 Tahun 2022 (UU PDP) treats as specific personal data. Plainly:

- **The clinic is the data controller.** Rangka and this connector only carry the clinic's calls. The clinic decides why and
  how data is sent, answers to the patient and to Kemenkes, and must have a lawful basis. Kemenkes requires facilities to
  send service data to SATUSEHAT under its health-data regulations (Permenkes on medical records and on health data
  integration); the clinic must follow the current text and its SATUSEHAT onboarding terms, which this repo does not restate.
- **Consent and notice.** Tell patients that their NIK is used to find their SATUSEHAT number and that visit data goes to
  Kemenkes. Take consent or record the legal basis before the first lookup. Look up a NIK only for a patient being served.
- **Minimum data.** Outputs carry ids only. Do not copy NIK or IHS numbers into logs, chat messages or analytics. Keep
  `client_secret` and tokens as secrets.
- **Access control.** Only staff who serve the patient should run these flows. Keep an audit of who sent what.
- **Rights and incidents.** Be ready to correct data on request and to report a data breach as UU PDP requires.
- Use staging with synthetic data only. Never test with real patient data.
- This note is not legal advice; have the clinic's counsel or DPO confirm the current rules.

## Token today: paste it, re-paste it

`auth.type` is `oauth2` but there is no `token_url`, and the kernel only refreshes with a `refresh_token` and an https
`token_url`. So: the owner gets a token (Postman or curl against the auth URL) and pastes it into `access_token`. It lasts about
an hour (assumed). When it expires the kernel cannot refresh it, deletes it and the connector shows `needs_auth` until a new
token is pasted. This is not usable for unattended production until the kernel supports the client-credentials grant.

## Needs from the kernel

- **client_credentials token** (`experimental.token`): `POST /oauth2/v1/accesstoken?grant_type=client_credentials`, form body
  `client_id` and `client_secret`, store `access_token`, refresh before `expires_in`. The 0.5 `oauth2` type refreshes with a
  refresh token only, and the validator refuses a secret in an action body, so there is no `get_token` action. Until then
  the owner pastes a token (see above). `expires_in`, the response field names and the refresh margin are assumed.

## Not verified against the docs

- The token URL and body come from the Kemenkes Postman module and KYC guide as quoted by search results, not from a page
  read in full; the `expires_in` and response field names are the commonly documented ones.
- Required elements of `POST Encounter` beyond those sent, `Practitioner?identifier=` (from a regional health office's
  sandbox guide), and the shape of error answers (OperationOutcome).
- Organization and Location are read by id only; search parameters were not on the pages read.
- Encounter updates (in-progress, finished) are not covered.

## Sources

- https://satusehat.kemkes.go.id/platform/docs/id/index.html
- https://dokumentasisatusehat-stg.dto.kemkes.go.id/ (resource pages: patient, encounter, organization; outpatient module pages)
- https://github.com/ivanwilliammd/SATUSEHAT-integration/wiki/Usage (base path `/fhir-r4/v1`, `Patient?identifier=system|value`)
- https://sehat.muhammadiyah.or.id/guide/docs/sandbox/practitioner-search-by-queries (Practitioner NIK query)
- https://p2.kemkes.go.id/wp-content/uploads/2025/12/Tim-IT-Faskes-V6.4-220525-Petunjuk-Teknis-Implementasi-KYC-di-Fasyankes.pdf (auth base URLs)
