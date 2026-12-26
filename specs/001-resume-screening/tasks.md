# Tasks: Human-Controlled Resume Screening

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md), [quickstart.md](./quickstart.md), [constitution.md](../../.specify/memory/constitution.md)

**Status**: Mandatory assessment, review, search and approved UI sections are implemented.
T022–T029 (B3/B4) remain deferred. Manual UI and submission verification remain.

**Prerequisites**: Approved [spec.md](./spec.md), [plan.md](./plan.md), and
[constitution.md](../../.specify/memory/constitution.md); supporting
[research.md](./research.md), [data-model.md](./data-model.md),
[contracts/api.md](./contracts/api.md), and [quickstart.md](./quickstart.md).

**Order**: matching and its view; status/history controls; summary; search/filters;
Outdated/analysis lock; then verification.
B3 and B4 are deferred; B1 and B2 are excluded.

**Story labels**: US1 = access and openings; US2 = upload and profile review; US3 = assessment and decision; US4 = candidate search; US5 = B3 match corrections; US6 = B4 retrieval and match percentage.

**Time target**: Stop feature work by 26 December 2026, 7:30 AM IST, then run backend and
frontend tests and the build. B3/B4 remain deferred.

These are the existing rough estimates; the added concurrency protections and tests have not
been separately estimated and may require additional time.

**Tests**: Journey and security checks are included because the requirements require main-journey testing.

## Approved sidebar theme change

- [x] T056 Move personal theme controls to the responsive sidebar; preserve Admin defaults.
- [x] T057 Test and build the sidebar update and synchronize documentation. Manual responsive review remains.

## Approved Dashboard refresh

- [x] T053 Add an HR-only personal dashboard endpoint and authorization/scoping tests.
- [x] T054 Build the Signals dashboard with visible-tab polling, chart, accessible text and states.
- [x] T055 Test, build and synchronize documentation; stop for review. Manual visual review remains.

## Approved skill-search change

- [x] T049 Expand catalog, shared aliases and non-destructive conflict-reporting migration.
- [x] T050 Implement normalized search and validated, confirmation-only Gemini suggestions.
- [x] T051 Use whole-word aliases, resume evidence and ambiguous-match labels in matching and filtering.
- [x] T052 Update picker, focused tests and documentation; verify and commit.

## Admin workspace — implemented

The SQLite backup was created and integrity-checked; do not commit it. Back up again immediately
before migration if the database has changed. Execute and commit each section in order, backend
before Angular; no placeholders.

- [x] T041 Users & Roles: preserve fixed roles and HR create/activate/deactivate; test access.
  Existing backend role/deactivation tests pass; the Admin sidebar and read-only profile are
  component-tested.
- [x] T042 Jobs Management: transactional migration for attribution/archive, safe Admin job
  list, versioned archive/restore and archive/upload race tests; retain existing records.
- [x] T043 Audit Logs: append-only allowlisted events for required actions, filters, atomic
  writes and privacy/role tests. Historical events before implementation are unavailable.
- [x] T044 Overview: safe real aggregate counts and recent audit activity; test empty/error states.
- [x] T045 Reports: aggregate daily totals and per-HR activity; test personal attribution,
  personal dashboard/per-job counts, unknown history and no candidate data.
- [x] T046 System Settings: Admin-only platform theme and read-only security information;
  test browser-preference precedence and never expose secrets.
- [x] T047 Notifications: per-Admin in-app account/backoff alerts, read/unread and isolation tests.
- [x] T048 Run backend/frontend suites and build; document actual behavior and limitations,
  including migration, incomplete prior history and anything unbuilt.

## Phase 1: Setup

**Purpose**: Create the agreed Angular and FastAPI local project skeleton.

- [X] T001 [P] Create the FastAPI project skeleton and dependency manifest in `backend/app/main.py`, `backend/requirements.txt`, and `backend/tests/`. (Trace: FR1, C4, C7; Plan §3; Estimate: 10m; Check: import the app and run the backend test command.)
- [X] T002 [P] Create the Angular CLI app, `/api` development proxy, and XSRF client configuration in `frontend/angular.json`, `frontend/proxy.conf.json`, `frontend/src/app/app.config.ts`, and `frontend/package.json`. (Trace: FR1, AC4, C4; Plan §§3–5; Estimate: 10m; Check: Angular build succeeds and a relative `/api` request reaches the local backend through the proxy.)
- [X] T003 Add secret-safe local configuration and startup notes in `.env.example`, `.gitignore`, and `README.md`. (Trace: C3, C7, D3; Plan §§2, 9; Estimate: 10m; Check: `.env` is ignored, no real key is present, and the documented local files/commands match the project.)

