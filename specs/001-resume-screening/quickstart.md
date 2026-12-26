# Quickstart: Local Run and Validation

This guide describes the local setup and approved main journey. Milestones 1 and 2 cover
sign-in, HR accounts, jobs, PDF upload, extraction, candidate review and matching.
Use only synthetic candidate data and resumes.

## UX expansion status

The sidebar uses in-page sections for jobs, saved jobs, upload, applications and status, plus
profile and browser-only theme controls. Upload queues up to ten PDFs for one job and sends them
one at a time. Manual mobile and contrast checks remain; the seven existing statuses and
closed-status rules remain unchanged.
Review replaces the Applications list while loading and viewing a candidate. Back restores
the list filters and scroll, after confirmation if edits are unsaved. Dedicated review URLs
and Previous/Next navigation are deferred.

The HR dashboard uses `GET /api/dashboard` for personal counts and recent uploads, refreshing
every 30 seconds only while its tab is visible. The status chart has an equivalent text list.
Admin access to this endpoint is denied. Broader screen refreshes remain deferred; the
separately approved sidebar and in-place review changes are implemented.

Before any database migration, stop the backend and back up the database identified by
`DATABASE_PATH` using SQLite's backup operation. The user has confirmed an integrity-checked
backup for the skills milestone. Never share `.env` or commit a backup.

## Prerequisites

- Python 3.12.4 and npm; project-local Node 22.24.0 runs Angular 21.2.28.
- A user-supplied Gemini API key for AI processing in later milestones.
- No real candidate personal data.

## Configuration

From the repository root:

1. Create and activate a Python virtual environment.
2. Install backend dependencies from `backend/requirements.txt`.
3. Copy `.env.example` to `.env`.
4. Set `ADMIN_LOGIN`, `ADMIN_PASSWORD`, `GEMINI_API_KEY`, and `GEMINI_MODEL`. Optionally set
   `DATABASE_PATH` and `RESUME_STORAGE_PATH`.
5. Keep `.env` private and untracked. Never place credentials in frontend code.

Gemini receives resume text or retrieved passages when an approved AI operation uses them.
When catalog search returns no result, a skill suggestion sends only the typed term; HR must
confirm it before it is saved. Do not type personal information into the skill picker.
Uploaded PDFs and derived data otherwise remain local. Free-tier availability and quotas can
block AI processing; the app must show failures and preserve the resume for retry/manual entry.

## Start the application

1. Initialize the SQLite schema and seed the first Admin from `backend/`:

   ```powershell
   ..\.ven\Scripts\python.exe -m app.seed_admin
   ```

2. Start FastAPI from `backend/`:

   ```powershell
   ..\.ven\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. Install frontend dependencies and start Angular from `frontend/`:

   ```powershell
   npm exec --yes --package=node@22.24.0 --package=npm@11.6.2 -- npm install --no-audit --no-fund
   .\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js serve --host 127.0.0.1
   ```

4. Open the local address printed by the Angular development server. Relative `/api` calls
   pass through its development proxy. Angular uses the configured `XSRF-TOKEN` cookie and
   `X-XSRF-TOKEN` header; the backend validates the session-bound token.

## Automated checks

From `backend/`:

```powershell
..\.ven\Scripts\python.exe -m pytest tests
```

From `frontend/`:

```powershell
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js test --watch=false
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js build
```

## Synthetic main-journey validation

1. Sign in as the seeded Admin, create an HR account, and verify Admin cannot access candidate
   or resume information.
2. Sign in as HR; create a job with required skills and inclusive experience bounds. Search
   for `JS`, select `JavaScript`, and set the skill's requirement type and positive weight.
   Search for `RAG`, `LLM`, `Large Language Models`, `BA`, and `QA`; check the available
   meanings. For an unknown term, review the labeled AI suggestion or explicitly choose Add;
   confirm duplicate selections are blocked and a failed AI call permits manual addition.
3. Select or drop up to ten synthetic PDFs no larger than 20 MB each; upload them sequentially.
   Check per-file outcomes and progress, then review extracted fields, source lines, verification
   flags, completeness, and the initial `New` status. For an unknown upload outcome, check the
   job's Applications first; retry extraction there if saved, or confirm a new upload if not.
4. Use synthetic scanned, empty, corrupt, encrypted, oversized, and non-PDF files to check
   clear errors and manual-entry behavior where specified.
5. Exercise normalized email matching, same-job duplicate blocking, multi-job linking rules,
   blocked-upload PDF discard, separate application resumes, and HR email-correction conflicts.
   On extraction retry, verify an email clash retains the application, identifies the other
   candidate, sets/merges no conflicting email, and marks old matches and summaries `Outdated`.
6. Correct incomplete/unverified details. Confirm reprocessing does not overwrite corrections.
7. Run matching and verify whole-word skill/alias evidence against the resume. Check the
   inclusive experience label and that missing skills in readable text say “not found in resume.”
   Check C, C++, C#, .NET, and Node.js, including that C does not match inside C++ or C#.
   With no readable text verify “Cannot verify - no readable text” and no percentage.
8. Change job skills/experience and confirm analysis is `Outdated` until re-run. Confirm
   unchanged-skill B3 corrections persist if B3 is enabled.
9. Read the neutral summary, then change status manually as HR and inspect actor/time history.
10. Attempt protected profile and resume access as unauthenticated, Admin, and deactivated
    HR accounts; each unauthorized request must be denied.
11. If B4 is approved and implemented, validate retrieval from the application’s own resume,
    the single matching result, percentage formula, sorting without a cutoff, unchanged status,
    and the full-resume fallback/limitation report if the three-hour retrieval cutoff is reached.
12. Open two authenticated HR sessions and load the same editable record in both. In session A,
    save an edit. In session B, submit an edit using the version it originally read. Verify
    session B receives `409 STALE_VERSION`, no field changes, and the UI shows “Someone else
    updated this record. Reload and try again.” while retaining the unsaved input and offering
    Reload. Repeat with a job edit or deletion, candidate details (include email to check both
    versions atomically), application status, a first and subsequent B3 correction, and a B4
    skill weight where those features are implemented.
13. During a matching or summary run, change one of that run’s inputs before it completes.
    Verify that the resulting output is marked `Outdated` and is not presented as current.
14. With B3 implemented, have two HR sessions prepare the first correction from match version
    1. Save in session A, then submit session B's original request: it must return
    `409 STALE_VERSION` even though the newly created correction version is also 1. Reload in
    session B and verify an edit using the correction version succeeds.
15. With controlled delays in automated tests, hold a matching or summary run open and submit
    another matching or summary request for the same application. Verify the second returns
    `409 ANALYSIS_IN_PROGRESS`. Check lock release after success, failure, and timeout, and that
    an expired owner cannot publish after another run acquires the lock.

The required submission report records pass/fail evidence for every FR, AC, and C item, plus
incomplete work and limitations. B3 and B4 checks apply only if those bonuses are completed.
