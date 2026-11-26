# LinkedIn Jobs (Job Posting API, Apply Connect) (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. Rangka has no recruitment module in rangka-apps yet.

## What exists
LinkedIn documents a Job Posting API and Apply Connect on Microsoft Learn (LinkedIn Talent Solutions).

- Access model: partner only. The Job Posting overview says "We are currently not accepting new partnerships for LinkedIn's
  Job Posting API" and points to a request for Apply Connect. Use is "restricted to those developers approved by LinkedIn": the
  partner must meet criteria and sign an API agreement with data restrictions, through a LinkedIn Relationship Manager or
  Business Development contact; non-partners fill in the LinkedIn Talent Solutions Partner Request Form.
- Auth: OAuth 2.0 client credentials (the overview links to the client credentials flow). Partners create API applications
  (two per integration: production and test), and create one child application per customer through the Provisioning API
  (1:1 mapping with the customer account).
- Style: REST, Rest.li conventions. Job categories: Basic Jobs, Promoted Jobs (paid job slots, needs `contractId`), and Apply
  Connect jobs with onsite apply. The customer supplies their LinkedIn company ID (`organizationId`).
- Apply Connect: an ATS integration where "you, as a LinkedIn partner, can post jobs on LinkedIn on behalf of your customers,
  through your ATS, and receive all job applications directly into your ATS". APIs send postings and screening questions,
  receive real-time applications and skills-match data, and send application status updates. Requires the customer to hold a
  LinkedIn Recruiter Corporate or Professional Services licence. Steps include job resync notifications and an Apply Connect
  certification.

## How to get access
Only through LinkedIn's partner process (Partner Request Form, then Business Development, onboarding form, certification).
New Job Posting partnerships are closed per the docs; Apply Connect is the stated route. Each Rangka customer would also need
a Recruiter licence.

## What the connector would do
Post a vacancy as a LinkedIn job and receive applicants (Apply Connect) into the recruitment module.

## What Rangka would need from the kernel
OAuth client credentials (not supported: the kernel's `oauth2` only refreshes, rangka-os
kernel/internal/connectors/oauth.go:126), per-customer child credentials (a provisioning step), a
webhook or callback receiver for applications (delivery and signature details were not read; see the receive-applications
page), and a recruitment module (does not exist).

## Recommendation
Not feasible as a direct connector. Rangka cannot become a partner per tenant. If a LinkedIn partnership is ever granted to
Rangka as a platform, build it then; meanwhile, tenants use their own LinkedIn account and an ATS partner of LinkedIn.

## Sources
- https://learn.microsoft.com/en-us/linkedin/talent/job-postings/api/overview
- https://learn.microsoft.com/en-us/linkedin/talent/apply-connect/apply-connect-overview
- https://business.linkedin.com/talent-solutions/ats-partners/partner-application (linked from the overview, not opened)
