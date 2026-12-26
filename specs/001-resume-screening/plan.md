# Implementation Plan: Human-Controlled Resume Screening

**Branch**: `hr-insights` | **Plan date**: 2026-12-27
**Spec**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

**Status**: Admin workspace implemented and automatically tested; manual UI verification remains.

## HR insights — sections 1–2 implemented; sections 3–4 not built

The approved change permits matching incomplete profiles, adds an opt-in weighted review order
without B4 retrieval, and plans the narrowly scoped Admin hired-list privacy exception. Sections
1–2 are implemented; older baseline descriptions below do not imply sections 3–4 are built.

1. **Automatic matching and manual reason**: After a successful upload commits, run the
   canonical matcher on readable resume text before completing that upload's response.
   The existing queue waits for each upload and match before the next file; independent queues
   can run concurrently. Expose a distinct matching outcome and retry path without rolling back
   the application on analysis failure. Keep the existing per-application analysis lock,
   snapshot checks and correction preservation. Permit readable-text matching on incomplete
   profiles; retain the completeness requirement for summaries. Derive the three must-have
   labels from current results as specified, showing evidence and the experience label.
   Add confirmed Not Proceeding transitions with an HR-only historical reason.
2. **Per-job review order and vacancies**: Calculate the specified weighted fraction in code
   from current canonical results, showing the inputs and equal ties. Default the control off,
   retain every application, and separate missing, stale and unverified results. Never use the
   result as a hiring decision or alter status. Add nullable, positive vacancy counts to
   versioned job create/edit and migrate existing rows without inventing a value. No RAG.
3. **My Profile**: Record one explicit review per HR user/application, then extend personal
   analytics and the existing profile to display owned upload, status-change, created-job,
   review-pending and recent-activity data. Do not assign unknown history to anyone.
4. **Admin insights**: Return per-HR aggregates, per-job hired/vacancy counts and a separate
   current-hired list with exactly the five approved fields. Add a privacy-safe audit event for
   every successful list view; fail closed if the view cannot be audited. Existing candidate
   profiles, resumes, skills, evidence and status mutations remain unavailable to Admin.

Before any schema migration, create and integrity-check a SQLite backup outside the repository.
Preserve legacy data, nullable attribution and pre-existing reasons; do not reconstruct unknown
history. Use the existing stack and authorization patterns. For each numbered section, implement
backend then UI, test the affected behavior and permissions, report results, and stop for review
before beginning the next section.

## Approved sidebar theme change — implemented

Move personal light/dark and system controls to the HR and Admin sidebar, remove the HR
Settings section and Job Openings toggle, and retain the Admin platform-default setting.
Use an accessible moon-style switch, preserve browser preference behavior and make the sidebar
single-column and usable at desktop and mobile widths. Test theme persistence and both roles.

## Approved Dashboard refresh — implemented

On `ui-refresh`, add an HR-authorized `GET /api/dashboard` using existing personal attribution
and profile data, without changing existing endpoints or the database. Build an Angular
component and RxJS HTTP service with Signals state, a Chart.js status chart and accessible
text, visibility-aware 30-second polling, skeletons and retry states. Preserve existing
review navigation, status behavior, theme and decision-support notice. Test authorization,
personal scoping, state transitions and polling. Broader screen-by-screen refresh remains
deferred; the separately approved sidebar and in-place review changes are implemented.

## Approved skill-search and evidence change — implemented

Back up SQLite before changes. Add categories and shared aliases while preserving existing IDs
and job links; stop and report conflicting legacy identities rather than merging them. Extend
catalog search, a strictly validated backend-only Gemini fallback, and explicit confirmation in
the existing picker. Reuse catalog aliases for whole-word matching and resume-evidence filtering,
including unverified ambiguous abbreviations. Add focused migration, API, matching and picker
tests; update documentation without new dependencies.

## Admin workspace expansion — approved

Implement the approved scope in [spec.md](./spec.md) in the stated order.
Keep FastAPI, Angular, SQLite, existing database-layer patterns and local PDF storage; no new
libraries. Preserve existing records with idempotent initialization and an integrity-checked
SQLite backup before migration. Column alterations are transactional; schema creation runs
separately. The existing backup is not a migration.

- Add nullable job-creator and application-uploader references for future attribution and an
  archive flag/versioned Admin action. Preserve historical unknown attribution; never invent it.
  Check archive state again inside the upload commit transaction to handle concurrent archiving.