## Phase 2: Foundational

**Purpose**: Establish persistence, sessions, and authorization before feature work.

- [X] T004 Create SQLite initialization and entities in `backend/app/db.py` and `backend/app/models.py`, following [data-model.md](./data-model.md) for the canonical constraints on `UserAccount.login_name`, `UserAccount.password_hash`, `UserAccount.role`, `UserAccount.is_active`, `Candidate.email_display`, `Candidate.email_normalized`, `Candidate.version`, `Job.min_experience_years`, `Job.max_experience_years`, `Job.requirements_revision`, `Job.version`, `JobSkill.id`, `JobSkill.job_id`, `JobSkill.normalized_name`, `JobSkill.weight`, `JobSkill.version`, `Application.candidate_id`, `Application.job_id`, `Application.status`, `Application.version`, `Application.status_changed_by`, `Application.status_changed_at`, `ApplicationStatusHistory.old_status`, `ApplicationStatusHistory.new_status`, `ApplicationStatusHistory.changed_by`, and `ApplicationStatusHistory.changed_at`. Initialize editable versions at 1. (Trace: FR1, FR2, FR3, FR6, B4, C4; Plan §§3–4; Estimate: 15m; Check: tests prove documented uniqueness, range, weight, status, and initial-version constraints.)
- [X] T005 Implement password verification, server-side sessions, active-account checks, role guards, and XSRF-cookie/header validation in `backend/app/core/security.py` and `backend/app/api/dependencies.py`, following `data-model.md` for `UserAccount.password_hash`, `UserAccount.role`, `UserAccount.is_active`, and `Session.user_id`. (Trace: FR1, AC4, C3; Plan §4; Estimate: 15m; Check: backend tests reject inactive users, wrong roles, missing sessions, and invalid XSRF headers.)

## Phase 3: User Story 1 — Manage access and openings (P1)

**Goal**: Admin provisions HR accounts; HR signs in and manages shared jobs.

**Independent test**: Seed Admin, create/activate an HR user, sign in as HR, create/edit a job, and verify Admin cannot access candidate routes.

- [X] T006 [US1] Implement login/logout/current-user and Admin HR-account routes in `backend/app/api/auth.py` and `backend/app/api/admin.py`. (Trace: FR1, AC4; Plan §§4–5; Estimate: 15m; Check: API tests cover login, add/activate/deactivate, and immediate access denial after deactivation.)
- [X] T007 [US1] Implement shared job create/edit/delete routes and validation in `backend/app/api/jobs.py`, requiring and atomically checking `expected_version` for edits and deletion. (Trace: FR2, AC1, C2; Plan §§3–5, 8; Estimate: 15m; Check: API tests cover skill/range validation, stale edit/deletion with no mutation, and reject deletion when applications exist.)
- [X] T008 [US1] Build Angular sign-in, Admin HR-user list, dashboard, and job forms in `frontend/src/app/app.ts`, `frontend/src/app/app.html`, and `frontend/src/app/app.routes.ts`. (Trace: FR1, FR2, AC1, AC4; Plan §5; Estimate: 20m; Check: browser smoke test verifies role-specific screens, shared jobs, clear save/error states, and stale-edit messaging with unsaved input retained and a Reload action.)
- [X] T009 [US1] Add the User Story 1 integration tests in `backend/tests/test_auth_admin_jobs.py`. (Trace: FR1, FR2, AC4; Plan §§4–5; Estimate: 15m; Check: run the test file and verify Admin cannot access existing HR-only routes; candidate/resume denial is verified in T019.)

**Milestone 1 — run and test**: Follow the exact Windows commands in [README.md](../../README.md). Seed Admin, add an HR account, sign in under both roles, and test job create/edit/delete. Do not proceed until the role and job checks pass.

## Phase 4: User Story 2 — Upload and review resumes (P1)

**Goal**: HR uploads a PDF, receives schema-validated details with source checks, and can correct incomplete or unverified values.

**Independent test**: Upload synthetic valid, scanned, corrupt, encrypted, oversized, and duplicate-email PDFs; review extracted fields and enter corrections.

