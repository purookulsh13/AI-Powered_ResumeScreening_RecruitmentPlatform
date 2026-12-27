# API Contracts: Multiple Administrators

All paths start with `/api`.
Authenticated mutations require the existing session and XSRF protection. Roles and
active states are rechecked server-side within the relevant write transaction.

## Account list and activation

- `GET /admin/users`: active Admin only. Return an array of existing users with stable ID,
  real name, login name, role (`admin` or `hr`), active state and last activity, plus the
  existing editable HR profile fields where applicable. Never return passwords or hashes.
- `PATCH /admin/users/{id}/active`: active Admin only. Accept exactly one `is_active`
  boolean field. A client confirmation precedes deactivation. Deny
  self-deactivation and any transition leaving no active Admin; allow other Admins to be
  activated or deactivated. Recheck actor session, target state and invariant atomically;
  write the applicable safe activation audit event in the same transaction.
- Preserve existing `/admin/hr-users` list and update behavior for HR account details.
  Any compatible activation mutation must enforce the same actor/session and invariants,
  and must not become a path for bypassing Admin-account safeguards.

## Role change

`PATCH /admin/users/{id}/role`: active Admin only; accept exactly:

```json
{"role": "admin", "password": "<acting-admin password>", "confirmed": true}
```

`role` is `admin` or `hr`; `confirmed` must be boolean `true`. Unknown fields are rejected.
The password is used only for reauthentication; never log, return, audit or persist it.
The UI explains the requested role and target-session termination before submitting.

- Success returns the target's ID, current role and active state, without password data.
- Inactive HR promotion, self-demotion, last-active-Admin changes, unchanged or stale
  target state, bad confirmation and invalid credentials do not change target role or
  target sessions. Return explicit safe validation/conflict/authentication errors.
- Reuse existing shared account login-backoff behavior, including a safe rate-limit error.
  Authentication failures may create existing safe sign-in failure audit entries but never
  a successful role-change event.
- Recheck acting session, active Admin status, the verified password hash, target and
  active-Admin count under the serialized write transaction. Commit role update, deletion
  of all target sessions and the role-change audit event together. Audit or storage failure
  rolls all three back.

## Audit, privacy and retained interfaces

- Existing Admin audit filtering returns role-change events with known actor and target
  names, old role, new role and time; never return passwords or candidate details.
- Remove `GET /admin/reports/hired` and its candidate-level interface for all Admins;
  a direct request must not return candidate data. Preserve aggregate reports and old
  safe audit entries. Retain correct known historical contributor attribution after
  promotion or demotion.
- Preserve existing `/admin/access-requests` Pending/Approved/Rejected review and count.
- Existing HR candidate and resume routes continue to require HR; Admins cannot use them.
  After a role change, every deleted target session must fail subsequent requests.