- Add append-only audit events with allowlisted, structured non-personal changes, opaque target
  IDs, nullable unknown actor and UTC time. Record relevant successful mutations atomically
  with their audit entries. Failed-login audit writes must persist with the backoff update;
  never store submitted login text for an unknown account. Audit coverage starts when built.
- Add platform theme configuration and per-Admin in-app notifications/read state. Return only
  safe settings and strictly scoped aggregates. Apply the default theme only when a browser has
  no personal preference, without exposing Admin settings to HR.
- Scope HR dashboard and per-job aggregate counts to the signed-in creator/uploader and label
  them as personal. Leave the existing shared job and application lists available; unknown
  historical attribution is excluded from personal counts, not assigned to a user.
- Implement Admin-only response schemas and queries that whitelist permitted job fields,
  aggregate counts and safe events. Never serialize applicant/profile/resume data or job skill
  names to Admin. Candidate routes remain HR-only; Admin routes and settings remain Admin-only.
- Build and commit in order: Users & Roles; Jobs Management; Audit Logs; Overview; Reports;
  System Settings; Notifications. For each, implement backend first, then Angular, with focused
  tests before its commit. Earlier steps have no audit coverage until Audit Logs is built;
  do not imply otherwise. Finish with full tests, build and an honest limitations report.
- Test unauthorized routes, redaction including free-text injection, archive/upload races,
  idempotent migration, existing data retention, correct aggregates and per-Admin read state.
  Show no placeholder sidebar sections or fabricated data.

## 1. Summary

Deliver a local application in which HR users create job openings, upload and review PDF
resumes, compare skills and experience with verifiable evidence, search applications, and
make status decisions themselves. The approved implementation uses Angular, FastAPI, SQLite,
private local PDF storage, and the Gemini API. Required extraction, matching, evidence checks,
and summaries remain distinct from human decisions. B3 and B4 remain deferred.

## 2. Technical Context and Constitution Check

**Language/Version**: Observed on 2026-12-25: Python 3.12.4, system Node.js 20.15.1, and npm
10.7.0. Angular CLI was not installed on PATH. Use Angular 21.2.28 with project-local
Node.js 22.24.0; the system Node version is not changed. Angular 21 requires Node.js
20.19+ or 22.12+.
**Primary Dependencies**: Angular CLI, FastAPI, pypdf, Gemini API client, pytest.  
**Storage**: SQLite and a private local PDF directory.  
**Testing**: pytest, Angular CLI tests, Angular production build, synthetic end-to-end journeys.  
**Target Platform**: Local execution on the user’s machine.  
**Project Type**: Web application with a browser UI and local backend.  
**Performance Goals**: No numeric performance target was approved.  
**Constraints**: 20 MB PDF limit; synthetic data only; backend-enforced authorization; no
committed secrets; no OCR; local-only operation; coding target ends 26 December 2026, 8:00 AM
IST; submission deadline is 26 December 2026, 12:00 PM IST.  
**Scale/Scope**: Assessment-sized shared HR workspace; no multi-tenant/public hosting scope.

### Constitution gate

| Principle or constraint | Plan alignment |
|---|---|
| Approved scope and approval | Implement mandatory FRs and ACs and the approved sections; B3 and B4 are deferred. |
| Human-controlled decisions | AI does not reject, shortlist, hire, change status, or supply a final ranking. |
| Verified evidence and untrusted resumes | Resume content is untrusted data; evidence is checked against its source before it is shown as verified. |
| Privacy and security | Backend authorization covers candidate records and PDFs; secrets stay backend-only; synthetic data only. |
| Simplicity and honest delivery | Local stack, explicit failure states, milestone checks, and reported limitations. |
| Fixed technology and data constraints | Angular only, FastAPI, SQLite, Gemini API, local execution. |

**Gate result**: The implemented baseline passes. HR insights is approved; its suggested order
is not a final hiring ranking, and its limited Admin data exception applies only as specified.
B1 and B2 are excluded; B3 and B4 retrieval remain
deferred and are not implemented.

## 3. Architecture and Project Structure

