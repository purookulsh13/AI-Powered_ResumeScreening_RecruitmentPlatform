# Resume Screening — Milestone 1

Local, decision-support-only HR application. Only account administration, sign-in, and
job management are implemented so far. Use synthetic data only.

## Prerequisites

- Windows PowerShell, Python 3.12.4, and npm. The existing system Node 20.15.1 can
  bootstrap the project; the frontend installs its own Node 22.24.0 and Angular 21.2.28.
- Network access to install the declared Python and npm packages.

## Setup

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
notepad .env
```

In `.env`, set `ADMIN_LOGIN` and `ADMIN_PASSWORD` to credentials you choose. Do not commit
this file. `DATABASE_PATH` defaults to `backend/data/screening.db`; the SQLite schema is
created automatically. The Gemini and resume-storage variables in `.env.example` are
reserved for later milestones and are not used in Milestone 1.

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
..\.venv\Scripts\python.exe -m app.seed_admin
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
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

## Check Milestone 1

1. Sign in as Admin, add an HR account, and test deactivate/reactivate.
2. Sign out and sign in as HR. Create a job with a title, comma-separated required skills,
   and minimum and maximum experience.
3. Edit it, then delete it and confirm the prompt. Jobs with applications cannot be deleted.
4. Open two HR sessions, edit the same job in both, save one, and confirm the other reports
   a stale version and offers Reload without discarding the unsaved form.

Run the automated checks:

```powershell
cd E:\HR_ResumeScreening\backend
..\.venv\Scripts\python.exe -m pytest tests\test_auth_admin_jobs.py -q

cd E:\HR_ResumeScreening\frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js test --watch=false
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js build
```

## Current implementation and limitations

- FastAPI uses SQLite, server-side sessions, Argon2 password hashes, role checks, and
  a session-bound XSRF cookie/header. The Angular app accesses the API through the proxy.
- Read [backend/app/main.py](backend/app/main.py), [backend/app/api](backend/app/api),
  [backend/app/db.py](backend/app/db.py), [backend/app/models.py](backend/app/models.py),
  [backend/app/core/security.py](backend/app/core/security.py), and
  [frontend/src/app/app.ts](frontend/src/app/app.ts) for the main implementation.
- Resume upload, candidate profiles, extraction, matching, summaries, search, statuses,
  B3 and B4 are not implemented or tested yet. Existing protected-file and candidate
  access cannot be verified until those routes exist.
- A GitHub repository and submission deliverables are still pending.
- AI tool used for development: GitHub Copilot, for specification and implementation work.
