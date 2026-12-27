# Data Model: HR Access Requests

This design is approved; migration and verification status are tracked in [tasks.md](./tasks.md).

## Common validation

The following apply on the server; the UI mirrors them for feedback. The first four rules
were confirmed by the user; the other bounds below were approved with the plan.

- New passwords: 12–128 characters; confirmation must match exactly. Existing passwords are
  unchanged. Do not trim or normalize a password.
- Phone: 7–15 digits, with common formatting such as spaces, `+`, parentheses, hyphens or
  periods; at most 40 characters. A phone is required on a request and on self-service edit.
- Full name, department, designation and manager name: trimmed, nonblank, at most 200 characters.
- Employee ID: trimmed and nonblank, at most 100 characters; compare using case-insensitive
  normalization while preserving entered display text.
- Work and manager email: trimmed, syntactically valid single addresses, at most 254 characters;
  compare work-email identifiers case-insensitively. For requests, both domains must exactly
  match a configured domain, ignoring case. No implicit subdomains.
- Office location: optional, at most 200 characters. Reason: optional, at most 2,000 characters.
  Treat blank optional input as unset; reject control characters in non-password text.
- Apply the same domain check when Admin adds or changes a legacy work or manager email. Existing
  stored email values are not rewritten; Admin can still update non-email fields when the
  domain list is unavailable.

## HR access request

| Entity.field | Constraint / meaning |
|---|---|
| `AccessRequest.id` | Opaque server-generated unique ID. |
| `AccessRequest.full_name`, `phone`, `department`, `designation`, `manager_name`, `manager_email` | Required validated applicant details as defined above. |
| `AccessRequest.work_email`, `employee_id` | Required display values with normalized lookup keys; reserved while Pending. |
| `AccessRequest.office_location`, `reason` | Optional validated text; retained for Admin review. |
| `AccessRequest.password_hash` | Required while Pending; null after either decision. Never returned, logged or audited. |
| `AccessRequest.status` | Exactly Pending, Approved or Rejected. |
| `AccessRequest.created_at`, `decided_at`, `decided_by` | Creation time; nullable decision time and Admin actor until decided. |
| `AccessRequest.approved_user_id` | Null unless approved; references the one created HR account. |

Pending → Approved or Pending → Rejected is the only decision transition. A rejected or
approved record cannot be decided again. Clear the request hash within the decision
transaction; rejected non-password details remain for the Admin tab. Prior backups and SQLite
journals may retain old hash bytes; clearing the live field is not forensic erasure.

## HR user and profile

Existing `User.id`, `login_name`, `password_hash`, role, activation and recruitment
relationships remain unchanged. Add nullable profile values corresponding to the request
fields; `User.real_name` already exists. Approved accounts receive their validated submitted
details and use work email as their login. Existing accounts keep their original login; an
Admin may add a unique email alias and complete missing profile values. No legacy values are
invented. HR self-service may update only `User.phone` and `User.office_location`.

Work email and employee ID are unique across existing HR accounts, including inactive accounts,
and Pending requests. Rejected requests release their reservations. An email alias must not
conflict with another user's login identifier, including Admin. Use normalized keys, constraints
where practical and `BEGIN IMMEDIATE` rechecks for cross-table conflicts. Never automatically
merge or rename legacy accounts. Preserve exact legacy login precedence when resolving sign-in.

## Request-rate entry

Store peer address and attempt timestamp only for the rolling ten-minute request limit; record
each submission before validation, including duplicates. Remove expired entries and never
include peer addresses in audit metadata or application logs. If a trustworthy peer address
is unavailable, reject the submission rather than bypassing the limit.

## Audit event

Extend the existing action allowlist for request submission and decisions using only opaque
target IDs, actor when known, action and time. No passwords, hashes, phone numbers, manager
emails, reasons or other arbitrary applicant fields are stored in audit metadata. A decision,
account creation and its audit entries succeed or roll back together.