```text
HR/Admin browser
       |
       | same-origin local UI/API requests; authenticated session
       v
Angular UI       <---->  FastAPI application
                              |        |
                              |        +---- private local PDF directory
                              |        |
                              +------------- SQLite (users, jobs, applications,
                              |              resumes, corrections, matches,
                              |              summaries, and optional chunks/vectors)
                              |
                              +---- Gemini API (extraction, matching,
                                           and optional B4 embeddings)
```

The Angular development server proxies relative `/api` requests to FastAPI. The browser
therefore uses same-origin calls rather than permissive cross-origin access. FastAPI alone
accesses SQLite, stored PDFs, and Gemini credentials. Resume text and retrieved passages are
sent to Gemini when an approved AI operation uses them; PDFs and derived data otherwise remain
local. Public deployment and public signup are excluded.

The approved development proxy forwards `/api` to `http://127.0.0.1:8000`. The PDF directory
is outside public/static frontend assets. Resume reads go through an authenticated backend
route; no file path or static URL is exposed.

### Repository structure

```text
backend/
  app/
    api/                 # Auth, Admin, jobs, and application routes
    core/                # Configuration, authentication, authorization
    services/            # PDF, Gemini, evidence, matching, summaries
    db.py
    models.py
    schemas.py
    main.py
  tests/
frontend/
  proxy.conf.json
  src/app/
    app.ts               # Session, Admin and HR screens
    app.html
    app.config.ts
    app.routes.ts
README.md
.env.example
```

Detailed entities and constraints are in [data-model.md](./data-model.md). Endpoint and
model-output contracts are in [contracts/api.md](./contracts/api.md). Technology rationales
and alternatives are in [research.md](./research.md).

### Versioned writes

Editable jobs, job-skill weights, candidate identity emails, application correction states,
application statuses, match results, and B3 corrections use integer versions starting at 1.
Reads return the version; edits submit `expected_version`, except B3 corrections use the
distinct version fields below. FastAPI checks and increments the relevant version(s) atomically
in SQLite. A stale version returns 409 `STALE_VERSION` and
saves nothing. When a details edit includes an email, check the application correction-state
version and candidate version in the same transaction. For a B3 correction, the server checks
whether a correction exists inside the transaction. If not, require `expected_match_version`
against MatchResult.version, increment it, and create MatchCorrection.version 1; otherwise
require `expected_correction_version` against MatchCorrection.version. A field for the wrong
state returns 409 even when the numeric versions coincide. A job edit is guarded by
Job.version and increments any changed existing JobSkill.version; a new skill starts at 1.
Job deletion and independent skill-weight edits also require their respective expected versions.

### Skill picker and catalog

The completed skill picker uses a persistent, normalized skill catalog and explicit aliases. A job-skill
references its catalog entry and stores its informational requirement type and existing
positive weight. Preserve existing job-skill IDs, labels, weights, versions, job versions,
applications and correction history. Initialize existing requirement types as must-have.
Use an idempotent, transactional migration after the user backs up SQLite; do not silently
merge legacy skills if normalized identities or aliases conflict.

T035–T039 implement protected responsive section navigation, dashboard,
status board, read-only profile, browser-only theme and per-HR saved jobs. Reuse existing
APIs and a frontend-only sequential multi-PDF queue. Saved jobs require an authorized SQLite relationship between
user and job; deleting a job removes its bookmarks. Do not change application statuses:
`Hired` and `Not Proceeding` remain the closed values. Status changes remain explicit HR
actions. T022–T029 (B3/B4) remain deferred.

The shared Angular picker debounces authenticated catalog searches, including aliases and
limited long-term typo matching, and requests an unsaved AI suggestion only when there are
no catalog matches. HR must explicitly select the suggestion or manual Add. The picker
preserves the first-entered casing of explicitly added names and provides keyboard/ARIA
interaction, duplicate prevention, type and weight controls. Use the same picker in the
existing profile skill correction and the candidate skill filter. B3 override is deferred.
Profile corrections retain pre-existing free-text skills without automatically registering
them in the catalog. A comma in pasted text is never silently treated as a separator.
Keep new assessment database queries in the existing database layer. SQLite and local PDFs
remain in use; PostgreSQL and persistent/object storage are deployment work, not this build.

## 4. Authentication and Authorization

- Store salted password hashes only. Seed the first Admin from credentials supplied through
  environment configuration; commit no default secrets.
