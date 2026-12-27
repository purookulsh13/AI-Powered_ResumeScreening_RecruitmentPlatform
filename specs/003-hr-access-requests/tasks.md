---
description: "Implementation tasks for HR access requests"
---

# Tasks: HR Access Requests

**Branch**: `hr-insights` | **Status**: Implemented and tested; see [README](../../README.md) for limitations.

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [data-model.md](./data-model.md),
[API contracts](./contracts/api.md), [research.md](./research.md) and [quickstart.md](./quickstart.md).

**Format**: `[P]` identifies tasks that can run concurrently in different files after their
prerequisites. `[US1]`, `[US2]` and `[US3]` refer to the three specification stories.
Tests use synthetic data, existing tools and no live AI calls; no new libraries are permitted.

## Approved synthetic-demo change

- [X] Add an opt-in shared access-request limit, keep the default fail-closed proxy protection,
  and display and document the demo limitation.
- [X] Test the shared limit, storage failure, default protection and warning. Live Render
  deployment remains unverified.

## Phase 1: Setup

- [X] T001 Before any migration or backend startup that may migrate, back up the existing database configured for `backend/app/db.py` outside the repository and verify the backup's SQLite integrity; stop and report if backup or integrity verification fails. Do not expose configuration values.

## Phase 2: Foundational prerequisites

- [X] T002 Add migration tests in `backend/tests/test_auth_admin_jobs.py` using an isolated legacy database containing synthetic users, jobs, applications and audit records; verify additive, repeatable migration preserves records and legacy login.
- [X] T003 Add the migration and storage in `backend/app/db.py` and `backend/app/models.py`, implementing [data-model.md](./data-model.md) fields `AccessRequest.id`, `AccessRequest.full_name`, `AccessRequest.phone`, `AccessRequest.department`, `AccessRequest.designation`, `AccessRequest.manager_name`, `AccessRequest.manager_email`, `AccessRequest.work_email`, `AccessRequest.employee_id`, `AccessRequest.office_location`, `AccessRequest.reason`, `AccessRequest.password_hash`, `AccessRequest.status`, `AccessRequest.created_at`, `AccessRequest.decided_at`, `AccessRequest.decided_by`, `AccessRequest.approved_user_id`, `User.phone` and `User.office_location`; add nullable legacy profile fields and appropriate indexes without altering existing identities.
- [X] T004 Implement strict request, decision, Admin-profile and HR-profile input schemas in `backend/app/schemas.py`, applying [data-model.md](./data-model.md) constraints for `AccessRequest.full_name`, `AccessRequest.phone`, `AccessRequest.department`, `AccessRequest.designation`, `AccessRequest.manager_name`, `AccessRequest.manager_email`, `AccessRequest.work_email`, `AccessRequest.employee_id`, `AccessRequest.office_location`, `AccessRequest.reason`, `User.phone` and `User.office_location`, plus password/confirmation validation; reject unknown fields and never echo submitted values.
- [X] T005 Implement exact configured-domain validation and safe availability reporting in `backend/app/api/auth.py` and `backend/app/api/admin.py`; add `ALLOWED_EMAIL_DOMAINS` without values to `.env.example`, and enforce the approved rule for newly added or changed legacy work and manager emails.
- [X] T006 Extend privacy-safe audit actions in `backend/app/db.py` and `backend/app/api/admin.py` without storing applicant values, passwords, hashes, phone numbers or peer addresses; retain existing candidate-data restrictions.
- [X] T007 Implement the shared five-per-peer rolling request limiter in `backend/app/main.py` and `backend/app/db.py`, before body validation, including expired-entry cleanup and fail-closed behavior; do not trust unverified forwarding headers or log peer addresses.

## Phase 3: User Story 1 - Request HR access (P1)

**Goal**: Accept validated, rate-limited requests without revealing account existence.

**Independent test**: Submit synthetic new, duplicate, malformed and disallowed-domain
requests; verify generic duplicate responses, rate limits and denied Pending sign-in.

### Tests

- [X] T008 [P] [US1] Add tests in `backend/tests/test_access_requests.py` for required fields, password confirmation, extra role rejection, exact work/manager domains, missing configuration, duplicate work email/employee ID, identical 202 responses, five-attempt rolling limits, untrusted forwarding headers and Pending login denial.
- [X] T009 [P] [US1] Add sign-in/request-form tests in `frontend/src/app/app.spec.ts` for required and optional fields, generic success, validation, loading and error states.

### Implementation

- [X] T010 [P] [US1] Implement `POST /api/access-requests` in `backend/app/api/auth.py` with existing password hashing, atomic uniqueness checks and safe submission audit in `backend/app/db.py`; persist only a Pending hash, never confirmation or plaintext.
- [X] T011 [P] [US1] Add the typed request-form state, validation and API handling to `frontend/src/app/app.ts`, retaining the existing sign-in flow and generic response.
- [X] T012 [US1] Add the request form and responsive loading, error and success states to `frontend/src/app/app.html` and `frontend/src/styles.css`.
- [X] T013 [US1] Run the focused request tests in `backend/tests/test_access_requests.py` and `frontend/src/app/app.spec.ts`; resolve failures without weakening their assertions.

## Phase 4: User Story 2 - Review access requests (P1)

**Goal**: Admin explicitly approves or rejects requests without granting unauthorized access.

**Independent test**: Using synthetic requests, verify Admin-only tabs and confirmation,
atomic approval/rejection, cleared hashes, retry after rejection and concurrency protection.
This story depends on US1's request creation.

### Tests

