# gadjian: Gadjian (HRIS and payroll)

Status: **Spec**, no Gadjian account used, synthetic fixtures shaped like the Postman sample answers. Needs an app registered with
Gadjian first (below). Open questions: the API host `api.gadjian.com` is not named in any Gadjian document (it answers like the API; confirm with
Gadjian), and whether Gadjian accepts the kernel's form-encoded token refresh (see Auth).

## What exists

Gadjian publishes "Gadjian Open API v2" as a public Postman collection:
https://documenter.getpostman.com/view/283570/S17uv7xa (JSON: https://documenter.gw.postman.com/api/collections/283570/S17uv7xa,
read 27 Nov 2026). It uses OAuth 2.0 (`POST /oauth/token`), a JSON envelope `{status, code, data}`, and codes 401 (token missing
or expired), 402 (Gadjian subscription expired), 403 (scope missing). An earlier version of this folder said no public API
documentation existed; that was wrong.

The collection writes `{{base_url}}` and never gives its value. This connector uses `https://api.gadjian.com` (it answers 401 JSON on
`/me` and `/oauth/token` without credentials). No document names that host: confirm it when you register the app.

## What it covers

| | Name | Gadjian API |
| --- | --- | --- |
| Action | `list_employees {jobtitle, division, department, search, scopes}` | `GET /v2/employees` |
| Action | `propose_employee_update {idk, fields, change_ref}` | `PUT /v2/employees/{idk}`: only **proposes** a change; a Gadjian admin must approve it in the admin portal |
| Action | `list_payrolls {idk}` | `GET /v2/employees/{idk}/payrolls` |
| Action | `get_payroll {idk, id_payroll}` | `GET /v2/employees/{idk}/payrolls/{id_payroll}`: income and deduction components, summary |
| Action | `add_income`, `update_income`, `delete_income` | `POST/PUT/DELETE .../payrolls/{id}/income[/{id_income}]` |
| Action | `add_deduction`, `update_deduction`, `delete_deduction` | `POST/PUT/DELETE .../payrolls/{id}/deduction[/{id_deduction}]` |
| Action | `list_attendances {idk}`, `get_attendance {idk, date}`, `set_attendance {idk, date, clock_in, clock_out, overtime_in, overtime_out}` | `GET .../attendances`, `GET/PUT .../attendances/{date}` |
| Trigger | none | the collection documents no webhook, no change cursor and no paging on the employee list |

Only what the collection documents is specified. Notes:
- Field names are Indonesian (`idk` employee key, `id_karyawan` employee number, `nama`, `jobtitle`). `list_employees` renames them to
  `idk`, `employee_no`, `name`, `join_date`, `phone`, `email`, `job_title`, `division`. The list has no resigned flag.
- `list_payrolls` gives `thp_raw`, the take-home pay as the vendor's text of whole rupiah; `get_payroll` gives numbers in whole rupiah
  (`total_income`, `total_deduction`, `take_home_pay`, `total_tax`) plus `income[]` and `deduction[]` lists. Income `type` values from the
  collection: `tetap`, `thr`, `output`, `lembur`, `kehadiran`, `other`, `manual`, `cuti`; the sample also has a `pph21` row without an id.
  Deductions use `tipe` and `nama` in the sample; the output normalises them to `type` and `name`. `payment_status` is the vendor's text
  ("Belum Final" in the sample): no list of values is given, so nothing here treats a slip as final or paid.
- Components can be changed only on slips and types the collection allows: add income and deduction of type `other`, update income
  types `other`, `manual`, `attendance`, `output`, update deduction types `other`, `manual`, delete only type `other`. Writes are keyed in
  Rangka by `change_ref` (Gadjian documents no idempotency) and retried on 429 only; the two deletes key on the component id.
- The attendance endpoints have no documented query parameters or answer body, so they pass the whole answer on and nothing is mapped or
  fixtured. The attendance answer is therefore **unspecified**: read a real answer on an account before building a flow on it.
- Not specified: `GET /me` (carries KTP, address, bank account), `GET /v2/employees/auto_suggest`, the document upload
  `PUT /v2/employees/{idk}/file` (cv, transkrip, ktp, other) and `PUT .../profile_picture`.

## Mapping to rangka-apps

| Gadjian | Rangka |
| --- | --- |
| employee `nama`, `no_hp`, `id_karyawan`, `jobtitle`, `email` | `worker.worker_name`, `phone`, `employee_no`, `role_title` (workforce); `email` links the `users.user` |
| payroll slip `id_slip`, `start_period`, `end_period`, `thp_raw` | a reference next to `payslip` (period and take-home pay for comparison); not copied over a `payroll_run` computed in Rangka |
| `get_payroll` `income[]` / `deduction[]` / `payroll_summary` | the accounting journal for `payroll_run` / `payroll_close` (whole rupiah; totals) and a check against a Rangka `payroll_run`; compare in a flow, do not overwrite |
| attendance `clock_in`, `clock_out`, `overtime_*` (the `set_attendance` body names) | `staff_attendance.clock_in`, `clock_out`, `overtime_hours` (attendance). `staff_attendance.employee` links `users.user` (through `worker.employee_no` then `worker.employee`), `source` accepts only `phone` and `manual`, so an import has to be a held `manual` log: a rangka-apps gap, no import source (same as `talenta/`) |

