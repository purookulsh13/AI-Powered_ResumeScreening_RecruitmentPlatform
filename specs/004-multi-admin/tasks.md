---
description: "Implementation tasks for multiple administrators"
---

# Tasks: Multiple Administrators

**Branch**: `multi-admin` | **Status**: Implemented and automatically verified; manual desktop/mobile checks remain pending.

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md),
[data-model.md](./data-model.md), [API contract](./contracts/api.md) and
[quickstart.md](./quickstart.md).

Tests use synthetic data and existing libraries. Task approval is required before code.
The specification-quality checklist's outcome item remains unchecked until verification.

## Phase 1: Setup

- [x] T001 Mark the conflicting hired-list exception and account-management descriptions as superseded by the approved but not-yet-implemented feature in `specs/001-resume-screening/spec.md`, `specs/002-admin-workspace-refresh/spec.md` and `specs/003-hr-access-requests/spec.md` before code changes; do not claim the feature is already built.
- [x] T002 Use isolated synthetic test databases for `backend/tests/`; before any startup or migration against an existing database, follow the external verified-backup instructions in `README.md`. If a schema migration becomes necessary, stop and obtain approval for the plan change first.

## Phase 2: Foundational safeguards

- [x] T003 Add focused authentication tests in `backend/tests/test_auth_admin_jobs.py` for acting-account password verification, shared login-name/email backoff, blocked attempts and absence of password values in responses or logs.
- [x] T004 Refactor shared password-verification/backoff logic in `backend/app/db.py` without nested transactions or new sessions; preserve existing login behavior and apply [data-model.md](./data-model.md) constraint `User.password_hash`.
- [x] T005 Add strict role-change and active-state request validation in `backend/app/schemas.py`, following [data-model.md](./data-model.md) constraints `User.role`, `User.is_active` and `User.password_hash`, and the confirmation and unknown-field rules in `contracts/api.md`.
- [x] T006 Add regression tests in `backend/tests/test_auth_admin_jobs.py` and `frontend/src/app/app.spec.ts` that require the candidate-level Admin hired list to be unavailable while aggregate reports and historical safe audit entries remain.
- [x] T007 Remove the candidate-level hired-list endpoint and implementation from `backend/app/api/admin.py` and `backend/app/db.py`, and remove its UI and request state from `frontend/src/app/app.html` and `frontend/src/app/app.ts`; retain non-candidate aggregates and existing audit history.

## Phase 3: User Story 1 - Change a user's role (P1)

**Goal**: Promote or demote a user with verified acting-Admin credentials, atomic audit
and immediate target-session termination.

**Independent test**: With synthetic accounts, promote an active HR user, check session
termination and Admin/HR permissions, then demote them and verify preserved identity.

### Tests

- [x] T008 [US1] Add role endpoint tests in `backend/tests/test_auth_admin_jobs.py` for active-HR promotion, demotion, strict inputs, acting versus target password, XSRF, authentication failures, inactive HR, unchanged role and safe errors.
- [x] T009 [US1] Add tests in `backend/tests/test_auth_admin_jobs.py` for all target sessions ending after success, acting-session preservation, actor session/role/password-hash changes during reauthentication, and audit-failure rollback without partial changes.
- [x] T010 [US1] Add tests in `backend/tests/test_auth_admin_jobs.py` for role-change audit actor, target, old role, new role and timestamp, preserved known names/history, and no password, hash or candidate leakage.

### Implementation

- [x] T011 [US1] Extend the audit allowlist and readable audit formatting in `backend/app/db.py` and `frontend/src/app/app.ts`, implementing [data-model.md](./data-model.md) constraints `AuditEvent.actor_user_id`, `AuditEvent.target_id`, `AuditEvent.action`, `AuditEvent.changes_json` and `AuditEvent.created_at`; preserve existing audit rows and filters.
- [x] T012 [US1] Implement atomic role changes in `backend/app/db.py`, following [data-model.md](./data-model.md) constraints `User.id`, `User.role`, `User.is_active`, `User.password_hash`, `User.real_name`, `User.login_name`, `Session.user_id`, `Session.id`, `Session.expires_at`, `AuditEvent.actor_user_id`, `AuditEvent.target_id`, `AuditEvent.action`, `AuditEvent.changes_json` and `AuditEvent.created_at`; recheck actor session, verified password hash, target, self and active-Admin invariant within the transaction, and commit target-session deletion and audit together.
- [x] T013 [US1] Add `PATCH /api/admin/users/{id}/role` in `backend/app/api/admin.py` using the existing authorization and XSRF protections, shared backoff and strict response/error contract in `contracts/api.md`.
- [x] T014 [US1] Run the focused role, authentication, session and audit tests in `backend/tests/test_auth_admin_jobs.py`; correct failures without weakening checks.

## Phase 4: User Story 2 - Protect administrator access (P1)

**Goal**: Enforce self-protection, the last-active-Admin invariant and privacy under
direct and competing account-management requests.

**Independent test**: With two synthetic Admin sessions, race removal/deactivation and
verify that at least one active Admin remains and candidate endpoints remain inaccessible.

### Tests

- [x] T015 [US2] Add tests in `backend/tests/test_auth_admin_jobs.py` for self-demotion/deactivation, last-Admin denial, other-Admin activation/deactivation, inactive targets, direct compatibility-route bypass attempts and revoked or demoted actors.
- [x] T016 [US2] Add synchronized competing two-Admin demotion and mixed demotion/deactivation tests in `backend/tests/test_auth_admin_jobs.py`; assert final active-Admin count, permitted outcomes, target sessions and audit records.
- [x] T017 [US2] Add attribution and privacy regressions in `backend/tests/test_auth_admin_jobs.py` for current/former HR contributors, known hires, unknown attribution, denied candidate/resume routes and unchanged aggregate-only reports.

