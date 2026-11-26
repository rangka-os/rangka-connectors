# Glints (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. Rangka has no recruitment module in rangka-apps yet.

## What exists
No public developer documentation or employer API for posting jobs or reading applicants was found. Searches returned only
Glints' help-centre article on creating a job post in the employer dashboard (jobs stay "In Review" until the company account is
verified; another article covers sharing a listing to social platforms) and unofficial third-party scrapers of public
listings, which are not an API from Glints. The help-centre pages returned HTTP 403 to a direct fetch, so these statements
come from search result summaries.

Applicants can leave Glints as a file: the employer "CSV Download" exports applicants for import into an ATS, on the Scale or
Enterprise plan (help.glints.com article 22675850606233, seen in search summaries only). That is the realistic route into a
future Rangka recruitment module today: an owner downloads the CSV and imports it.

What was searched (27 Nov 2026): a Glints developer portal or API docs, Postman collections, ATS partner and integration pages,
and the employer site. None turned up an API.

## How to get access
Ask Glints' employer sales team (through the contact form on the employer site) whether a partner or job-distribution API
exists. Nothing public describes one.

## What the connector would do
Post a vacancy and receive applicants, if an API existed. No endpoint, auth or webhook is known, so none is guessed.

## What Rangka would need from the kernel
Unknown until documentation exists. A recruitment module does not exist either.

## Recommendation
Not feasible now (no public API). Post by hand in the Glints dashboard and bring applicants in through the CSV Download
(Scale or Enterprise plan) once a recruitment module can import it; revisit if Glints publishes docs or offers partner access.

## Sources
- https://help.glints.com/hc/en-us/articles/4409549099673-Creating-a-job-post (seen in search results; direct fetch 403)
- https://glints.com/ (employer site)
- https://help.glints.com/hc/en-us/articles/22675850606233 (CSV Download; seen in search results, direct fetch 403)
