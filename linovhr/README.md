# LinovHR (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. LinovHR has an Open API, but its documentation is given only after registration, so no endpoint, header or field could be read.

## What exists
LinovHR's Open API page (https://linovhr.com/en/open-api/) says the Open API gives access to modules for "employee data,
attendance, payroll, and much more", with "well-structured and documented" endpoints, "high-level encryption and authentication
protocols", and a sandbox with dummy data and interactive documentation. The page has "Request Demo" and "Get Docs" buttons;
per the page's own text the client receives an API key and the documentation once registration is approved. The page names
no host, path, auth scheme, rate limit or webhook. Searches for a public Postman collection, documenter page or OpenAPI file
found none.

## How to get access
Use "Get Docs" on the Open API page, or contact LinovHR sales (a LinovHR HRIS customer, or a prospect asking for a sandbox).
Ask for: the sandbox and production hosts, how the API key is sent, endpoints for employees, attendance logs and payroll
results, whether webhooks exist, and rate limits.

## What the connector would do
Import employees into the workforce module (`worker`), pull attendance logs into `staff_attendance` (clock in/out per work
date) or push them from Rangka's attendance module, and read payroll results (period totals for the accounting journal,
payslip totals for `payslip`). The mapping is not written because LinovHR's field names are unknown; for the same use case
Mekari Talenta has a documented API (`talenta/`).

## Sources
- https://linovhr.com/en/open-api/
