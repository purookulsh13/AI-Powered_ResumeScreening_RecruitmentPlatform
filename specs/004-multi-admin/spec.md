# Feature Specification: Multiple Administrators

**Feature Branch**: `multi-admin`

**Created**: 2026-12-27

**Status**: Implemented and automatically tested; synthetic desktop/mobile checks remain pending.

**Input**: Allow multiple Admins with role changes, session revocation, audit history,
account safeguards and a refreshed Users & Roles view.

This feature supersedes the Admin candidate-level hired-list exception in
[Admin workspace refresh](../002-admin-workspace-refresh/spec.md). It retains aggregate
reports and the access-request history in [HR access requests](../003-hr-access-requests/spec.md).

## User Scenarios & Testing

### User Story 1 - Change a user's role (Priority: P1)

An Admin can promote an active HR user or return another Admin to the HR role after
confirming the effect and providing the acting Admin's password.

**Why this priority**: The organization needs more than one administrator without adding
custom roles or granting candidate access to Admins.

**Independent Test**: Promote an active synthetic HR user, verify their new permissions and
ended sessions, then have another Admin return them to HR and verify the resulting access.

**Acceptance Scenarios**:

1. **Given** an active HR user, **When** an Admin selects **Make admin**, sees the effect,
   confirms and supplies their own valid password, **Then** the user's only role becomes Admin.
2. **Given** an HR user is inactive, **When** an Admin attempts to promote them, **Then** the
   change is denied and the account remains unchanged.
3. **Given** another Admin, **When** an Admin selects **Remove admin**, sees the effect,
   confirms and supplies their own valid password, **Then** the target's only role becomes HR.
4. **Given** an incorrect password or cancelled confirmation, **When** a role change is
   attempted, **Then** no role, session or successful role-change audit event is changed.
5. **Given** a successful role change, **When** the target next uses any existing session,
   **Then** it is no longer valid and the user must sign in again under their current role.
6. **Given** a role change, **When** historical records are inspected, **Then** existing names,
   ownership, activity, applications and audit history remain intact.

### User Story 2 - Protect administrator access (Priority: P1)

Admins can manage other accounts without locking out the platform or granting themselves
unintended candidate access.

**Why this priority**: Role and activation changes must remain safe even when Admins act
concurrently.

**Independent Test**: Attempt self-removal, self-deactivation and simultaneous changes
against synthetic Admin accounts, then check active Admins and access permissions.

**Acceptance Scenarios**:

1. **Given** an Admin acts on their own account, **When** they attempt **Remove admin** or
   deactivation, **Then** the server denies the action and preserves the account.
2. **Given** a change would leave no active Admin, **When** it is attempted, **Then** the
   server denies it and leaves account state unchanged.
3. **Given** two Admins act at the same time, **When** their competing changes could
   otherwise remove or deactivate all active Admins, **Then** the server handles them
   atomically and at least one active Admin remains.
4. **Given** an Admin wants to change another Admin's active state, **When** they confirm
   deactivation or reactivate the account, **Then** the change is allowed only if the
   active-Admin safeguard still holds. Existing account activation confirmation behavior
   is retained.
5. **Given** any Admin, **When** they attempt to access a candidate profile, candidate-level
   hired list, resume, candidate search, evidence or summary, **Then** the server denies
   access. Aggregated reports remain available without candidate-level details.
6. **Given** an HR user or unauthenticated visitor, **When** they attempt an Admin-only
   action, **Then** the server denies it without changing data.

### User Story 3 - Find users and review changes (Priority: P1)

An Admin can find accounts and access requests, take available actions and understand
role-change history.

**Why this priority**: Clear account states and an audit trail make role administration
usable and accountable.

**Independent Test**: Use synthetic accounts and requests to exercise the tabs and action
menu, then inspect the audit entry from each successful role change.

**Acceptance Scenarios**:

1. **Given** Users & Roles, **When** an Admin switches between **All**, **Admins**, **HR**
   and **Pending**, **Then** each view shows the corresponding accounts or pending
   requests, with role badges for accounts and an actions menu where actions are available.
2. **Given** existing access-request history, **When** an Admin opens the request area,
   **Then** Pending, Approved and Rejected requests remain accessible, including the
   pending count and existing decision controls.
