# API Contracts: HR Access Requests

All paths are prefixed `/api`. Implementation status is tracked in [tasks.md](../tasks.md). Authenticated
mutations keep existing session-bound XSRF checks; HR and Admin role checks remain server-side.

## Public access request

`GET /access-request-config` returns
`{"shared_demo_limit": true}` when the synthetic-demo mode is enabled, otherwise `false`.
The response must not be cached.

`POST /access-requests` accepts only `full_name`, `work_email`, `phone`, `employee_id`,
`department`, `designation`, `manager_name`, `manager_email`, `office_location`, `reason`,
`password` and `password_confirmation`; the final two fields are never echoed or logged.
Validate according to [data-model.md](../data-model.md). Unknown fields, including a role,
are rejected.

- An otherwise valid new request and an existing-account or Pending-request duplicate return
  the same HTTP 202 status and fixed generic message, without a request ID.
- Missing/empty allowed-domain configuration blocks all requests with a generic unavailable
  response. Invalid fields or disallowed domains return safe validation messages without
  reflecting submitted values. Validation and error logs must never echo password, hash,
  phone or arbitrary submitted fields. Rate-limited submissions return 429.
- Apply five attempts per client in a rolling ten-minute window before validation. Fail closed
  if rate-limit storage or trustworthy client information is unavailable. Local direct requests
  use the peer; `X-Forwarded-For` is accepted only through an explicitly configured chain of
  verified proxy networks, read from the trusted end. `Forwarded` is rejected. Render's actual
  proxy chain and live spoof resistance require manual verification.
- When synthetic-demo mode is explicitly enabled, instead
  apply five attempts across all visitors in a rolling ten-minute window before validation,
  without relying on forwarding headers. Return 429 when the shared limit is exceeded and
  fail closed if rate-limit storage is unavailable. The default behavior above remains unchanged.
- A new request and its safe audit event are committed together; do not mask storage or audit
  failures as success. Duplicate responses do not expose which identifier collided.

## Admin request review

- `GET /admin/access-requests?status=...`: active Admin only. Return filtered request details,
  Pending count and whether request-domain configuration exists, but never a password or hash.
  Restrict status values to Pending, Approved and Rejected.
- `POST /admin/access-requests/{id}/decision`: active Admin only, XSRF required; accept a
  decision of Approve or Reject and explicit `verified: true`. Reject absent confirmation,
  invalid state or an already decided request. Create the HR account and audit atomically on
  approval; clear the request hash on both decisions.
- Remove `POST /admin/hr-users`; preserve Admin list and activation/deactivation. Extend the
  existing Admin account update to complete legacy profile details without changing its login.
  Existing legacy users remain visible and are labeled as existing, not falsely approved.
  Newly added or changed work and manager emails must match configured domains; existing
  stored values and non-email updates are not blocked by missing configuration.
- The [multiple-Admin contract](../../004-multi-admin/contracts/api.md) adds an account
  list and protected role and activation endpoints. Existing HR-only account updates remain
  compatible and recheck the acting Admin session within the write transaction.
- When domains are not configured, show the signed-in Admin: set `ALLOWED_EMAIL_DOMAINS`
  in the local `.env`, then restart the backend. Do not return or display domain values.

## Sign-in and HR profile

- Keep `POST /auth/login` request compatibility. New approved HR users sign in with their
  work email; legacy users keep exact old login and can also use an Admin-added email alias.
  Prevent ambiguous cross-account identifiers and apply login backoff across aliases.
- `GET /me/hr-profile`: active HR only; return their own available profile/request fields,
  never password or hash. Preserve existing personal analytics separately.
- `PATCH /me/hr-profile`: active HR only, XSRF required; allow only `phone` and
  `office_location`, validated as in [data-model.md](../data-model.md). Reject extra fields.
- Other HR users cannot access another user's profile or request data. Admin request endpoints
  do not grant access to candidate profiles, resumes, evidence or non-approved candidate fields.