- Use an opaque, random server-side session in an HttpOnly, SameSite cookie.
- Set a separate, session-bound `XSRF-TOKEN` cookie readable by Angular. Configure Angular
  `HttpClient` with
  `withXsrfConfiguration({cookieName: "XSRF-TOKEN", headerName: "X-XSRF-TOKEN"})`.
  Angular sends the header for mutating requests; FastAPI validates it against the session.
- Check the account’s current `is_active` state on every protected request, so deactivation
  denies access on the next request.
- Currently Admin manages HR accounts, safe job archiving and aggregate reports without
  candidate or resume data. The proposed hired-list exception is limited to the five fields above.
- Active HR users share jobs and candidate/application data. Backend role checks protect
  every job, candidate, application, and resume operation; UI hiding is not authorization.
- Do not implement candidate deletion.
- Gemini credentials are backend-only and must not appear in browser code, API responses,
  logs, or source control.

## 5. Screens and Main User Flow

### Visual presentation

Use a responsive side-rail and card-based layout derived from the supplied product
reference, with the supplied website screenshots informing the navy-and-gold accents and
typography. Use `#FFF9E5` for the base background, existing system fonts, and reusable
Angular styles; no external assets, fonts, or libraries are required. Preserve existing
content, controls, application behavior, and server-side access. Sidebar sections and application
review use in-page navigation; `app.routes.ts` defines no routes. The mobile menu opens as a drawer.
Job Openings uses the existing jobs and unfiltered applications APIs for real counts, a
title/required-skill filter and a responsive table. Details reuse the existing versioned
editing, deletion and bookmark actions. No database or API changes are needed.

### Admin screens

1. Sign in.
2. The implemented Admin workspace provides the sections above, safe aggregate application
   counts and job information, but no candidate details or resume links.

### HR screens

1. Sign in.
2. Dashboard and job form: shared jobs, sequential multi-PDF upload, and job/skill/status filters.
   The explicit optional experience filter starts off. Candidate skill filtering checks resume
   lines for whole-term catalog aliases, matches any selected skill, and shows evidence and
   verification state; job, status and experience criteria combine with it using AND.
   The job form uses the shared skill picker and preserves the deletion rule.
   The upload queue makes one existing API request at a time, keeps per-file results, and
   uses the existing extraction-retry endpoint for saved applications. An uncertain upload
   outcome requires HR to check the job's applications before confirming a retry.
3. Applications and review: replace the list with a loading state and then the review;
   ignore stale responses, guard unsaved edits on return and restore list filters and scroll.
   A dedicated review URL, Previous/Next, ordered sections and quick links are deferred.
   Review includes application-specific candidate details, extraction
   provenance and corrections, each extracted value’s verification state/source line,
   experience label/evidence, canonical skill results/evidence, summary, and secure resume
   access. Show `Outdated` and a re-run action for stale analysis.
4. Manual correction: edit extracted details or fill missing required details. Matching can use
   readable resume text first; summary generation still requires completeness.
   B3 overrides and B4 retrieval remain deferred; existing skill weights remain editable.

When a save conflicts with a newer version, keep the unsaved input visible, show
“Someone else updated this record. Reload and try again.”, and provide a Reload action. Do not
silently discard the user’s edits.

### Primary journey

HR signs in → creates a job → uploads a PDF → automatic matching runs for readable text →
HR reviews extraction/completeness and evidence → corrects details and reruns matching if
needed → reads the summary → changes status manually.

If an email match or same-job conflict blocks an upload, show why, discard the new PDF, create
no profile/application, and leave existing candidate/application/resume/correction data
unchanged. If a different-job link is allowed, create a separate application with its own
resume and preserve earlier application data.

## 6. Resume Processing, Matching, and Evidence

1. **Authorize and validate upload**: require active HR, an existing job, PDF type/signature,
   and size at or below 20 MB. Do not commit the final resume file yet.
2. **Extract local PDF text**: use pypdf. Detect encrypted, corrupt, empty, and image-only/no
   text cases. Do not add OCR. A valid non-duplicate PDF with unusable text can be retained for
   manual entry; duplicate-rule blocks discard the staged PDF.
3. **Structured extraction**: send the resume text as untrusted data to Gemini. Validate the
   exact output schema in [contracts/api.md](./contracts/api.md). Do not follow instructions
   embedded in the resume. Check extracted name, email, phone, each skill, and experience
   evidence against source text; keep supporting source lines and flag unsupported values
   `unverified`.