3. **Given** a successful role change, **When** an Admin views the audit history, **Then**
   it identifies the acting Admin, target user, old role, new role and time without exposing
   passwords or candidate details.
4. **Given** desktop or mobile display, **When** an Admin opens Users & Roles, **Then** it
   uses the existing theme and presents readable actions, loading, empty and error states.

### Edge Cases

- An Admin may not remove or deactivate their own account, even through a direct request.
- Concurrent demotion or deactivation must never leave zero active Admins; authorization
  and account state must remain valid when a change is committed.
- An inactive HR account cannot be promoted. An existing inactive Admin remains inactive
  unless another Admin reactivates them; no new account is created for a role change.
- A wrong password, cancelled confirmation, stale state or failed audit write must not
  produce a partial role change or terminate the target's sessions.
- All target sessions end on a successful role change, including sessions on other devices;
  the acting Admin's sessions are not ended merely because they changed another user's role.
- A demoted Admin gains only the existing HR role and its access; an Admin has no HR role
  or candidate/resume access at the same time.
- Audit and account history must retain known names and attribution through role changes;
  unknown historical information is not invented.
- Preserve request history and do not expose passwords, password hashes, candidate details
  or private resume contents in role-change audit entries.

## Requirements

### Functional Requirements

- **FR-001**: An account has exactly one role: Admin or HR. Do not add custom permissions.
- **FR-002**: Allow an Admin to promote only an active HR user and to return another Admin
  to HR, after an effect-specific confirmation and verification of the acting Admin's password.
- **FR-003**: Deny self-demotion and self-deactivation on the server. Allow confirmation-based
  deactivation and reactivation of other Admin accounts while enforcing the active-Admin rule.
- **FR-004**: Guarantee at least one active Admin remains, including under concurrent role
  and activation changes; authorization and state checks must be enforced atomically.
- **FR-005**: Immediately end all sessions of a user whose role changes successfully.
- **FR-006**: Preserve users' names, existing records, ownership and historical attribution
  across promotion, demotion, activation and deactivation.
- **FR-007**: Deny all Admins candidate-level and resume access on the server. Remove the
  existing candidate-level hired-list view and direct access; retain non-candidate aggregate reports.
- **FR-008**: Record every successful role change with actor, target, previous role, new role
  and time. Do not record passwords, hashes or candidate data in role-change audit details.
- **FR-009**: Provide **All**, **Admins**, **HR** and **Pending** tabs, account role badges
  and an actions menu using the existing theme; preserve Approved and Rejected request history,
  pending counts and request decisions.
- **FR-010**: Retain server-side authorization, safe error feedback, existing account
  activation confirmation and accessible loading, empty and error states.
- **FR-011**: Use no new libraries. Use synthetic data for verification. Run tests covering
  permissions, self-removal, the last Admin, concurrent removal and session termination,
  plus the existing tests and frontend build.
- **FR-012**: Update relevant specifications and the README to describe implemented behavior
  and honestly identify any incomplete or unverified work.

### Key Entities

- **User account**: An existing account with one role, an active state, identity and sessions.
- **Access request**: A pending, approved or rejected HR access request; role management does
  not erase its history.
- **Role-change audit event**: A record of the actor, target, old role, new role and time.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All tested valid promotions and demotions produce the requested single role,
  end all target sessions and preserve existing identity and history.
- **SC-002**: All tested inactive-HR promotions, incorrect passwords, self-removals and
  self-deactivations are denied without partial changes.
- **SC-003**: All tested concurrent role and activation changes leave at least one active
  Admin, including competing attempts by two Admins.
- **SC-004**: All tested Admin candidate and resume routes are denied, while aggregate
  reports and authorized HR workflows remain available.
- **SC-005**: All tested successful role changes have an audit event with the required actor,
  target, old role, new role and time and no password or candidate data.
- **SC-006**: The four requested tabs and existing request-history views work for the tested
  synthetic accounts and remain readable on tested desktop and mobile layouts.

## Assumptions

- Existing HR and Admin roles retain their current permissions except for removal of the
  Admin candidate-level hired-list exception.
- Admins can deactivate or reactivate other Admins with confirmation; password verification
  is required for role changes, while existing activation confirmation behavior is retained.
- Approved and Rejected access requests remain available within the request area alongside
  the new top-level account tabs.
- Existing local data and historical records must be preserved; no new libraries, email
  notification or public deployment are included.
