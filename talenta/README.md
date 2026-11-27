# talenta: Mekari Talenta (HRIS)

**CANNOT AUTHENTICATE until the kernel signs Mekari's HMAC header.** Status: **Spec**, no Talenta account used, synthetic fixtures trimmed from the Postman sample answers. Webhooks are documented by Mekari but cannot be verified (see Webhooks).

## What exists

The Talenta Data API is documented publicly in a Postman collection ("Talenta Data API V2 - MAG HMAC Backend Integration",
https://documenter.getpostman.com/view/12246328/UVR5qp6v). Base URL `https://api.mekari.com/v2/talenta/v2` (and `/v3`) in
production, `https://sandbox-api.mekari.com/v2/talenta/v2` in the sandbox (web app: sandbox-hr.talenta.co). The company is taken
from the HMAC credential, so v3 calls carry no company id.

## What it covers

| | Name | Talenta API | Scope |
| --- | --- | --- | --- |
| Action | `list_employees {page, limit, modified_start_date, ...}` | `GET /v3/employees` | `talenta:employee:list` (v2 list; v3 not named) |
| Action | `get_employee {user_id}` | `GET /v2/employee/{user_id}` | `talenta:employee:read` |
| Action | `create_employee {fields, change_ref}` | `POST /v3/employee` | `talenta:employee:add` (v2 add) |
| Action | `list_attendance_activities {start_date, end_date, ...}` | `GET /v3/attendance/activities` | `talenta:attendance:activities` |
| Action | `list_time_off {start_date, end_date, status, user_id}` | `GET /v2/time-off` | `talenta:timeoff:read` |
| Action | `get_payroll_report {year, month, ...}` | `GET /v3/payroll/report` | `talenta:payroll:report` (v2 report) |
| Action | `list_payslips {month, year, ...}` | `POST /v3/payroll/payslips` (a read) | not named |
| Action | `get_payroll_info {user_id}` | `GET /v3/payroll/info` | `talenta:payroll:info` (v2 info) |
| Trigger | none supported | webhooks exist (next section) but carry no documented signature, so they are `experimental` only; for now poll `list_employees` with `modified_start_date` | |

Scopes are chosen per HMAC credential in the Mekari Developer Center; the table lists the scope names the collection's scope
table gives for the same resource. Confirm the exact scope of the v3 endpoints when creating the credential.

Optional filters from the collection are exposed on the list actions (employees: `job_position`, `job_level`, `employment_status`;
attendance: `job_level_ids`, `job_position_ids`, `employment_status_ids`, `shift_labels`; payslips: `job_level`, `employee_status`,
`payment_schedule` and `start_date`/`end_date`, which Talenta requires when `status` is 0 = resigned).

Action outputs are trimmed to what the mapping below uses (the kernel `output:` mapping, with `map()` on the lists), so a flow
never receives the whole vendor object; see Personal data.

Answers are `{message, data: {...}}`. Lists give `data.<list>` plus `data.pagination` (`current_page`, `last_page`, `total`); the
time-off list has `data.total` only. `create_employee` answers 201 with `data.user_id`. Page with `page` and `limit`
(attendance activities and payslips: limit 1 to 100, above is rejected). Nothing is idempotent on Talenta's side:
`create_employee` retries on 429 only and a flow keys it with `change_ref`.

## Mapping to rangka-apps

| Talenta | Rangka |
| --- | --- |
| employee `first_name` + `last_name`, `mobile_phone`, `employee_id`, `job_position`, `email` | `worker.worker_name`, `phone`, `employee_no`, `role_title` (workforce); `email` links the `user` |
| employee `resign_date` non-empty / `status` | `worker.active` false |
| attendance activity `employee_id`, `schedule_date`, `activity_type` (`Clock In` / `Clock Out`), `activity_datetime` | `staff_attendance` (attendance): `employee` is a link to `users.user`, not to `worker`, so a flow resolves `employee_id` to `worker.employee_no`, then `worker.employee` (the user), and skips people without one. `work_date` = `schedule_date`, `clock_in` / `clock_out` = the Clock In / Clock Out `activity_datetime`. `outlet` is required: map Talenta `branch` to an outlet in the flow, or skip the row |
| how an imported log is stored | `staff_attendance.source` accepts only `phone` and `manual` (`kiosk` is not accepted yet). An import must therefore be a `manual` log created by a head-office or owner user, which is always held for approval and needs no selfie. rangka-apps has **no import source** and clock fields are `set_once` (a wrong import is cancelled and replaced, never amended): this is a rangka-apps gap (suggest a `source: import` that is not held, with the vendor `activity_id` kept for de-duplication). Until then keep `activity_id` in `reason` so a flow can skip rows it already made |
| activity `approval_status` (`Pending`, `Approved`, `Rejected`) | import only `Approved` rows; `staff_attendance.reason` can keep the vendor note (`description`) |
| activity types `Break Start` / `Break End` and overtime rows | skipped on purpose: `staff_attendance` has no break fields (only `overtime_hours`, which Talenta's activity list does not give) |
| time-off `start_date`, `end_date`, `days`, `policy_name`, `approval_list[].status` | no Rangka model yet; flows can read it for `attendance_summary` adjustments |
| payroll report `components.take_home_pay`, `basic_salary`, `allowance[]`, `deduction[]` | the accounting journal for `payroll_run` / `payroll_close` (whole rupiah: totals per month, not per person) |
| payslips `download_url`, `period_month`, `period_year` | link next to `payslip` (PDF file; per-person amounts are not in this answer) |
| payroll info `ptkp_status`, `npwp`, `npwp_16`, `bpjs_kesehatan`, `bpjs_ketenagakerjaan`, `bank_name`, `bank_account` | `payroll_profile.ptkp_status` (map TK/0 to `tk0`), `npwp`, `bpjs_kes_no`, `bpjs_tk_no`, `bank_name`, `bank_account`; `payroll_profile.nik` has no source here (the Talenta `identity_number` is deliberately not returned by `list_employees`; `npwp_16` is the NIK-based NPWP: if the person uses it as NPWP, store it in `nik` and leave `npwp` empty, as the model says) |

Per-person salary amounts are not returned by the endpoints above (the v3 report gives company totals; v2 has
`/payroll/report` and `/payroll/tax-report` per user but they were not specified). A `payroll_run` computed in Rangka and a
Talenta report for the same month should be compared by a flow, not overwritten.

Ready-made mapping file (contract 0081): `rangka-apps/modules/workforce/mappings/talenta_employee.rk` (action `get_employee` to `worker`, keyed on `employee_no`; no personal data beyond name, phone, number, title). Attendance and `payroll_profile` need a resolved link (`staff_attendance.employee`, `outlet`, `payroll_profile.worker` are required) and are not mapped.

## Personal data (UU PDP)

Talenta holds personal data of employees. In Indonesia that is regulated by Law 27/2022 on Personal Data Protection (UU PDP): the
company is the data controller, needs a lawful basis for copying the data (the employment contract and payroll duties, not "because
the API gives it"), must keep to the purpose, collect no more than needed, secure it and delete it when the purpose ends.

What the Talenta API returns, and what this connector passes on:

| Data | Where Talenta returns it | This connector |
| --- | --- | --- |
| KTP / NIK (`identity_type`, `identity_number`, `expired_date_identity_id`), birth date and place, address (`address`, `current_address`, `postal_code`), phone, religion, blood type, marital status | whole employee objects of `GET /v3/employees` (and `/v2/employee/{user_id}`) | **dropped**: `list_employees` and `get_employee` output only ids, name, email, `mobile_phone`, position, status, branch and dates |
| NPWP (`npwp`) and NIK-based NPWP (`npwp_16`), BPJS Kesehatan and Ketenagakerjaan numbers, bank name and account number, account holder name | `GET /v3/payroll/info` | returned by `get_payroll_info`, **except the holder name**: use it only to fill `payroll_profile` |
| `family` members and emergency contacts (with `no_ktp`), education, payroll info | `talenta.employee.detail.*` webhook payloads | experimental triggers emit only ids, names and (two of them) email |
| selfie `photo` URL (valid 30 minutes), coordinates | attendance activities | dropped from the output |
| payslip PDF `download_url` | payslips list | returned: a temporary link, do not store it |

Rules for flows:
- Store only what the rangka-apps models need: `worker` (name, phone, `employee_no`, title), `staff_attendance`, and `payroll_profile`
  (`nik`, `npwp`, BPJS numbers, bank account). Do not copy KTP, birth data or addresses; nothing in the rangka-apps models asks for them.
- Never write identity, NPWP, BPJS or bank values into flow logs, notes, chat messages or issue titles. Fixtures use made-up values only.
- Call `get_payroll_info` only when creating or updating a `payroll_profile`, one person at a time, and only for roles that may see pay
  (the profile fields are role-restricted in rangka-apps).
- Tell employees what is imported and why (privacy notice), keep the Mekari credential (client secret) with the owner only, and delete a
  `payroll_profile` / `worker` of a person who left once the retention duty (payroll and tax records) is over.

## Webhooks (Mekari documents them; signature unknown)

Mekari's Developer Center lists Talenta webhooks (index https://developers.mekari.com/docs/kb/webhooks/talenta). The portal showed a
maintenance page on 27 Nov 2026, so the pages were read from their public source repository
(https://github.com/mekari-engineering/devcenter-kb, `docs/webhooks/talenta/`) and from a Wayback snapshot of 30 Dec 2024. Documented:

| Event | When | Payload (top level) |
| --- | --- | --- |
| `talenta.employee.detail.created` | bulk update, add new employee, after an approval | `personal`, `family`, `education`, `employment`, `payroll_info`, `custom_field`, `access_role` (no top-level `user_id`) |
| `talenta.employee.detail.updated` | single or bulk edit, transfer executed or cancelled, resignation created | `user_id`, `personal`, `family`, `education`, `employment`, `payroll_info`, `custom_field`, `access_role` |
| `talenta.employee.detail.deleted` | an employee is deleted | `user_id`, ... (the schema is nested, its example is flat) |
| `talenta.employee.transfer.approved` / `.cancelled` | a transfer is approved / cancelled | `user_id`, `old_employment` + `new_employment` / `employment` |
| `talenta.employee.resignation.created` (and a `cancelled` page) | a resignation is approved | `user_id`, `employment` (with `resign_date`) |
| `talenta.attendance.liveattendance` | live attendance event | `user_id`, `employee_id`, `email`, `date`, `shift`, `time`, `coordinate`, `source`, `type` (`CI` in the example), `locations[]` |
| others (not read) | Bluebird live attendance, attendance scheduler change schedule / shift, forms entry approved, payslip to WhatsApp | |

**What is not documented (cannot verify):** how an app subscribes a callback URL (one URL for all events or one per event), whether a
signature, secret or token header is sent, the retry policy. The pages say nothing about authenticity. Because the kernel cannot check
the sender, the triggers are written under `experimental.triggers` in `connector.rk` and nothing here accepts them: do not register
a Rangka hook URL with Mekari. Needs from Mekari: the signing scheme; then from the kernel a `verify:` that can express it. Poll
`list_employees` (`modified_start_date`) and `list_attendance_activities` meanwhile.

## Auth setup for the owner

1. The company owner asks the Mekari representative or the Mekari Support Center to enable Mekari Developer Center access
   (give company name, company id, the e-mail registered in Talenta and the purpose).
2. In developers.mekari.com (sandbox-developers.mekari.com for tests) create an HMAC credential for Talenta, choose the scopes
   above, and copy the client id (HMAC username) and secret.
3. Choose the environment: sandbox or production.
Never type the secret on a command line.

**Environment.** You do not type a host. Choose `sandbox` (test) or `production` in the Console, or with `PUT /api/v1/connectors/<connector>/environment` (`{"environment": "production"}`). A new install starts in `sandbox`. Sandbox uses `sandbox-api.mekari.com`; production uses `api.mekari.com`. There is one key set per connector for now, so set the production keys when you switch. Requires the rangka-os release carrying contract 0079.

## Needs from the kernel

- Mekari HMAC facts (same in `jurnal`, `mekari_sign` and `qontak_crm`; the placeholder is named `{request.date_rfc7231}` everywhere): (a) no RFC 7231 date placeholder and no way to put the
  signature inside the composed `hmac ...` value, so signing stays experimental; (b) `Digest: SHA-256={request.digest}` IS
  expressible through `auth.sign.headers` (Mekari's general HMAC page requires it on POST/PUT/PATCH/DELETE; Talenta's Postman
  script sends none, so which the server enforces is unconfirmed); (c) signed request line: Talenta's Postman script signs Node's
  `url.parse(url).path`, which includes the query string, and Mekari's general HMAC page also signs path plus query, while
  `{request.target}` excludes the query: every list action here needs `{request.target_query}`; (d) OAuth2: the Talenta collection
  documents HMAC only, Mekari's OAuth2 page was behind the maintenance page on 27 Nov 2026 and is reported to cover only some
  product APIs, so OAuth2 for Talenta is unconfirmed.
- Mekari HMAC: `Authorization: hmac username="<id>", algorithm="hmac-sha256", headers="date request-line", signature="<s>"` with
  `s = base64(HMAC-SHA256(secret, "date: <Date>\n<METHOD> <path+query> HTTP/1.1"))` and a matching RFC 7231 `Date` header. Needed: an
  RFC 7231 date placeholder shared by the header and the signed line, and a signature placeholder inside a templated header value
  (`auth.sign.prefix` only goes before). Written under `experimental.sign`.
- Multipart request body of `POST /v3/live-attendance` (push a clock event: latitude, longitude, status `checkin`, `checkout`, `startbreak`, `endbreak`, user_id, optional selfie file): covered by rangka-os contract 0083 (`request.encoding: multipart`, `file` as an attachment id), declared under `experimental.actions.clock_event`. It stays experimental only because of the Mekari HMAC header above, the one remaining blocker.
- Not specified (bodies not read): `POST /v2/attendance/import-fingerprint`, `PUT /v3/attendance/{id}/update`, time-off submit and
  approval, payroll component updates, reimbursements, employee transfer and resign.

## Sources

- https://developers.mekari.com/docs/kb/webhooks/talenta and its event pages (maintenance page on 27 Nov 2026); read from
  https://github.com/mekari-engineering/devcenter-kb/tree/master/docs/webhooks/talenta and the Wayback snapshot
  https://web.archive.org/web/20241230081547/https://developers.mekari.com/docs/kb/webhooks/talenta
- UU PDP: Law No. 27 of 2022 on Personal Data Protection

- https://documenter.getpostman.com/view/12246328/UVR5qp6v (JSON: https://documenter.gw.postman.com/api/collections/12246328/UVR5qp6v)
- https://help-center.talenta.co/hc/en-us/articles/11617708664473 (how to set HMAC access; 403 to the research host)
- https://developers.mekari.com/docs/kb/authentication/oauth2 (maintenance page on 27 Nov 2026)
