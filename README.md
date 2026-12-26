# Resume Screening

Local, decision-support-only HR application. Sign-in, jobs, a searchable skill catalog,
PDF upload, candidate review and application filters are implemented. Use synthetic data only.

## Prerequisites

- Windows PowerShell, Python 3.12.4, and npm. The existing system Node 20.15.1 can
  bootstrap the project; the frontend installs its own Node 22.24.0 and Angular 21.2.28.
- Network access to install the declared Python and npm packages.

## Setup

From the project root:

```powershell
if (-not (Test-Path .ven\Scripts\python.exe)) { python -m venv .ven }
.\.ven\Scripts\python.exe -m pip install -r backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

In `.env`, set `ADMIN_LOGIN`, `ADMIN_PASSWORD`, `GEMINI_API_KEY`, and `GEMINI_MODEL`.
Never commit or share the key or password. `DATABASE_PATH` and `RESUME_STORAGE_PATH` default
to private local paths under `backend/data/`; the schema is created automatically.
`SESSION_SECRET` is currently unused. Gemini receives the synthetic resume text for extraction.

Install the frontend dependencies from `frontend`:

```powershell
cd frontend
npm exec --yes --package=node@22.24.0 --package=npm@11.6.2 -- npm install --no-audit --no-fund
```

The project-local Node runtime is used for Angular commands; no system Node installation is
changed.

## Run

In one PowerShell terminal:

```powershell
cd E:\HR_ResumeScreening\backend
..\.ven\Scripts\python.exe -m app.seed_admin
..\.ven\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The seed command creates the first Admin only if none exists. It reads the credentials
from `.env` and does not print the password.

In a second terminal:

```powershell
cd E:\HR_ResumeScreening\frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js serve --host 127.0.0.1
```

Open `http://127.0.0.1:4200`. The Angular development server proxies `/api` requests to
FastAPI. To stop either server, press `Ctrl+C` in its terminal.

## Check Milestone 2

1. Sign in as Admin and add an HR account. Sign in as HR and create a job. Type `JS`,
   select `JavaScript`, and set its requirement type and weight. Add a new skill only by
   explicitly choosing Add.
2. Upload `test-data\synthetic\01-complete.pdf`. Review the original values and source
   lines, correct a field, and retry extraction; confirm the correction remains.
3. Upload the same file for the same job; confirm the duplicate is blocked.
4. Upload `test-data\synthetic\05-scanned-image-only.pdf`; confirm the scan message
   and manually enter the missing details.
5. Open two sessions, edit the same profile in both, and confirm the stale save is blocked
   while its draft remains visible.

All six synthetic PDFs are in [test-data/synthetic](test-data/synthetic).

Run the automated checks:

```powershell
cd E:\HR_ResumeScreening\backend
..\.ven\Scripts\python.exe -m pytest tests -q

cd E:\HR_ResumeScreening\frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js test --watch=false
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js build
```

## Current implementation, known limitations and next steps

- FastAPI uses SQLite, server-side sessions, Argon2 password hashes, role checks, and
  a session-bound XSRF cookie/header. The Angular app accesses the API through the proxy.
- SQLite and local PDF storage are for local use. Deployment would need PostgreSQL and
  persistent or object storage for resumes; neither is implemented in this submission.
- Read [backend/app/main.py](backend/app/main.py), [backend/app/api](backend/app/api),
  [backend/app/services](backend/app/services), [backend/app/db.py](backend/app/db.py),
  [backend/app/models.py](backend/app/models.py),
  [backend/app/core/security.py](backend/app/core/security.py), and
  [frontend/src/app/app.ts](frontend/src/app/app.ts) for the main implementation.
- Image-only PDFs cannot be OCRed; HR can enter the details manually. Candidates without
  email can be duplicated. A conflicting retry leaves the application without the conflicting
  email. Total experience is not stated unless the resume explicitly states it or HR enters it.
- Skill comparison and experience labels are available in candidate review. Matching uses
  Gemini and code-verifies the quoted skill evidence; an input-version check marks stored
  results Outdated after changes. Automated checks mock Gemini; the user reported a successful
  live synthetic-resume check. The shared analysis lock is not implemented,
  so concurrent matching is not yet safe.
- HR can change an application status and view its history in candidate review. Summary
  generation and cited verified skill evidence are available; automated tests mock Gemini,
  and the user reported a successful live summary check. AI wording may still be inaccurate;
  HR must review it against the evidence.
- The application list can be filtered by job, status, profile skills and experience label.
  Any selected skill can match, including aliases and HR corrections; different filter
  categories are combined. Extracted profile skills may be unverified. Browser verification
  of these filters remains pending.
- Routed navigation, saved jobs, grouped status, multi-file upload, account profile editing
  and theme selection are deferred and not implemented. B3 and B4 are also deferred.
  The skill picker is not yet integrated with B3 match overrides.
  Their planned behavior and dependencies are in [tasks.md](specs/001-resume-screening/tasks.md).
- Some submission deliverables and final verification are still pending.
- AI tool used for development: GitHub Copilot, for specification and implementation work.

## Screenshots to capture

After each relevant workflow is implemented, use synthetic data and capture sign-in, job
creation with skill chips, upload and candidate review, evidence, manual status changes,
and search/filter results. Do not capture credentials or real personal data. Screenshots
are still to be taken by the user.
