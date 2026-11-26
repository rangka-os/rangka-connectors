# JobStreet (SEEK API) (research note)

## Status
Research note, no `connector.rk`. Checked 27 Nov 2026. Rangka has no recruitment module in rangka-apps yet (no module or app
handles vacancies or applicants), so there is nothing for a connector to feed today.

## What exists
JobStreet Indonesia is a SEEK Group brand. SEEK publishes a developer site, https://developer.seek.com, for "developers
integrating their recruitment software with SEEK". The site says the API is enabled across APAC markets and lists Indonesia
(ID) as branded Jobstreet (with Malaysia, the Philippines and Singapore).

- Access model: partner programme. Access starts with an integration request (a form, or your Partner Manager); approval
  gives access to the Developer Dashboard. The stages are: read the docs and Terms of Use, request to integrate, build in the
  Playground, request live credentials, test (SEEK may supply a test plan), release, maintain. The Playground is read-only
  mock data (mutations are validated but forbidden). Live access adds a relationship to an unsearchable test hirer. Hirers
  (employers) are linked to the partner through "hirer relationships".
- Auth: OAuth 2.0 client credentials. POST JSON to `https://auth.seek.com/oauth/token` with `audience`
  (`https://graphql.seek.com`; the Playground uses `https://test.graphql.seek.com`), `client_id`, `client_secret`,
  `grant_type: client_credentials`. The answer has `access_token`, `expires_in` (example 1800) and `token_type: Bearer`;
  there is no refresh token, so the client asks again. The token goes in `Authorization: Bearer` to
  `https://graphql.seek.com/graphql`.
- API style: GraphQL only (HTTPS, Bearer). Events use webhooks or polling, not GraphQL subscriptions.
- Job posting operations (Mutation fields named in the schema page): `postPosition`, `postPositionFromDraft`,
  `postPositionProfileForOpening`, `updatePostedPositionProfile`, `closePostedPositionProfile`, `syncPositions`,
  `createPositionOpening`, `updatePositionOpeningStatus`, plus draft and unposted-profile mutations. Queries include
  `positionProfile`, `positionOpenings`, `hiringOrganizations`, `advertisementProducts`, `applicationQuestionnaire`,
  `jobCategories`, `postedPositionProfilePreview`. The use-case page names three solutions: Classic Job Posting and Enhanced
  Job Posting (available) and Ad Sync (coming soon); Ad Sync and Enhanced are to be required for new builds once generally
  available.
- Applicants: before positions can sync, the software must implement an apply solution: Optimised Apply (SEEK exports
  applications submitted on SEEK to your software) or Apply with SEEK (candidates pre-fill your external apply form from their
  SEEK Profile). With an `ApplicationExport` hirer relationship, SEEK sends a `CandidateApplicationCreated` event; the partner
  then queries GraphQL for the candidate profile, attachments (resume, cover letter) and questionnaire submissions. Polling
  (events after a cursor) is the alternative. Applications stay available 180 days after the job ad closes.
- Webhooks: subscriptions are created with the `createWebhookSubscription` mutation (fields `eventTypeCode`, `schemeId`,
  `url`, `signingAlgorithmCode`, `secret`) or in the Developer Dashboard. Each request carries a `Seek-Signature` header: an
  HMAC-SHA-512 hex digest of the raw body keyed with the subscription secret. Bodies hold up to 10 events plus
  `subscriptionId`, `url` and `expireDateTime` (discard expired events). Events carry IDs only; the receiver must fetch details
  by GraphQL. 2xx within 10 seconds; failures are retried for at least a day; duplicates occur. Partner-scoped subscriptions
  (all hirers) are the default and required for production.

## How to get access
Submit SEEK's integration request form or ask a SEEK Partner Manager; SEEK must approve the company as a partner before live
credentials are issued. The Terms of Use page is under a "partners" path and the docs do not describe a self-serve route for a
single employer building its own integration (the page does not say either way). Ask SEEK.

## What the connector would do
Post, update and close a vacancy from a Rangka recruitment module, and receive applicants through `CandidateApplicationCreated`
into an applicants list.

## What Rangka would need from the kernel
- OAuth 2.0 client credentials with a JSON token request and an `audience` field (the kernel's `oauth2` only refreshes a pasted
  token with `grant_type=refresh_token`: rangka-os kernel/internal/connectors/oauth.go:126).
- GraphQL actions (a query or mutation document in the body with variables).
- A webhook verify of HMAC-SHA-512 hex over the raw body (the kernel's verify supports `hmac-sha512`:
  rangka-os kernel/internal/connectors/webhook.go:327),
  then a follow-up GraphQL fetch by the emitted IDs, and a poll trigger over an event cursor as the fallback.
- A Rangka recruitment module (does not exist).

## Recommendation
Do not build now. Build only when a partner agreement and Developer Dashboard access are granted (SEEK partner approval is
the gate, and it is per company, not per Rangka tenant), and when a recruitment module exists. Until then, vacancies are posted
by hand on JobStreet.

## Sources
- https://developer.seek.com/introduction (onboarding stages, regions, environments)
- https://developer.seek.com/use-cases/job-posting (solutions, apply solutions)
- https://developer.seek.com/auth/partner-tokens (client credentials, token URL)
- https://developer.seek.com/events/webhooks (Seek-Signature, retries, subscriptions)
- https://developer.seek.com/use-cases/application-export (CandidateApplicationCreated, retention)
- https://developer.seek.com/schema/definition (mutation and query names; all checked against the full schema page)
- https://developer.seek.com/introduction/terms-of-use