### Implementation

- [x] T018 [US2] Extend serialized activation changes in `backend/app/db.py` and `backend/app/api/admin.py`, applying [data-model.md](./data-model.md) constraints `User.id`, `User.role`, `User.is_active`, `User.real_name`, `User.login_name`, `Session.id` and `Session.expires_at`; protect every compatible activation route against self-deactivation, stale actor authorization and loss of the last active Admin.
- [x] T019 [US2] Correct aggregate contributor and known-hire attribution in `backend/app/db.py` and its labels in `frontend/src/app/app.html` so promotion does not erase or falsely anonymize known historical HR activity; do not expose candidate-level details.
- [x] T020 [US2] Run focused concurrency, activation, attribution and candidate-privacy tests in `backend/tests/test_auth_admin_jobs.py`.

## Phase 5: User Story 3 - Find users and review changes (P1)

**Goal**: Present the requested tabs, safe role actions and request history in the
existing theme, with readable role-change audit entries.

**Independent test**: With synthetic accounts and requests, exercise all account tabs,
approval-history views, masked confirmation, actions and audit display on desktop/mobile.

### Tests

- [x] T021 [P] [US3] Add component tests in `frontend/src/app/app.spec.ts` for All/Admins/HR/Pending tabs, role badges, action availability, self/inactive guards, request history, pending count and loading/empty/error states.
- [x] T022 [US3] Add component tests in `frontend/src/app/app.spec.ts` for effect-specific masked password confirmation, cancel/error/success/sign-out cleanup, role updates, existing activation confirmation and role-change audit text.
- [x] T023 [P] [US3] Add unified account-list authorization and output-shape tests in `backend/tests/test_auth_admin_jobs.py`, including Admin and HR accounts, names, active state, last activity and absence of credentials.

### Implementation

- [x] T024 [US3] Implement `GET /api/admin/users` and `PATCH /api/admin/users/{id}/active` in `backend/app/api/admin.py` using existing safe account data and the atomic activation helper; preserve the HR detail and request interfaces described in `contracts/api.md`.
- [x] T025 [US3] Add typed account-list, tabs, actions, confirmation/password state and API handling to `frontend/src/app/app.ts`; clear password state on cancel, failure, success and sign-out.
- [x] T026 [US3] Add responsive role badges, action menus and a masked effect-specific confirmation to `frontend/src/app/app.html` and `frontend/src/styles.css`; retain Pending/Approved/Rejected request history, existing theme and accessible feedback.
- [x] T027 [US3] Run focused account-list and component tests in `backend/tests/test_auth_admin_jobs.py` and `frontend/src/app/app.spec.ts`; verify stale responses cannot expose outdated account state.

## Phase 6: Verification and delivery

- [x] T028 Update `README.md`, `specs/001-resume-screening/data-model.md`, `specs/001-resume-screening/contracts/api.md` and affected `specs/003-hr-access-requests/contracts/api.md` to reflect actual implemented behavior, removed candidate-level access, preserved histories and verified limitations.
- [x] T029 Run the full backend suite, full frontend tests and production build using `specs/004-multi-admin/quickstart.md`; record exact results and warnings in `README.md` and `specs/004-multi-admin/tasks.md`.
- [ ] T030 Perform synthetic desktop/mobile checks in `specs/004-multi-admin/quickstart.md` if an isolated environment is available; explicitly report any unperformed manual checks without implying they passed.
- [x] T031 Update implementation status in `specs/004-multi-admin/spec.md`, `specs/004-multi-admin/plan.md` and `specs/004-multi-admin/checklists/requirements.md` only after verifying the corresponding outcomes; keep unresolved items visible.
- [x] T032 Inspect the final diff and commit only approved feature files on `multi-admin`, preserving unrelated presentation edits; include the required commit trailer and report the commit ID and verification results.

Automated verification: 151 backend tests and 76 frontend tests passed; the production
build passed with initial-bundle and component-CSS budget warnings. Pytest reported a
Starlette/httpx deprecation warning. The synthetic browser preview did not complete its
mocked sign-in; desktop/mobile and end-to-end manual checks remain unverified.

## Dependencies and execution order

- Complete setup before touching code or opening an existing database.
- Foundation tests precede their implementation. Remove the candidate-level Admin list
  before introducing additional Admin accounts.
- US1 establishes atomic role changes; US2 extends the same safeguards to activation and
  tests competing transitions. US3 consumes the protected endpoints and retains request history.
- Within each story, add the specified failing tests before implementation, then run its
  focused tests. Shared-file changes are sequential; do not parallelize edits to the same file.
- T028-T032 follow completion of all stories. T031 must not mark unverified outcomes complete.

## Parallel opportunities

- After US2, T021 and T023 can be prepared in parallel because they edit different test
  files. T022 shares the frontend test file with T021 and must follow it.
- Once the relevant API contracts and backend work are stable, independent documentation
  review can also proceed separately. Integrate and validate before final checks.

## Implementation strategy

Start with the safety foundations and US1, but do not treat US1 alone as a releasable
replacement: US2's concurrent activation safeguards and US3's interface are mandatory.
Finish all stories, run the requested checks, report limitations and commit only the
approved feature scope.
