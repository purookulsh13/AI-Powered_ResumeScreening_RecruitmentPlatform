# Resume Screening

Local HR decision-support application: create jobs, upload synthetic PDF resumes, review and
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
The HR dashboard shows personal job and status totals and recent uploads using an authorized
endpoint. It refreshes every 30 seconds while visible and provides a status chart and text list.

Job Openings shows personal job and upload totals, jobs without personal uploads, title and
required-skill filters, and per-job details with existing edit, delete and bookmark controls.
HR analytics exclude records with unknown historical attribution; an unavailable response is
not shown as zero. Existing job and application lists remain shared among HR users.

The Admin workspace provides account management, job archiving, audit logs, aggregate
overview and reports, system theme settings, and in-app account/security notifications.
Admin cannot access candidate details or perform HR review actions. HR cannot access Admin APIs.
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
| FR4 Extraction | Complete | Schema validation, source checks and HR corrections. |
| FR5 Skill comparison | Complete | Evidence is checked; changed in-flight results are saved as Outdated. |
| FR6 Profiles and status | Complete | Versioned manual status and history. |
| FR7 Search and filters | Partial | Backend filters tested; browser verification pending. |
| FR8 Summary | Complete | Deterministic summary uses skill results, experience and verified evidence. |
| AC1 Job and upload | Complete | Job and upload APIs tested. |
| AC2 Review and correction | Complete | Original values and HR corrections retained. |
| AC3 Evidence and missing skills | Complete | Evidence checked against resume text. |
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
| `users`, `sessions`, `login_backoff` | User login, role and password hash; sessions belong to users; failed-login backoff is per login name. |
| `jobs`, `job_skills` | Job title, experience range and revision; skills belong to a job and reference the catalog, with requirement type and weight. |
| `saved_jobs` | Per-HR bookmarks referencing users and jobs; deleted jobs remove their bookmarks. |
| `skill_catalog`, `skill_aliases` | Canonical skills and categories; aliases may refer to multiple skills. |
| `candidates`, `applications` | Candidate identity email; each application links one candidate to one job and has a status and version. |
| `application_status_history` | Application, old and new status, HR actor and change time. |
| `resumes`, `extraction_results`, `field_corrections` | One resume per application, extraction attempts and verification, and application-specific HR corrections. |
| `match_results`, `summaries`, `analysis_locks` | Skill results and summaries with evidence and snapshots; one time-limited analysis lock per application. |
| `audit_events`, `notifications` | Append-only safe audit records and per-Admin read/unread alerts. |
| `platform_settings` | Versioned platform default theme; browser preferences take precedence. |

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
| `DATABASE_PATH` | SQLite file path; default `backend/data/screening.db` when unset. | Optional. |
| `RESUME_STORAGE_PATH` | Local PDF directory; default `backend/data/resumes` when unset. | Optional. |
| `GEMINI_EMBEDDING_MODEL` | Reserved for deferred embeddings; not used by the app. | Optional. |

Relative storage paths are resolved from the project root. SQLite tables and the skill
catalog are initialized on startup. Back up the existing database before starting this
version: startup adds Admin tables, attribution and archive columns, and the expanded skill
catalog if needed. Conflicting legacy skill identities stop migration with a report; resolve
them before retrying.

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
..\.ven\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The seed command creates the first Admin only if one does not already exist. In a second
PowerShell terminal starting at the project root:

```powershell
cd frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js serve --host 127.0.0.1
```

Open `http://127.0.0.1:4200`. Stop each server with `Ctrl+C`.

## End-to-end check

Use only [synthetic PDFs](test-data/synthetic) and ensure Gemini is configured.

1. Sign in as Admin, create an HR account if needed, sign out, then sign in as HR.
2. Create a job with required skills and an experience range.
3. Select or drop up to 10 synthetic PDFs for that job, upload them, and open **Review**.
4. Review the extracted values and source lines; correct a field and save.
5. Run matching; inspect matched and missing skills and verify the evidence against the PDF.
6. Generate the summary and review its evidence. Manually change the status and check its history.
7. Filter applications by job, skill and status; check the results, then clear the filters.

Live matching was manually checked with synthetic data. Automated tests mock Gemini.
The new deterministic summary, complete end-to-end journey and browser filter check
remain to be manually verified.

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
- An Admin creates HR accounts; HR users review shared jobs and applications.
- HR makes all status and hiring decisions. A missing skill means not found in the resume,
  not that the candidate lacks it.

## Limitations

### Not implemented

- Candidate/application deletion; scanned-PDF OCR; B3 match overrides; B4 score and retrieval.
- Profile editing or password changes.

### Partly implemented

- Skill weights and requirement types are stored, but no score or percentage is calculated.
- Filters are implemented and covered by component/API tests; browser verification is pending.
- Sidebar sections use in-page navigation, not separate URLs; mobile layout and theme contrast
  have not been manually verified.
- The refreshed dashboard has automated coverage; manual visual and accessibility review is pending.
  Refreshes of other screens await approval.
- Admin screens have not been manually verified; the local migration was checked for database
  integrity and preservation of pre-existing jobs and job skills, not through an end-to-end UI run.
- Audit and per-HR activity history start when auditing is enabled; missing historical attribution
  is not reconstructed. Deleted jobs cannot be included in historical job totals.
- The upload queue exists only in the current page. After an uncertain upload, check Applications
  for that job; retry extraction there if it exists, otherwise explicitly confirm another upload.

### Known risks

- Scanned/image-only PDFs have no readable text; HR must enter details manually.
- Duplicate file selection is identified by name, size and last-modified time, not file contents.
- Candidates without email can be duplicated; an email clash is not merged or saved.
- Total experience is not stated unless the resume explicitly states it or HR enters it.
- AI output can be inaccurate; HR must review the evidence and summary.
- AI skill suggestions and the catalog can be incomplete or wrong; review every suggestion and
  ambiguous abbreviation. Automated suggestion tests mock Gemini; a live suggestion is unverified.
- SQLite and local PDF storage are for local use. Deployment would need PostgreSQL and
  persistent or object storage for resumes.
- Startup schema creation and column migration are separate steps, not one atomic transaction.
  Keep a verified database backup before upgrading.

## AI tools used

- GitHub Copilot: specification and implementation.
- Claude: drafting prompts and reviewing specifications, plans and progress reports.

## Screenshots

Capture synthetic-data screenshots of sign-in, dashboard, job creation, upload/review, evidence and
summary, status history, and filters. Do not capture credentials or real personal data.
The intended [docs/screenshots](docs/screenshots) directory does not yet exist; create it
when saving the screenshots.