Gadjian's per-person payroll detail gives `nik`, bank and BPJS data only through `PUT`/`GET /me`, which this connector does not
expose, so `payroll_profile.nik`, `npwp`, `bank_*` and `bpjs_*` have no source here.

## Personal data (UU PDP)

Gadjian holds personal data of employees. Law 27/2022 on Personal Data Protection (UU PDP) makes the company the data controller:
it needs a lawful basis for copying the data (employment contract and payroll duties), must keep to that purpose, collect no more than
needed, secure it, and delete it when the purpose ends.

| Data | Where Gadjian returns it | This connector |
| --- | --- | --- |
| KTP number (`tipe_identitas`, `nomor_identitas`), birth place and date, address (`alamat_rumah`), religion, blood type, marital status, education, emergency contact | `GET /me`, the `PUT /v2/employees/{idk}` answer | **not exposed**: `/me` is not an action; `propose_employee_update` keeps only `proposal_id`, `idk`, `approval_status`, `submitted_at` |
| birth date (`tgl_lahir`), photo URL | `GET /v2/employees` | **dropped** from `list_employees` |
| bank account (`no_rek`, holder name, bank), NPWP (`no_npwp`), BPJS numbers (`no_bpjs_kes`, `no_bpjs_naker`), tax status | `GET /me`, the `PUT` answer | not exposed |
| name, phone, email, employee number, job title | `GET /v2/employees` | returned (the workforce mapping needs them) |
| per-person pay (take-home pay, income and deduction components) | payroll endpoints | returned by `list_payrolls` and `get_payroll`: sensitive pay data, see below |
| attendance times | attendance endpoints | whole answer, shape unknown: check it holds no location or photo you do not need |

Rules for flows:
- Store only what the rangka-apps models use: `worker` (name, phone, `employee_no`, title), `staff_attendance` times, and totals for the
  accounting journal. Do not store birth data, addresses or identity numbers; no model asks for them.
- `propose_employee_update` writes personal data into Gadjian (`no_hp`, address, bank, NPWP, ...): send only the fields the person asked to
  change, from a flow a person approved, and never log the `fields` value.
- Pay data (`list_payrolls`, `get_payroll`) only for roles that may see pay; never in chat, notes or flow logs.
- Keep the client secret and tokens with the owner only; tell employees what is imported and why; delete the record of a person who left
  once the retention duty (payroll and tax records) is over.

## Auth setup for the owner

1. Email **developer@gadjian.com** (the vendor's address named in the collection's authorization text) and describe how the app will use
   the API. An application "must be signed up first". Ask for the client id and secret, the base URL, the redirect URI and the scopes for
   employees, payroll and attendance (the scope names are not in the collection), and which grant applies to your account.
2. Get a token with the **authorization code** grant: `POST /oauth/token` with `grant_type`, `client_id`, `client_secret`, `code`,
   `redirect_uri`. A Gadjian admin approves the app first. Paste the `access_token` and `refresh_token` of the answer into the connector.
   Never type the client secret or a token on a command line; use the Rangka connector form.
3. The kernel refreshes before a call only when no access token is stored or a stored `expires_at` is near (it saves one after
   each refresh); it never refreshes on a 401. The pasted access token has no stored expiry, so it is used until Gadjian refuses
   it; that call fails, and the owner pastes a fresh pair (the stored expiry exists only after a kernel refresh). The refresh uses `grant_type=refresh_token` at `https://api.gadjian.com/oauth/token`. **Unconfirmed:** the
   collection shows the refresh request as a JSON body (`refresh_token`, `grant_type`) and the kernel sends a form-urlencoded body with
   `client_id` and `client_secret`; whether Gadjian accepts that, and how long an access token lives, are not documented. If a refresh
   fails the connector shows "needs auth" and the owner pastes a new token pair.

## Needs from the kernel

- **Client credentials grant** (the collection offers it "within company scopes"): the kernel's `oauth2` cannot fetch a token from a client
  id and secret. Written under `experimental.oauth`. Until then use the authorization-code route above.
- A JSON-bodied token refresh, if Gadjian turns out to refuse form-urlencoded (see Auth, step 3).
- Nothing else: all actions are plain JSON requests.

## Sources

- https://documenter.getpostman.com/view/283570/S17uv7xa (JSON: https://documenter.gw.postman.com/api/collections/283570/S17uv7xa)
- developer@gadjian.com: the contact in that collection's authorization text
- https://gadjian.com/en/pricing ("Open API Access") and https://www.gadjian.com/en/features/integrasi
- UU PDP: Law No. 27 of 2022 on Personal Data Protection
