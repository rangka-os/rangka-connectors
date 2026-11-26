# google_business_profile

Reads Google reviews of a business's listing, replies to them, lists the accounts and locations, and updates a
location's regular opening hours. Category `sales`. Status: spec, not run against a live account.

## Which APIs it calls

| Need | API | Why |
| --- | --- | --- |
| Accounts | `mybusinessaccountmanagement.googleapis.com/v1` | the v4 accounts methods are deprecated |
| Locations, hours | `mybusinessbusinessinformation.googleapis.com/v1` | replaces the v4 location methods; `readMask` is required |
| Reviews, reply | `mybusiness.googleapis.com/v4` | reviews were not moved to a newer API and are not deprecated |

Hours changes are `PATCH` with `updateMask=regularHours`. Special hours (holidays) are not covered.

## Getting access (owner)

1. The Business Profile must be verified for 60 days or more and list a website.
2. Create a Google Cloud project, note its project number, and submit the "GBP API contact form" (Application for
   Basic API Access) with an email that owns or manages the profile. Until approved the project's quota is 0 QPM; after
   approval it is 300 QPM (Cloud Console > Business Profile API > Quotas).
3. Enable the Business Account Management, Business Information and My Business APIs on the project.
4. Create an OAuth client, authorize it once with scope `https://www.googleapis.com/auth/business.manage` and
   `access_type=offline`, and paste client ID, client secret, access token and refresh token into the connector.
5. Run `list_accounts`, put the account number in the auth field `account_id` (a plain, non-secret field).

## Scopes

Every action: `https://www.googleapis.com/auth/business.manage`.

## Trigger

`review_received` polls every 15 minutes (location list, then the latest 50 reviews per location). Nothing to register
at Google. The same review is emitted again when it changes; flows key on `review_ref` + `updated_at`. A reply the owner
sends shows as `replied` with `reply_state` (`PENDING`, `APPROVED`, `REJECTED`).

## Needs from the kernel

- Pub/Sub push for new reviews (`accounts.updateNotificationSetting`) is signed with a Google JWT; the kernel cannot
  verify that, so push is under `experimental.push_reviews` and polling is used.
- The OAuth consent flow (authorization code): the owner pastes tokens today.

## Notes

- `update_hours` takes `periods`, a list of `{openDay, openTime, closeDay, closeTime}`. `openDay`/`closeDay` are
  `MONDAY` to `SUNDAY`; times are `TimeOfDay` objects `{hours, minutes}`, for example
  `{"openDay": "MONDAY", "openTime": {"hours": 8, "minutes": 0}, "closeDay": "MONDAY", "closeTime": {"hours": 17, "minutes": 0}}`.
  00:00 serializes as `{}`; 24:00 means midnight at the end of that day. The list replaces the whole week.
- `list_locations` reads one page of 100 locations (no paging yet): an account with more locations loses the rest, from
  the trigger and the action, until paging is added.
- A reply passes Google's review before it is public.

## Sources

- https://developers.google.com/my-business/reference/rest
- https://developers.google.com/my-business/content/prereqs
- https://developers.google.com/my-business/content/review-data
- https://developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews
- https://developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews/list
- https://developers.google.com/my-business/reference/accountmanagement/rest/v1/accounts/list
- https://developers.google.com/my-business/reference/businessinformation/rest/v1/accounts.locations/list
- https://developers.google.com/my-business/reference/businessinformation/rest/v1/locations/patch
- https://developers.google.com/my-business/content/location-data
- https://developers.google.com/my-business/content/notification-setup