- [X] T010 [US2] Implement PDF validation, staging/discard behavior, email identity matching, one-application-per-job enforcement, and application/resume persistence in `backend/app/api/applications.py` and `backend/app/services/pdf_processing.py`, following [data-model.md](./data-model.md) for `Candidate.email_normalized`, `Candidate.version`, `Application.candidate_id`, `Application.job_id`, `Application.version`, `Resume.application_id`, `Resume.byte_size`, `Resume.content_type`, and `Resume.extracted_text`. (Trace: FR3, FR6, AC1, AC4; Plan §§3–4, 6; Estimate: 20m; Check: API tests verify new editable records start at version 1, blocked uploads create no records and discard the new file, and allowed new-job links keep a separate resume.)
- [ ] T011 [US2] Implement pypdf text extraction, Gemini structured extraction, schema validation, retry state, and untrusted-input handling in `backend/app/services/pdf_processing.py` and `backend/app/services/extraction.py`, following [data-model.md](./data-model.md) for `ExtractionResult.name`, `ExtractionResult.email`, `ExtractionResult.phone`, `ExtractionResult.total_experience_years`, `ExtractionResult.skills`, and `ExtractionResult.experience_evidence`. (Trace: FR3, FR4, C2; Plan §§6–8; Estimate: 20m; Check: synthetic tests cover valid text, scan/no-text, malformed output, service failure, and no invented values.)
- [ ] T012 [US2] Implement code verification/source-line lookup for extracted name, email, phone, and every skill, plus correction persistence and normalized email-clash handling in `backend/app/services/evidence.py`, `backend/app/services/profile.py`, and `backend/app/api/applications.py`, following [data-model.md](./data-model.md) for `ExtractionResult.verification_states_and_source_lines`, `FieldCorrection.application_id`, `FieldCorrection.corrected_values`, `FieldCorrection.version`, `FieldCorrection.editor_id`, `Candidate.email_normalized`, and `Candidate.version`. Check the correction-state version on every save and check/update both correction-state and candidate versions atomically when email is included. (Trace: FR3, FR4, AC2, C2; Plan §§3–4, 6, 8; Estimate: 15m; Check: tests mark absent values unverified, return source lines for verified values, reject email clashes without saving or merging, and reject stale writes without partial changes.)
- [ ] T013 [US2] Build Angular upload and application-profile review/correction screens in `frontend/src/app/app.ts` and `frontend/src/app/app.html`. (Trace: FR3, FR4, AC1, AC2, C2; Plan §5; Estimate: 20m; Check: browser test displays extraction states, missing fields, verified/unverified values and source lines, manual entry, retry, clear conflict messages, and stale-save messaging while retaining input with a Reload action.)
- [ ] T014 [US2] Add upload and profile acceptance tests in `backend/tests/test_uploads.py`. (Trace: FR3, FR4, FR6, AC1, AC2, C2; Plan §§3–4, 6, 8; Estimate: 15m; Check: cover exact normalized email matching, no-email provisional profiles, same-job duplicate blocking, active-application blocking, allowed new-job linking, resume/correction preservation, and atomic stale-version rejection for details and email edits.)

T011–T014 must also implement and test the extraction-retry verified-email check: a clash
retains the application/resume, does not set or merge the email, identifies the existing
candidate, and marks old matches and summaries `Outdated`.

The upload, extraction, correction, and retry-clash behavior is implemented and tested.
T011–T014 remain open because marking earlier matches and summaries `Outdated` cannot be
implemented or tested until those records exist in T017.

**Milestone 2 — run and test**: Run FastAPI and Angular as in Milestone 1. From `backend/`, run `python -m pytest tests/test_uploads.py tests/test_profiles.py`. Use synthetic PDFs to verify accepted uploads, discarded blocked uploads, manual correction, and extraction failure recovery.

## Phase 5: User Story 3 — Assess and decide (P1)

**Goal**: HR sees one evidence-verified skill result, inclusive experience comparison, application history, and a neutral summary; only HR changes status.

**Independent test**: Upload a synthetic resume, verify exact skill evidence and experience label, change status, and confirm the status history records the HR actor and time.