- [X] T014 [P] [US2] Add tests in `backend/tests/test_access_requests.py` for Admin and HR permissions, XSRF, Pending count, response redaction, confirmation, approval/rejection, cleared hashes, repeated/concurrent decisions, duplicate races and retry after rejection.
- [X] T015 [P] [US2] Add Admin review tests in `frontend/src/app/app.spec.ts` for tabs, Pending badge, full safe details, confirmation/cancel, decisions, loading/errors and missing-domain instructions.

### Implementation

- [X] T016 [US2] Implement transactional decisions and cross-table identifier rechecks in `backend/app/db.py`, excluding the request being approved; atomically create one active HR user or reject, clear the request hash, and write privacy-safe audit events.
- [X] T017 [US2] Implement Admin-only request list/count/configuration and confirmed decision endpoints in `backend/app/api/admin.py`; remove the HR creation endpoint while preserving account listing, activation/deactivation and candidate privacy.
- [X] T018 [US2] Replace Add HR user behavior with request review, explicit verification confirmation, legacy-account display and Admin-only configuration guidance in `frontend/src/app/app.ts`.
- [X] T019 [US2] Add Pending/Approved/Rejected tabs, pending badge, request details and responsive review states in `frontend/src/app/app.html` and `frontend/src/styles.css`; retain account activation/deactivation.
- [X] T020 [US2] Run the focused review tests in `backend/tests/test_access_requests.py` and `frontend/src/app/app.spec.ts`; verify race, rollback and privacy cases.

## Phase 5: User Story 3 - Preserve and maintain HR profiles (P1)

**Goal**: Preserve legacy access and data while limiting profile editing to authorized fields.

**Independent test**: Sign in with an old login and an Admin-added email alias, check both
share backoff, then verify own-profile access, allowed edits, role denials and deactivation.
New-account checks depend on US2 approval.

### Tests

- [X] T021 [P] [US3] Add tests in `backend/tests/test_access_requests.py` for legacy login/data preservation, new-account sign-in, email/login alias conflicts, shared backoff, legacy email domain checks, scoped profile reads, allowed edits, extra-field rejection, XSRF and deactivation.
- [X] T022 [P] [US3] Add profile and legacy-account tests in `frontend/src/app/app.spec.ts` for Admin completion, preserved account controls, own-profile details and phone/location-only editing.

### Implementation

- [X] T023 [US3] Extend Admin legacy-account completion in `backend/app/api/admin.py` and `backend/app/db.py` with unique identifiers and unchanged login, password and hiring data; allow non-email updates when domains are unconfigured.
- [X] T024 [US3] Extend `backend/app/api/auth.py` and `backend/app/db.py` to resolve unique work-email aliases without ambiguous legacy logins and apply existing backoff consistently across aliases.
- [X] T025 [US3] Implement authenticated HR-only `GET` and `PATCH /api/me/hr-profile` in `backend/app/api/auth.py`, `backend/app/api/dependencies.py` and `backend/app/schemas.py`; return only the current user's details and permit only validated phone and office-location updates.
- [X] T026 [US3] Add Admin legacy-profile completion and HR own-profile editing to `frontend/src/app/app.ts`, `frontend/src/app/app.html` and `frontend/src/styles.css`, preserving existing personal analytics.
- [X] T027 [US3] Run the focused compatibility and profile tests in `backend/tests/test_access_requests.py`, `backend/tests/test_auth_admin_jobs.py` and `frontend/src/app/app.spec.ts`.

## Phase 6: Verification and delivery

- [X] T028 Update synthetic account fixtures and assertions in `backend/tests/test_auth_admin_jobs.py`, `backend/tests/test_uploads.py`, `backend/tests/test_skills.py` and `frontend/src/app/app.spec.ts` that depended on removed Admin creation; preserve their original recruitment and authorization coverage.
- [X] T029 Verify safe request/decision audit output, error logs and response redaction in `backend/tests/test_access_requests.py`, including failed operations and existing Admin candidate-privacy boundaries.
- [X] T030 Update configuration, migration, access workflow, schema, limitations and synthetic run instructions in `README.md` and `.env.example`; record the SQLite backup/journal hash-erasure limitation.
- [X] T031 Run the full backend suite in `backend/tests/`, all frontend tests in `frontend/src/app/`, and the production build from `frontend/package.json`; report exact results and failures.
- [X] T032 Perform or explicitly report uncompleted synthetic desktop/mobile checks from `specs/003-hr-access-requests/quickstart.md`, including request, review, legacy account and self-profile flows; do not run live AI.
- [X] T033 After required approvals and successful verification, inspect the diff for scope and secrets and commit the approved changes, including `specs/003-hr-access-requests/tasks.md`, on `hr-insights`; report commit ID and any incomplete checks.

## Dependencies and execution order

- Setup and backup precede any migration. Foundational tasks T002-T007 precede the stories;
  write migration tests before migration and request tests before the corresponding behavior.
- US1 precedes US2; US2 precedes the new-account portion of US3. US3's legacy tests use
  synthetic pre-existing users and can exercise compatibility independently.
- Within each story, tests marked `[P]` use separate backend and frontend files and may run
  concurrently. US1's backend request endpoint and frontend state can be developed in parallel
  after their tests; shared-file edits and dependent templates must be sequenced.
- Complete all stories before cross-cutting validation and commit. US1 is the smallest
  independently testable increment, but it is not the complete feature or a releasable
  replacement for Admin account creation until US2 and US3 also pass.

## Implementation strategy

Implement setup and foundations first, then US1, US2 and US3 in order; run each focused
suite before progressing. Finish with full tests, build, synthetic manual checks and
documentation. Follow the user's phase-approval rule; do not treat this task list as
authorization to begin coding until it is approved.
