# Kalibrr (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. Rangka has no recruitment module in rangka-apps yet.

## What exists
No public developer documentation or employer API was found. Kalibrr's support centre describes only manual posting: a
recruiter logs in, chooses "Post a Public Job / Private Job" from the Jobs dashboard, and Kalibrr reviews the post before it
goes live; only teammates with Job Manager or Administrator access can post. Kalibrr describes itself as a hiring platform with
a job portal, an ATS, employer branding and employer-of-record services, and has distribution partnerships with LinkedIn
(2016), Facebook Jobs (2018) and Google Jobs (2019), per Wikipedia only; these are distribution deals, not a public API. The support article
returned HTTP 403 to a direct fetch, so these points come from search result summaries. What was searched (27 Nov 2026): a
Kalibrr developer portal or API docs, Postman collections, ATS partner and integration pages, and the kalibrr.com home page
(which links to no API, integration or partner page). None turned up an API.

## How to get access
Contact Kalibrr to ask whether a partner or ATS integration exists. Nothing public describes one.

## What the connector would do
Post a vacancy and receive applicants, if an API existed. No endpoint, auth or webhook is known, so none is guessed.

## What Rangka would need from the kernel
Unknown until documentation exists. A recruitment module does not exist either.

## Recommendation
Not feasible now (no public API). Post by hand; revisit if Kalibrr publishes docs or offers partner access.

## Sources
- https://kalibrr-support.zendesk.com/hc/en-us/articles/360016120311-How-do-I-post-a-job (seen in search results; direct fetch 403)
- https://en.wikipedia.org/wiki/Kalibrr