- [ ] T015 [US3] Implement the single canonical matching service, using the catalog's explicit small skill-alias list, whole-word evidence checks, quote normalization, and unverified handling in `backend/app/services/matching.py` and `backend/app/services/evidence.py`, following [data-model.md](./data-model.md) for `MatchResult.application_id`, `MatchResult.job_skill_id`, `MatchResult.raw_ai_label`, `MatchResult.evidence_quote`, `MatchResult.evidence_verification_state`, `MatchResult.job_requirements_revision`, `MatchResult.matching_run_id`, `MatchResult.version`, `MatchResult.input_version_snapshot`, and `MatchResult.freshness_state`. (Trace: FR5, AC3, C2, UX1; Plan §§3, 6; Estimate: 20m; Check: verify exact skill/alias quotes, JS/JavaScript, case/spacing/line breaks, JSX, C, C++, C#, .NET and Node.js; C must not match within C++ or C#. Without readable text display `Cannot verify - no readable text` and no percentage.)
- [ ] T016 [US3] Implement inclusive experience labels, HR-only versioned status changes/history, and neutral summary generation from canonical results in `backend/app/services/experience.py`, `backend/app/services/status.py`, `backend/app/services/summary.py`, and `backend/app/api/applications.py`, following [data-model.md](./data-model.md) for `Application.status`, `Application.version`, `Application.status_changed_by`, `Application.status_changed_at`, `ApplicationStatusHistory.changed_by`, `ApplicationStatusHistory.changed_at`, `Summary.application_id`, `Summary.evidence_ids`, `Summary.job_revision`, and `Summary.input_version_snapshot`. (Trace: FR2, FR6, FR8, AC5, C2; Plan §§3–6, 8; Estimate: 20m; Check: tests cover range boundaries, Not stated/not comparable, status actor/time, stale status rejection, incomplete-summary blocking, and no AI status changes.)
- [ ] T017 [US3] Implement job requirement revisions, input-version snapshots, the per-application analysis lock, `Outdated` state for matches/scores/summaries, and explicit re-run behavior in `backend/app/services/analysis.py` and `backend/app/api/jobs.py`, following [data-model.md](./data-model.md) for `Job.requirements_revision`, `AnalysisLock.application_id`, `AnalysisLock.owner_token`, `AnalysisLock.expires_at`, `MatchResult.job_requirements_revision`, `MatchResult.input_version_snapshot`, `MatchResult.freshness_state`, `Summary.job_revision`, `Summary.input_version_snapshot`, and `Summary.state`. (Trace: FR2, FR5, FR8, B4, C2; Plan §§6, 8; Estimate: 15m; Check: changed inputs make analysis Outdated; simultaneous matching or summary requests return 409 `ANALYSIS_IN_PROGRESS`; locks release on success/failure/timeout and expired owners cannot publish.)
  The shared lock is implemented and tested. Changed in-flight outputs are saved as Outdated;
  B4 scores remain deferred.
- [ ] T018 [US3] Build Angular application review, status/history, evidence, summary, and Outdated/re-run states in `frontend/src/app/features/applications/`. (Trace: FR5, FR6, FR8, AC3, AC5, C2; Plan §§5–6, 8; Estimate: 20m; Check: browser test confirms the same canonical results appear in profile/summary/score, stale analysis is labeled until rerun, and stale saves retain input with the conflict message and Reload action.)
  Matching, status/history controls and the summary are implemented in the existing review
  screen; the earlier AI summary was manually checked. The deterministic summary needs a manual
  end-to-end check. Analysis-lock behavior has focused backend tests.
