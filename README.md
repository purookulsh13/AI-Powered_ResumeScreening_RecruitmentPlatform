# Resume Screening

HR decision-support application: create jobs, upload synthetic PDF resumes, review and
correct extracted details, compare skills with evidence, generate a summary, and manually
change application status. It does not make hiring decisions.

Repository: [AI-Powered_ResumeScreening_RecruitmentPlatform](https://github.com/purookulsh13/AI-Powered_ResumeScreening_RecruitmentPlatform)

## Architecture and technology

Angular sends same-origin `/api` requests through its development proxy to FastAPI. The backend
authorizes requests, stores application data in SQLite and PDFs in local storage, extracts PDF
text with pypdf, and calls Gemini for extraction and matching. Code verifies skill evidence
against the resume and builds summaries from the results; HR reviews them. Resume text is
sent to Gemini for extraction and matching. If skill search finds no catalog result, only the
typed term is sent for an AI suggestion; nothing is saved until HR confirms it.

HR navigation includes Dashboard, Job Openings, Saved Jobs, Upload Resume, Applications,
Status and My Profile. Light/dark and System controls are in the HR and Admin sidebars and
are saved in the browser; bookmarks belong to the
signed-in HR user. Upload queues up to 10 PDFs for one job, processing them sequentially.
Each saved readable resume is compared automatically; failures keep the upload and offer a retry.
The result shows must-have findings, source evidence and the experience label.
The HR dashboard shows personal job and status totals and recent uploads using an authorized
endpoint. It refreshes every 30 seconds while visible and provides a status chart and text list.
Application Review replaces the list in place, loads the candidate and restores list filters
and scroll on Back, with a warning for unsaved edits. There is no separate review URL.
My Profile shows the signed-in HR user's job, upload, status-change, review and pending-review
counts plus recent activity. Review recording starts only when a profile is explicitly opened;
failures can be retried. Earlier reviews are not backfilled.

Job Openings shows personal job and upload totals, jobs without personal uploads, title and
required-skill filters, optional informational vacancies, and per-job details. HR can opt in to
a suggested review order based on verified skills and weights; unresolved results remain visible
separately. The displayed calculation is decision support, not a hiring decision.
HR analytics exclude records with unknown historical attribution; an unavailable response is
not shown as zero. Existing job and application lists remain shared among HR users.

The Admin workspace provides account management, job archiving, readable audit logs,
aggregate overview and reports. HR accounts have real names when supplied; Overview shows
distinct candidates uploaded by each HR user. System Settings and Notifications are removed.
Prospective HR users request access from sign-in; an Admin verifies and approves or rejects
each request. Existing accounts keep their original login, and an Admin may add a work-email
login. HR can view their own details and update their phone and office location.
Admins can promote active HR accounts or return another Admin to HR after confirming with their
own password. Role changes end the target's sessions, preserve historical records and are audited.
Self-demotion and self-deactivation are blocked; at least one active Admin must remain. Admin
reports retain aggregate recruitment counts for current and former HR contributors. The former
candidate-level hired list and API are removed. Admins cannot access candidate profiles or PDFs,
and HR cannot access Admin APIs.
Archived jobs retain applications but reject new uploads.

The skill picker supports catalog aliases, plural and punctuation variants, and limited typos
for longer terms. Candidate skill filters show resume-line evidence; ambiguous abbreviations
are marked **Unverified - HR to check** rather than treated as proof.

| Technology | Reason |
|---|---|
| Angular 21.2.28 / TypeScript | Structured UI, forms, and built-in XSRF support. |
| FastAPI / Python 3.12 | Readable API with request validation and PDF/AI integration. |
| SQLite and local PDF files | Persistent local use without a separate database service. |
| Gemini API | Selected provider for structured extraction and matching. |
| pypdf | Simple text extraction from text-based PDFs. |
| Chart.js | Status chart with a separate accessible text equivalent. |
| pytest / Angular CLI | Existing backend and frontend test runners. |

## Feature status

| Requirement | Status | Backend evidence / limitation |
|---|---|---|
| FR1 Login and dashboard | Complete | Roles, sessions and login backoff. |
| FR2 Job openings | Complete | Versioned jobs, required skills and experience. |
| FR3 PDF upload | Complete | PDF validation and private storage; no OCR. |
| FR4 Extraction | Partial | Schema validation, source checks and HR corrections are tested with mocks; live extraction and full journey not verified in this run. |
| FR5 Skill comparison | Partial | Evidence and Outdated handling are tested with mocks; live matching and the full journey not verified in this run. |
| FR6 Profiles and status | Complete | Versioned manual status and history; Not Proceeding requires confirmation and an HR-only reason. |
| FR7 Search and filters | Partial | Backend and Angular component filters tested; manual browser verification pending. |
| FR8 Summary | Complete | Deterministic summary uses skill results, experience and verified evidence. |
| AC1 Job and upload | Partial | Job/upload APIs and UI components tested; full browser journey not verified. |
| AC2 Review and correction | Partial | Corrections tested; full browser journey and live extraction not verified. |
| AC3 Evidence and missing skills | Partial | Evidence checks tested with mocked matching; live end-to-end review not verified. |
| AC4 Authorized access | Complete | Server-side role checks include PDF access. |
| AC5 Human decisions | Complete | Status changes and decisions are manual. |

AI extraction and matching may be inaccurate or biased. HR must review the source evidence
and make every decision independently.

## Data model

The implemented SQLite tables are summarized below. See
[data-model.md](specs/001-resume-screening/data-model.md) for the broader design; it includes
deferred entities and fields.

| Tables | Key fields and relationships |
|---|---|
| `users`, `sessions`, `login_backoff` | User login, HR profile, role and password hash; sessions belong to users; aliases share their account's failed-login backoff. |
| `access_requests`, `access_request_attempts` | Request details, status and Pending-only password hash; short-lived per-peer submission timestamps. |
| `jobs`, `job_skills` | Job title, optional vacancies, experience range and revision; skills belong to a job and reference the catalog, with requirement type and weight. |
| `saved_jobs` | Per-HR bookmarks referencing users and jobs; deleted jobs remove their bookmarks. |
| `skill_catalog`, `skill_aliases` | Canonical skills and categories; aliases may refer to multiple skills. |
| `candidates`, `applications` | Candidate identity email; each application links one candidate to one job and has a status and version. |
| `application_reviews` | First review time per application and HR user; existing reviews are not backfilled. |
| `application_status_history` | Application, old and new status, HR actor, change time and optional HR-only reason. |
| `resumes`, `extraction_results`, `field_corrections` | One resume per application, extraction attempts and verification, and application-specific HR corrections. |
| `match_results`, `summaries`, `analysis_locks` | Skill results and summaries with evidence and snapshots; one time-limited analysis lock per application. |
| `application_references` | Stable, non-identifying display numbers for applications in Admin activity. |
| `audit_events`, `notifications` | Append-only safe audit records; historical notifications are retained but no new notifications are created. |
| `platform_settings` | Historical settings are retained but no longer used as the theme default. |

## Prerequisites and setup

Use Windows PowerShell, Python 3.12.4, npm, and network access to install dependencies and
call Gemini. The frontend installs project-local Node 22.24.0.

From the project root:

```powershell
if (-not (Test-Path .ven\Scripts\python.exe)) { python -m venv .ven }
.\.ven\Scripts\python.exe -m pip install -r backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set the values locally; never commit or share credentials.

| Variable | Purpose | Required? |
|---|---|---|
| `ADMIN_LOGIN` | Initial administrator login. | Required for the admin seed command. |
| `ADMIN_PASSWORD` | Initial administrator password. | Required for the admin seed command. |
| `GEMINI_API_KEY` | Backend credential for Gemini. | Required for AI operations. |
| `GEMINI_MODEL` | Gemini model used by extraction and matching. | Required for AI operations. |
| `ALLOWED_EMAIL_DOMAINS` | Comma-separated exact domains allowed for work and reporting-manager emails, e.g. `example.test`. | Required for HR access requests and newly added or changed HR email details. |
| `DATABASE_PATH` | SQLite file path; default `backend/data/screening.db` when unset. | Optional. |
| `RESUME_STORAGE_PATH` | Local PDF directory; default `backend/data/resumes` when unset. | Optional. |
| `GEMINI_EMBEDDING_MODEL` | Reserved for deferred embeddings; not used by the app. | Optional. |
| `APP_ENV` | `production` enables Secure cookies and normally requires a trusted proxy for access requests. | Set by the Docker image; leave unset for local HTTP development. |
| `TRUSTED_PROXY_CIDRS` | Comma-separated CIDRs for verified proxy hops. | Required for per-client limits behind a proxy; do not guess these values. |
| `DEMO_SHARED_ACCESS_REQUEST_LIMIT` | Set to `true` only for a disposable synthetic demo to use a shared access-request limit. | Optional; defaults to `false`. Restart after changing it. |

Relative storage paths are resolved from the project root. SQLite tables and the skill
catalog are initialized on startup. Back up the existing database before starting this
version: startup adds Admin tables, attribution and archive columns, and the expanded skill
catalog if needed. The Admin refresh also adds nullable real names and stable application
references; HR access requests add nullable profile fields and request tables. Back up the
configured SQLite database outside the repository using SQLite's online backup API and run
`PRAGMA integrity_check` on the backup before starting the updated backend. Conflicting
legacy skill identities stop migration with a report; resolve them before retrying.

For an existing database, choose an existing backup folder outside the repository and run
this from the project root before starting the backend:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
$env:BACKUP_DIRECTORY = 'C:\YourExistingBackupFolder'
@'
import os
import sqlite3
import uuid
from pathlib import Path
from app.db import ROOT, database_path

source = database_path().resolve()
folder = Path(os.environ["BACKUP_DIRECTORY"]).resolve()
if not source.is_file():
    raise SystemExit("Existing database not found. Check DATABASE_PATH before continuing.")
if not folder.is_dir() or folder.is_relative_to(ROOT.resolve()):
    raise SystemExit("Choose an existing backup folder outside the repository.")
destination = folder / ("screening-backup-" + uuid.uuid4().hex + ".sqlite")
with destination.open("xb"):
    pass
with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original:
    with sqlite3.connect(destination) as backup:
        original.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("Backup integrity check failed; do not start the backend.")
print("Verified backup:", destination)
'@ | .\.ven\Scripts\python.exe -
```

For a fresh installation with no existing database, no backup is needed.

Configure `ALLOWED_EMAIL_DOMAINS` in `.env`, then restart the backend. Both submitted emails
must use an exact listed domain (case-insensitive; subdomains are not included automatically).
When the value is empty, new requests and new or changed HR email details are blocked; existing
accounts and non-email profile updates continue to work. Requests receive the same generic
response for an eligible submission and a duplicate. Admins must verify applicants and
communicate decisions themselves; no email is sent.

Install frontend dependencies from the project root:

```powershell
cd frontend
npm exec --yes --package=node@22.24.0 --package=npm@11.6.2 -- npm install --no-audit --no-fund
```

## Run locally

In a PowerShell terminal starting at the project root:

```powershell
cd backend
..\.ven\Scripts\python.exe -m app.seed_admin
..\.ven\Scripts\python.exe -m uvicorn app.main:app --reload --no-proxy-headers --host 127.0.0.1 --port 8000
```

The seed command creates the first Admin only if one does not already exist. In a second
PowerShell terminal starting at the project root:

```powershell
cd frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js serve --host 127.0.0.1
```

Open `http://127.0.0.1:4200`. Stop each server with `Ctrl+C`.

## Render Free deployment (synthetic demo only)

**Data is disposable.** Render Free deletes the SQLite database, PDF files, sessions and
rate-limit history on restart, redeploy or idle spin-down. The initial Admin is recreated
from the configured credentials after data loss. This does **not** meet the original durable
persistence requirement; use synthetic data only. Render Free does not support persistent disks.
See [Render Free limitations](https://render.com/docs/free#local-files-lost-on-redeploy).

1. Push the `deploy` branch to your repository. In Render, create one **Web Service**, select
   that branch and the Docker runtime, and choose the Free plan. The root `Dockerfile` builds
   Angular and runs FastAPI on `0.0.0.0:$PORT`; set the health-check path to `/api/health`.
2. In Render's environment settings, privately set `ADMIN_LOGIN`, `ADMIN_PASSWORD`,
   `ALLOWED_EMAIL_DOMAINS`, `GEMINI_API_KEY` and `GEMINI_MODEL` as needed. Never commit or
   display their values. Docker sets `APP_ENV=production`, enabling Secure cookies; use
   Render's HTTPS URL. Local HTTP development leaves `APP_ENV` unset.
3. For the normal per-client limit, obtain authoritative confirmation from Render of the
   direct proxy peer, every proxy hop and how `X-Forwarded-For` is constructed, including
   whether clients can bypass any proxy or supply header values. Set `TRUSTED_PROXY_CIDRS`
   to only those verified proxy IP ranges, including all trusted forwarded hops. Do not trust
   arbitrary private networks, all addresses, or unverified headers. If the required
   information is unavailable, **leave it unset**: by default access requests return 503.
   For a disposable personal demo only, set `DEMO_SHARED_ACCESS_REQUEST_LIMIT=true` in
   Render instead. This uses one limit of five attempts per rolling ten minutes across all
   visitors; one visitor can block everyone. It does **not** satisfy the per-client
   rate-limiting requirement and is not suitable for production. The access-request form
   shows a warning. Keep `ALLOWED_EMAIL_DOMAINS` configured and use synthetic data only.
4. Deploy and check `/api/health`, sign-in, a synthetic HR access request, Admin approval,
   and the main workflows. In demo mode, verify the warning and shared limit. For normal
   per-client mode, test authorized clients on distinct networks and verify spoofed header
   prefixes do not bypass the limit; recheck after hosting topology changes. Neither live
   Render mode has been verified by the automated tests.

The image seeds an Admin on every startup only if none exists; missing seed credentials
stop startup. Its proxy handling requires `--no-proxy-headers` so the application sees the
actual direct peer. In normal mode it accepts only a configured trusted chain, reads it from
right to left, and rejects malformed or untrusted forwarded requests. Demo mode does not
rely on forwarding headers. Never enable blanket proxy trust.

To check the container locally after starting Docker Desktop, first configure the seed
credentials in your private `.env`, then run from the project root:

```powershell
docker build -t resume-screening-demo .
docker run --rm -p 127.0.0.1:10000:10000 --env-file .env -e APP_ENV=production -e DATABASE_PATH=/app/backend/data/screening.db -e RESUME_STORAGE_PATH=/app/backend/data/resumes resume-screening-demo
```

Open `http://127.0.0.1:10000/api/health` and stop the container with `Ctrl+C`. This local
HTTP check does not verify production Secure-cookie login or Render's proxy; check those over
HTTPS on Render. The Docker build and container were not verified in this environment.

## End-to-end check

Use only [synthetic PDFs](test-data/synthetic) and ensure Gemini is configured.

1. Request HR access using synthetic details. Sign in as Admin, verify and approve the request,
   sign out, then sign in as HR with the work email. Existing HR logins remain valid.
2. Create a job with required skills and an experience range.
3. Select or drop up to 10 synthetic PDFs for that job, upload them, and open **Review**.
4. Review the extracted values and source lines; correct a field and save.
5. Inspect the automatic comparison and verify its evidence against the PDF. Retry if needed;
   rerun matching after a correction makes results outdated.
6. Generate the summary and review its evidence. Manually change the status and check its history;
   Not Proceeding requires confirmation and a reason.
7. Filter applications by job, skill and status; check the results, then clear the filters.

Automated extraction, matching and suggestion tests mock Gemini. A successful live Gemini call,
the complete end-to-end journey and browser filter check were not independently verified in
this documentation run.

Multi-Admin automated verification: backend **151 passed**, frontend **76 passed** and production
build passed. The build reported initial-bundle and component-CSS budget warnings; pytest reported
a Starlette/httpx deprecation warning. The new desktop/mobile workflows have not been manually verified.

Historical verification on 27 December 2026: backend **142 passed**, frontend **75 passed**, build
**passed** with initial-bundle and component-CSS budget warnings. The user manually checked
sections 1–4 and approved each; the subsequent Admin refresh has not been manually reviewed.
Live AI and the complete browser
journey were not independently verified in this run; no clean-install check was run.
Automated browser checks with synthetic mocked Admin responses found no page-level horizontal
overflow at 300, 614, 800 and 1152 CSS pixels; manual visual review remains pending.

The HR access-request flow was checked in an isolated synthetic-data browser session: submission,
Pending sign-in denial, Admin approval, approved HR sign-in and contact editing worked on desktop.
The HR profile and Admin request/account views were also checked at a mobile viewport. Rejection
and legacy-account completion were tested automatically but not exercised in that browser session.

Automated checks, starting at the project root:

```powershell
cd backend
..\.ven\Scripts\python.exe -m pytest tests -q
cd ..\frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js test --watch=false
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js build
```

## Assumptions

- Local, authorized HR users use synthetic candidate data only.
- An Admin verifies and approves HR access requests; HR users review shared jobs and applications.
- HR makes all status and hiring decisions. A missing skill means not found in the resume,
  not that the candidate lacks it.

## Limitations

### Not implemented

- Candidate/application deletion; scanned-PDF OCR; B3 match overrides; B4 retrieval and workflow.
- HR password changes; self-service profile editing is limited to phone and office location.

### Partly implemented

- The optional per-job review order uses existing skill weights; B4 retrieval remains deferred.
- Vacancy entry in the browser is limited to positive safe integers (up to 9007199254740991).
- Filters are implemented and covered by component/API tests; browser verification is pending.
- Sidebar sections use in-page navigation, not separate URLs; mobile layout and theme contrast
  have not been manually verified.
- The larger review-flow request is deferred: no dedicated review URL, Previous/Next or browser
  Back restoration. The in-place Back button is component-tested, not manually verified.
- The refreshed dashboard has automated coverage; manual visual and accessibility review is pending.
  Refreshes of other screens await approval.
- Admin refresh screens have not been manually reviewed. The current local database passed
  integrity and foreign-key checks after migration; all backup rows remain present unchanged.
  Automated tests also cover legacy migration, stable references and retained records.
- Audit and per-HR activity history start when auditing is enabled; missing historical attribution
  is not reconstructed. Deleted jobs cannot be included in historical job totals.
- The upload queue exists only in the current page. After an uncertain upload, check Applications
  for that job; retry extraction there if it exists, otherwise explicitly confirm another upload.

### Known risks

- Open development-tool dependency alerts: critical Vite #41; high domutils #46,
  tar #36, #35, #31, #30, #29, #27, #26, #25, #23–#15, and undici #11, #10, #9, #6.
  These affect development/build tooling; upgrades are deferred.
- Scanned/image-only PDFs have no readable text; HR must enter details manually.
- Duplicate file selection is identified by name, size and last-modified time, not file contents.
- Candidates without email can be duplicated; an email clash is not merged or saved.
- Total experience is not stated unless the resume explicitly states it or HR enters it.
- AI output can be inaccurate; HR must review the evidence and summary.
- AI skill suggestions and the catalog can be incomplete or wrong; review every suggestion and
  ambiguous abbreviation. Automated tests mock Gemini; live calls were not verified in this run.
- SQLite and local PDF storage are ephemeral on Render Free. Durable deployment needs
  separate persistent database and file storage.
- Startup schema creation and column migration are separate steps, not one atomic transaction.
  Keep a verified database backup before upgrading.
- Rejected and approved requests have their live password-hash field cleared, but old backups,
  SQLite journals or filesystem copies may retain hash bytes; forensic erasure is not claimed.
- The access-request rate limit is local to SQLite and resets with ephemeral storage. Local
  requests normally use the direct peer; forwarded requests require a configured, verified
  proxy chain. Opt-in demo mode shares the limit across visitors and is not production-ready.
  Render's actual proxy chain and live behavior have not been verified.

## AI tools used

- GitHub Copilot: specification and implementation.
- Claude: drafting prompts and reviewing specifications, plans and progress reports.

## Screenshots

Capture synthetic-data screenshots of the access-request form, Admin request review, HR profile,
sign-in, dashboard, job creation, upload/review, evidence and summary, status history, and filters.
Do not capture credentials or real personal data.
The intended [docs/screenshots](docs/screenshots) directory does not yet exist; create it
when saving the screenshots.