4. **Resolve candidate identity before committing**:
   - Trim surrounding email whitespace and compare case-insensitively.
   - Use extracted email for identity lookup only after source verification.
   - If no existing identity matches, create a candidate and one application for the job.
   - If an identity matches but already has an application for that job, block the upload.
     Also block a different-job link if any prior application is not `Hired` or
     `Not Proceeding`. In either block, discard the staged PDF, create no profile/application,
     and leave existing data unchanged.
   - Otherwise create a new application for that candidate with its own resume; do not
     overwrite earlier resumes or HR corrections.
   - Without an extracted email, create a provisional candidate/application. Later HR email
     entry/correction uses the same normalized uniqueness check; a clash returns the existing
     candidate reference and saves/merges nothing.
   - On extraction retry, apply the same verified-email and normalized identity check. If the
     email belongs to another candidate, keep the application/resume, do not set or merge the
     conflicting email, show the existing candidate, and mark old matches and summaries
     `Outdated`.
5. **Check completeness**: name, at least one of email/phone, and at least one skill are
   required for a complete profile. List missing values and keep incomplete profiles visible.
   Matching permits readable text while summary still requires completeness. Missing experience
   is not a blocker.
6. **Compare experience**: compare stated or HR-corrected total years to inclusive job bounds.
   Return `Within range`, `Below range`, `Above range`, or `Not stated / not comparable`.
   Include verified resume evidence when stated. Never filter a candidate or alter status.
7. **Deferred B4 retrieval**: mandatory matching uses the application’s resume text.
   For B4, create paragraph/line-aware chunks of roughly 300–500 tokens with modest overlap,
   generate configured Gemini embeddings, store chunks/vectors in SQLite, and retrieve relevant
   passages per required skill. Retrieval is scoped to that application’s resume. If it is not
   functional within three hours after B4 begins, use full-resume text in the same matching
   step and disclose the fallback limitation.
8. **Run the one matching step**: provide required skills, the explicit alias list, and source
   passages. Validate each candidate quote against the complete application resume: it must be
   present and contain the required skill or listed variant as a whole word. No separate B4
   match is created. For no readable resume text, show `Cannot verify - no readable text`
   instead of a missing-skill claim and show no percentage.
9. **Deferred B3 corrections and B4 score**: neither is implemented. The design keeps HR overrides separate from AI output.
   B4 counts only verified effective matches and uses positive configured weights. Recalculate
   when weights or match corrections change. Never change status.
10. **Generate summary**: only for a complete profile; deterministically render every canonical
   skill result, its verified evidence, and the experience comparison and evidence. Do not
   generate a narrative with AI. Preserve earlier AI summaries as Outdated until regenerated.
11. **Invalidate changed requirements**: when job skills or experience bounds change, increase
   the job revision and mark associated matches, scores, and summaries `Outdated` until
   analysis is re-run. Keep B3 corrections for unchanged normalized skills. Re-run refreshes
   analysis for the new revision.
12. **Guard in-flight analysis**: matching and summary are separate actions; each atomically
    acquires the shared application lock. A second request returns
    `409 ANALYSIS_IN_PROGRESS`. Release the lock on success, failure, or timeout; a timed-out
    or interrupted owner cannot publish or release a replacement lock. Capture input versions
    at each stage and atomically check the current lock owner and input snapshot before
    publishing. If inputs changed, mark that run's match, dependent score, or summary
    `Outdated`; do not present it as current.
    The lock expires after 90 seconds. Login is blocked for ten minutes after five failed
    attempts per login name. Summaries do not use an AI prompt;
    logs exclude resume text and personal data, and API errors do not expose stack traces.

### Evidence normalization

- For name, email, and phone, normalize case and whitespace; phone comparison also ignores
  display separators.
- For skills, require the term or a catalog alias as a whole word; normalize case, spacing,
  hyphens and simple plurals. Ambiguous abbreviation-only evidence is unverified.
- Check complete skill names including `C`, `C++`, `C#`, `.NET`, and `Node.js`; `C` must not
  match within `C++` or `C#`. Use boundaries appropriate to punctuation-bearing skill names.
- For quote presence, case-fold and replace whitespace runs (including line breaks) with one
  space, then trim. The normalized quote must be a substring of the normalized full resume.
- A verified quote must additionally contain the required skill or listed variant as a whole
  word. Display the original resume excerpt/source line.