- [ ] T019 [US3] Add mandatory assessment, concurrency, and decision-control tests in `backend/tests/test_matching.py`, `backend/tests/test_experience_status_summary.py`, and `backend/tests/test_analysis_freshness.py`. (Trace: FR5, FR6, FR8, AC3–AC5, C2; Plan §§3–8; Estimate: 15m; Check: verify stale edits, cross-endpoint analysis lock exclusion, release on success/failure/timeout, expired-owner write rejection, input-change Outdated state, C/C++/C#/.NET/Node.js boundaries, unreadable-text message/no percentage, unauthorized resume denial, and decision control.)

**Milestone 3 — mandatory assessment ready**: Run `python -m pytest tests` from `backend/`, `npm test -- --watch=false` from `frontend/`, and manually complete upload → correction → matching → evidence review → summary → HR status change. Test direct unauthorized and deactivated-user requests. Confirm all mandatory checks pass before starting B3.

## Phase 6: User Story 4 — Find candidates (P1)

**Goal**: HR searches and filters without automatic removal or decision-making.

**Independent test**: Search synthetic applications using job, skill, status, and optional experience filters; clear filters and verify all unfiltered candidates return.

Skill filtering uses OR across selected catalog skills and aliases found in resume lines,
showing the evidence and marking ambiguous abbreviations unverified. Job, status, skill and
optional experience categories combine with AND; no ranking or match-all toggle.

- [X] T020 [US4] Implement application search/filter parameters in `backend/app/api/applications.py` and `backend/app/db.py`. (Trace: FR7, AC5; Plan §5; Estimate: 15m; Check: API tests cover combined filters, no-result behavior, and experience filtering off by default.)
- [ ] T021 [US4] Build Angular search/filter controls using the shared skill picker and empty/clear-filter states in `frontend/src/app/app.ts` and `frontend/src/app/app.html`. (Trace: FR7, AC5, UX1; Plan §5; Estimate: 10m plus picker integration; Check: browser test verifies all filters and confirms no candidate is hidden unless HR explicitly filters.)
  Filter controls and component tests are implemented; synthetic-data browser verification is pending.

## Phase 7: Bonus B3 — Deferred; not implemented

**Prerequisite**: All mandatory milestones and tests pass.

**Independent test**: Override a false positive and false negative; verify original AI output remains visible and corrected results never change status.

- [ ] T022 [Deferred] [US5] Implement separate versioned HR match corrections and unchanged-skill correction preservation in `backend/app/services/matching.py` and `backend/app/api/applications.py`, following [data-model.md](./data-model.md) for `MatchResult.version`, `MatchCorrection.match_result_id`, `MatchCorrection.hr_user_id`, `MatchCorrection.corrected_label`, `MatchCorrection.evidence`, `MatchCorrection.created_at`, and `MatchCorrection.version`. Atomically determine correction existence and require `expected_match_version` or `expected_correction_version` for the state found. (Trace: B3, FR5, FR6, C2; Plan §§3–4, 6, 8; Estimate: 15m; Check: a stale first-correction request is rejected even when both record versions equal 1; valid subsequent edits and unchanged-skill correction preservation work, and HR `matched` overrides require verified whole-word evidence.)
- [ ] T023 [Deferred] [US5] Add Angular match-correction controls and provenance display in `frontend/src/app/features/applications/`, reusing the shared picker where skill selection is needed. (Trace: B3, FR5, FR8, C2, UX1; Plan §§5–6, 8; Estimate: 15m plus picker integration; Check: HR can distinguish AI results from corrections, correct a result without changing status, and resolve stale edits through the conflict message and Reload action without losing input.)
- [ ] T024 [Deferred] [US5] Add B3 persistence and evidence tests in `backend/tests/test_match_corrections.py`. (Trace: B3, FR5, AC3, AC5, C2; Plan §§3–4, 6, 8; Estimate: 15m; Check: test two first-correction requests using match version 1: the first succeeds, the second returns 409 even though correction version is 1, and a fresh correction-version edit succeeds; verify no stale mutation, original output retention, evidence, and correction preservation.)

**Milestone 4 — B3 run and test**: Run `python -m pytest tests/test_match_corrections.py` and review both AI and HR values in the Angular application screen. Only proceed to B4 if B3 passes.

## Phase 8: Bonus B4 — Deferred; not implemented

**Prerequisite**: B3 passes. Start the three-hour retrieval cutoff when this phase begins.

**Independent test**: Verify per-skill retrieval uses the application’s resume and canonical matching step, check score arithmetic, sort without a cutoff, and confirm statuses remain unchanged.

- [ ] T025 [Deferred] [US6] Implement resume-aware chunking, configurable Gemini embeddings, SQLite vector persistence, and per-skill retrieval in `backend/app/services/retrieval.py` and `backend/app/models.py`, following [data-model.md](./data-model.md) for `ResumeChunk.resume_id`, `ResumeChunk.chunk_order`, `ResumeChunk.text`, `ResumeChunk.embedding_model_name`, and `ResumeChunk.embedding_vector`. (Trace: B4, FR5; Plan §§3, 6; Estimate: 25m; Check: tests confirm chunks/embeddings are isolated by application resume and retrieved passages come from that resume.)
- [ ] T026 [Deferred] [US6] Pass retrieved passages into the existing canonical matching service and implement the full-resume fallback in `backend/app/services/analysis.py`, following [data-model.md](./data-model.md) for `MatchResult.evidence_quote` and `MatchResult.matching_run_id`. (Trace: B4, FR5, FR8; Plan §§6, 8; Estimate: 20m; Check: retrieval and fallback update the same match result; if retrieval is not functional within three hours, switch to full-resume input and record the limitation.)
- [ ] T027 [Deferred] [US6] Implement positive per-skill weights, code-calculated percentages, and score sorting in `backend/app/services/scoring.py` and `backend/app/api/jobs.py`, following [data-model.md](./data-model.md) for `JobSkill.weight` and `JobSkill.version`. (Trace: B4, FR6, FR7, AC5, C2; Plan §§3–6, 8; Estimate: 15m; Check: tests verify `matched weight / total weight × 100`, atomic stale-weight rejection, recalculation, and no score-driven status change or cutoff.)
- [ ] T028 [Deferred] [US6] Integrate the existing job-picker weights with score display/sorting and decision-support disclosure in `frontend/src/app/features/jobs/` and `frontend/src/app/features/applications/`. (Trace: B4, FR7, AC5, C2, UX1; Plan §§5, 8; Estimate: 20m; Check: browser test shows calculation inputs, keeps all candidates available, displays the disclaimer, and retains unsaved weight input on a stale-version conflict with a Reload action.)
- [ ] T029 [Deferred] [US6] Add retrieval, score, fallback, and status-invariance tests in `backend/tests/test_retrieval_scoring.py`. (Trace: B4, FR5, FR6, FR8, AC5, C2; Plan §§3–6, 8; Estimate: 20m; Check: cover relevant evidence, quote verification, formula, ties, atomic stale-weight rejection, full-resume fallback, input changes during analysis marking outputs Outdated, and unchanged application status.)

**Milestone 5 — B4 run and test**: Run `python -m pytest tests/test_retrieval_scoring.py` and `npm test -- --watch=false` from `frontend/`. Manually sort all synthetic applications by score, check the calculation and evidence, and verify a low score does not change status or remove a candidate.

## Phase 9: Final Verification and Submission

- [ ] T030 Run the full synthetic-data journey, two-session stale-save test, and bad-input/authorization regression checks in `backend/tests/` and `frontend/`. (Trace: FR1–FR8, AC1–AC5, C1–C6; Plan §§3–8; Estimate: 25m; Check: two sessions read the same record version; the first edit succeeds and the second receives 409 `STALE_VERSION`, changes nothing, and shows “Someone else updated this record. Reload and try again.” with unsaved input retained and Reload offered. Exercise job edit/delete, details plus candidate email versions atomically, and status; record blocked-upload discard, field/evidence verification, Outdated analysis, and unauthorized PDF access. B3 and B4 checks are deferred.)
- [ ] T031 Complete setup, environment, database, run/test, architecture, data model, AI-tool-use, known-limitation, and incomplete-feature documentation in `README.md`. (Trace: C3, C6, D1–D3, D5–D7; Plan §§2–3, 9; Estimate: 25m; Check: follow the README from a clean local setup without relying on real personal data or a committed secret.)
- [ ] T032 Capture or document the synthetic main-workflow screenshots and verify the Git repository deliverable in `README.md`, `docs/screenshots/`, and `.gitignore`. (Trace: C1, C6–C7, D2, D4; Plan §9; Estimate: 15m; Check: capture or list the exact screens for login, job creation, upload/review, evidence, filters, and status history; verify source is tracked and `.env` is excluded.)

**Code-freeze milestone**: Stop feature work at **26 December 2026, 7:30 AM IST**, then
run the requested tests and build before submission.

## UX expansion — approved sections

The existing picker is retained. T035–T039 are implemented; manual mobile, theme contrast
and end-to-end checks remain. T030–T032 cover submission documentation and verification.

- [X] T033 Implement and test the transactional, idempotent skills catalog migration,
  explicit aliases, authenticated search/add APIs and catalog-backed job skill validation
  in `backend/app/db.py`, `backend/app/models.py`, `backend/app/schemas.py`,
  `backend/app/api/`, and `backend/tests/`. (Trace: UX1, FR2, AC4, C2, C4;
  Plan §§3–4, 7–8; Estimate: 60–120m; Check: preserve pre-existing data and versions;
  rollback ambiguous migrations; test alias search, duplicate prevention, validation,
  authorization, persistence and concurrent creation.)
- [X] T034 Implement the reusable accessible job-skill picker with explicit new-skill
  selection, type/weight controls, debounced search, keyboard navigation and errors in
  `frontend/src/app/`; use it for existing profile skill corrections, preserving original
  free-text values, and integrate candidate filtering at T021 and B3 selection at T023.
  (Trace: UX1, FR2, FR7, B3, B4; Plan §§3, 5; Estimate: 60–120m;
  Check: focused Angular and browser tests cover select/chip creation, duplicates,
  aliases, comma paste, keyboard operation and unchanged job edits.)

**Skills milestone**: Complete T033–T034; run backend tests, frontend tests and build, then
exercise create/edit using synthetic jobs. The user backs up SQLite before migration.

- [ ] T035 Build protected desktop sidebar/mobile drawer, dashboard counts and recent
  applications, job management, sequential multi-file upload and application search/review using existing
  APIs. Add links only when each section works. Check active navigation and mobile layout.
  Implemented; component tests pass. Manual mobile verification remains.
  Job Openings redesign: real job/application counts, title and required-skill filtering,
  table/details with existing edit/delete/bookmark rules and working quick links; personal theme controls are in the sidebar.
  Implemented and component-tested; manual visual verification remains.
  Multi-file queue: up to ten PDFs, sequential requests, individual outcomes and retries,
  session/leave handling, and explicit verification before retrying an unknown upload outcome.
  Implemented and component-tested; manual visual verification remains.
  Approved follow-up (not yet implemented): dedicated `/applications/:id` review with
  list/filter/scroll restoration, guarded drafts, race-safe loading, ordered sections,
  keyboard and responsive support; test navigation, restoration and candidate races.
  Check upload, job editing and feedback visibility; fix only straightforward cases.
- [x] T036 Implement per-user saved-job storage/API and page in `backend/app/`,
  `backend/tests/`, and `frontend/src/app/`. (Trace: UX3, FR2, AC4, C4; Plan §§3–5, 7;
  Estimate: 60–100m; Check: two HR accounts cannot see or change each other's bookmarks;
  shared job visibility and deletion behavior remain unchanged.)
- [ ] T037 Implement the Status page on top of T016's manual versioned status/history API
  in `frontend/src/app/`. (Trace: UX2, FR6, AC5; Plan §§4–5, 7; Estimate: 45–75m
  after T016; Check: exactly the existing seven groups, explicit HR changes, stale conflicts,
  actor/history and no scoring-based ordering or automatic moves.)
  Implemented and component-tested; manual verification remains.
- [x] T038 Implement read-only own login name and role; retain existing server-side sign-out.
- [ ] T039 Implement light/dark/system themes persisted in this browser only. Check system changes,
  desktop/mobile contrast, visible decision notice and labeled match states.
  Implemented; automated settings checks included. Manual contrast and mobile checks remain.
- [ ] T040 Sync `spec.md`, `plan.md`, `data-model.md`, `contracts/api.md`, `tasks.md`,
  `quickstart.md`, and `README.md`; run a cross-artifact consistency review and full
  relevant tests. (Trace: UX1–UX5, C5–C6, D1–D7; Plan §§3–9;
  Estimate: 45–90m; Check: compare implemented routes, fields, acceptance criteria,
  tests and explicitly recorded limitations; report every gap.)

**Scheduling note**: The Job Openings redesign was requested after the earlier 7:30 AM IST
feature freeze. Manual visual and submission checks remain.

## Requirement Traceability

| Requirement | Plan | Task(s) | Verification |
|---|---|---|---|
| UX1 | §§3–5, 7–8 | T015, T021, T023, T027–T028, T033–T034 | Migration, alias/catalog API, keyboard picker, validation and shared result tests |
| UX2 | §§3–5, 7–8 | T016, T020–T021, T035, T037 | Protected navigation, sequential uploads, seven status groups, explicit status changes |
| UX3 | §§3–5, 7 | T036 | Per-user bookmark isolation and job deletion tests |
| UX4 | §§3–5, 7 | T038 | Read-only login and role; existing sign-out |
| UX5 | §§3–5, 7–8 | T039 | Browser preference persistence; manual responsive contrast and system-theme checks |
| FR1, AC4 | §§4–5 | T004–T006, T008–T009 | Auth/Admin tests; unauthorized and deactivated-user checks |
| FR2, AC1 | §§3, 5–6, 8 | T004, T007–T009, T016–T017, T030 | Job validation, stale edit/delete, and Outdated/re-run tests |
| FR3, AC1 | §§3–4, 6, 8 | T010–T014, T030 | PDF validation, email clash, one-application-per-job, discard/preserve, and new-record version tests |
| FR4, AC2 | §§3–6, 8 | T011–T014, T030 | Schema, extraction error, field evidence/unverified, atomic correction/email version, and conflict tests |
| FR5, AC3 | §§3, 6–8 | T015, T017–T019, T022–T024, T026, T029–T030 | Whole-word alias/evidence, stale B3 edit, matching snapshot freshness, and override verification |
| FR6, AC5 | §§3–6, 8 | T010, T016–T019, T022–T024, T027, T029–T030 | Independent status/history, stale status/weight/correction, and no automated status changes |
| FR7 | §5 | T020–T021 | Combined filters, optional experience filter, empty/clear states |
| FR8, AC3, AC5 | §§3, 5–8 | T016–T019, T022–T024, T026–T030 | Neutral summary, same canonical results, stale-run Outdated state, no final decision |
| B3 | §§3–6, 8 | T022–T024, T030 | Correction persistence, provenance, evidence, first/subsequent version checks, status invariance |
| B4 | §§3, 6, 8 | T025–T030 | Retrieval, formula, stale-weight checks, sorting/no cutoff, freshness, fallback, status invariance |
| C1–C3 | §§2, 4, 6, 8 | T002–T005, T010–T014, T019, T030–T031 | Synthetic fixtures, input validation, secret scan, backend authorization |
| C4–C7 | §§2–3, 8–9 | T003–T004, T009–T019, T025–T032 | Persistence across restart, main journey including two-session stale-save verification, limitations and failure report; feature work stops at 7:30 AM IST |
| D1–D3, D5–D7 | §§3, 9 | T003, T031 | README setup, architecture/data model, AI tools, limitations |
| D4 | §9 | T032 | Screenshots or explicit capture checklist |

## Dependencies and Execution Order

### Phase Dependencies

- Setup tasks T001–T003 precede foundational work; T001 and T002 are independent and may run in parallel.
- Foundation T004–T005 blocks all user stories.
- Mandatory stories run in order: US1 → US2 → US3 → US4.
- T033–T034 are complete. T021 reuses the picker. T022–T029 are deferred; T035–T039 are implemented.
- Final verification and submission follow all implemented features. Feature freeze is 7:30 AM IST.

### Parallel Opportunities

- T001 (backend skeleton) and T002 (Angular skeleton) touch separate files and can run in parallel.
- After foundation, the planned delivery remains sequential to preserve the approved mandatory → B3 → B4 order and the single matching-result contract.

## Milestones and Run Checks

1. **M1 — Access and jobs**: Run FastAPI and Angular locally; verify seeded Admin, HR activation/deactivation, role separation, job create/edit, and protected job deletion.
2. **M2 — Upload and profile review**: Upload synthetic valid, scanned, empty, corrupt, encrypted, oversized, and duplicate-email PDFs; verify extraction/manual-entry states, source lines, correction clashes, one application per job, and resume preservation.
3. **M3 — Mandatory assessment**: Run `python -m pytest tests` from `backend/` and `npm test -- --watch=false` from `frontend/`; manually verify evidence, experience labels, Outdated/re-run behavior, filters, status history, and unauthorized file access.
4. **M4 — Search and submission**: Complete mandatory filters, final pass/fail evidence,
   README, AI-tool disclosure, limitations and screenshot instructions by the fixed deadline.

## MVP and Implementation Strategy

- **MVP**: Setup/foundation and all mandatory FR1–FR8 and AC1–AC5. Do not begin B3 until these pass.
- **Deferred**: B3 match corrections and B4 retrieval and score.
- Keep changes small and readable. Run and test each milestone before moving to the next; report failures and limitations instead of marking them complete.

**Task count**: 40 total — original 32 tasks plus eight UX expansion tasks.

**Estimated effort**: Original mandatory 5h 30m; B3 45m; B4 1h 40m target (maximum 3h before fallback); final verification/submission 1h 5m. UX expansion adds 8h 30m–15h 25m and is not included in those original estimates.

**MVP scope**: Setup, foundation, and mandatory US1–US4.  
**Format check**: Every task has a checkbox, sequential ID, applicable story label, file path, estimate, and verification check.
