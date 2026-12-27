# Data Model: Multiple Administrators

Implemented using the existing schema; no migration is required. Existing records remain intact.

## User account

| Entity.field | Constraint / meaning |
|---|---|
| `User.id` | Existing stable identity; never replaced during role changes. |
| `User.role` | Exactly `admin` or `hr`; each user has one role. |
| `User.is_active` | Existing boolean state; the acting Admin cannot deactivate themselves. |
| `User.password_hash` | Existing hash; verify the acting Admin's password without returning, logging or auditing it. |
| `User.real_name`, `login_name` | Existing values, preserved through role or active-state changes. |

Transitions: active HR → Admin; another Admin → HR; activate/deactivate another account.
Promotion of inactive HR, self-demotion and self-deactivation are denied. A role change
does not itself change activation. At least one active Admin must remain after every
committed transition, even when operations compete.

## Session

| Entity.field | Constraint / meaning |
|---|---|
| `Session.user_id` | Existing user association; all sessions for the role-change target are deleted on success. |
| `Session.id`, `expires_at` | Presented acting session must still be valid inside the state-change transaction. |

No target session is deleted when confirmation, password verification, authorization,
state validation or audit writing fails. A deactivated user's existing sessions remain
subject to the current active-account check. Previously authorized in-flight responses
cannot be recalled; new requests after the role-change commit must not use deleted sessions.

## Role-change audit event

| Entity.field | Constraint / meaning |
|---|---|
| `AuditEvent.actor_user_id` | Acting Admin's stable user ID. |
| `AuditEvent.target_id` | Target user's stable ID, with target type `user`. |
| `AuditEvent.action` | A new allowlisted role-change action. |
| `AuditEvent.changes_json` | Exactly the old and new role from the two permitted values. |
| `AuditEvent.created_at` | Existing UTC event timestamp. |

Role change, session deletion and event insertion commit or roll back together. The
display resolves known actor and target names through existing users and shows old role,
new role and time. Never include a password, hash or candidate information in the event.
Retain all existing audit rows, including historical hired-list-view events.

## Existing HR activity and requests

Jobs, applications, reviews, status history and access requests retain their user links.
Aggregate reports include known current/former HR contributors even after promotion;
unattributed records remain unknown. No candidate-level report is available to Admins.
Pending, Approved and Rejected access requests remain intact and visible in the request area.