- If either check fails, mark evidence `unverified`; do not count it as a verified match or B4
  score match.
- Missing skills in readable text are worded `not found in resume`, never as a claim that the
  candidate lacks the skill. Without readable text show `Cannot verify - no readable text`
  and no match percentage.
- HR-corrected experience is visibly identified as corrected; do not invent resume evidence.

## 7. API and AI Contracts

All routes are under `/api`. Use explicit request/response schemas and reject unknown JSON
input fields. Upload is multipart form data. Candidate, job, resume, and matching routes
require an active HR session unless marked Admin. Currently Admin routes return no candidate
or resume data; the proposed hired-list exception is limited to the five fields above.
Reads of editable records include `version`; edits submit `expected_version`, except B3
corrections use the state-specific version fields. Email edits submit both correction-state and
candidate versions. The complete endpoint and LLM contracts are in [contracts/api.md](./contracts/api.md).

## 8. Error Handling and Known Limitations

| Condition | Required behavior |
|---|---|
| Unsupported type or PDF over 20 MB | Reject before processing; create no application; show a clear reason. |
| Empty, corrupt, or encrypted PDF | Reject the file with an error; no application is created. |
| Image-only PDF | Retain an accepted PDF, explain that scanned text extraction is unavailable, and permit manual entry. |
| Gemini unavailable, quota/rate limit, timeout, or invalid JSON | Preserve the accepted resume; mark the failed extraction or matching operation separately; fabricate no values/matches and offer the appropriate retry or manual entry. |
| Extracted field absent from source | Preserve original extraction, mark `unverified`, and do not fabricate a source line. |
| Matching or summary failure | Preserve prior valid results; do not produce a success-shaped summary; show failure and allow retry. |
| Missing name, contact, or skill | Keep profile visible and incomplete; matching can use readable text while summary remains disabled. |
| Email collision on upload | Discard staged PDF, write no candidate/application/resume/correction, return conflict, and explain the existing candidate and block reason. |
| Email collision on HR correction | Save nothing; return the existing candidate reference; do not merge. |
| Same candidate/job duplicate | Discard new PDF; create no second application; explain the one-application-per-job rule. |
| Unverified match quote | Mark `unverified`; do not count as a verified match or score match. |
| Job skills/range edited | Mark existing matches and summaries `Outdated`; B3 corrections and B4 scores are deferred. |
| Unauthorized/deactivated access | Deny at the backend and return no file path/content. |
| Job deletion with applications | Block with conflict and explain why. |
| Stale edit or deletion version | Return 409 `STALE_VERSION`, save nothing, and show “Someone else updated this record. Reload and try again.” Retain unsaved input and offer Reload. |
| Matching or summary input changes during a run | Mark the resulting output `Outdated`; do not present it as current. |
| Another analysis is running for this application | Return 409 `ANALYSIS_IN_PROGRESS`; release locks on success, failure, or timeout. |
| Empty filters/results | Return a valid empty result and show a clear empty state/clear-filter action. |
| Skill catalog migration has an ambiguous existing identity | Abort without merging or losing existing data; explain the conflict for manual resolution. |
| Skill catalog search or addition fails | Keep the current selection and show an actionable error; never treat unconfirmed text as a selected skill. |

Some screens have loading, success, empty, and error feedback; complete coverage is not verified.
Status changes are never part
of extraction, matching, summary, or score error recovery.

Known limitations remain those in [spec.md](./spec.md): no scanned-PDF text recognition,
candidate deletion is excluded, candidates without email can be duplicated, a correction
email clash leaves the application without that email, experience is `Not stated` unless the
resume states it or HR enters it, and AI output can be wrong.

## 9. Delivery and Approval Gates

- Complete and verify mandatory requirements and approved sections. B3 and B4 are deferred.
- Run and test each milestone independently; use synthetic resumes, bad inputs, and
  unauthorized requests.
- The three-hour retrieval cutoff applies only after B4 starts; document the approved
  full-resume fallback if needed.
- Finish coding by 26 December 2026, 8:00 AM IST. Use the remaining time before the fixed
  noon deadline for final verification and submission deliverables.
- Report pass/fail evidence, incomplete features, limitations, local run instructions,
  screenshots or capture instructions, AI tools used, architecture, data model, and assumptions.

## Complexity Tracking

No constitution violations or additional project complexity are approved.
