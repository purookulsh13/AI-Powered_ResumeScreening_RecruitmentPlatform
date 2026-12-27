# Technical deep dive

**Target: 9 minutes 55 seconds.** Times include screen transitions. Use the linked files
to support the explanation; do not display configuration files, keys or passwords.

## 1. Opening: the problem (0:35)

**Show on screen:** Synthetic HR dashboard and a synthetic application review.

**Say:**

> A resume screening tool should save HR time without making the hiring decision.
> My application organizes applications, compares skills and shows the resume evidence
> behind a result. HR checks the evidence and decides what to do.
>
> I will follow a synthetic resume through the system, separating what Gemini does from
> what the application checks using fixed code.

## 2. Architecture and technology (1:20)

**Show on screen:** This diagram and the
[architecture section](../../README.md#architecture-and-technology).

```text
HR / Admin browser
       |
       | Angular + TypeScript, same-origin /api proxy
       v
FastAPI: sessions, role checks, validation and workflow
   |                  |                   |
   v                  v                   v
SQLite           Private PDF files     Gemini API
records          served through API    extraction and matching
   ^                  |                   |
   |                  v                   v
   +---------- pypdf text -> code verification
                              |
                              v
                  HR review and deterministic summary
```

**Say:**

> I think of the architecture in three parts. Angular is the frontend: the screens and
> forms that HR and Admin use. FastAPI is the backend: it receives requests, checks
> permissions and carries out the workflow. SQLite is the database: it keeps the
> records after the app closes. PDF files are stored separately in a private local folder.
>
> The browser sends requests through a local development proxy to the backend. The backend
> reads the PDF with pypdf and calls Gemini with resume text; the browser never needs the
> provider credential. Gemini can also suggest an unknown skill using the typed search
> term. HR must confirm a suggestion before it is saved.
>
> This stack fits the approved local-first design. SQLite needs no separate database
> server, but local files and SQLite are not a complete hosted deployment. A managed
> database and persistent object storage are alternatives for deployment, not features
> I have implemented. I have not benchmarked other frameworks or AI providers.

## 3. Data, API and access (1:30)

**Show on screen:** The data-model table in the
[project README](../../README.md#data-model) and
[API dependencies](../../backend/app/api/dependencies.py) and
[authentication endpoints](../../backend/app/api/auth.py).

**Say:**

> A job stores its required skills and experience range. A candidate links to an
> application for a job; the application links to its resume, extraction attempts,
> corrections, comparisons, summary and status history. Other tables store accounts,
> sessions, access requests and audit events.
>
> Keeping corrections separate matters: if HR corrects a name and retries extraction,
> the retry must not silently replace that correction. The latest extraction and the
> effective HR-corrected profile are distinguishable.
>
> An API is the set of routes the screen uses to ask the backend to do work. For example,
> one route uploads an application for a job; another returns its PDF. Every protected
> route checks the session and role on the server, including the PDF route.
>
> A prospective HR user requests access and cannot sign in while pending. An Admin
> approves or rejects the request. The server checks allowed email domains, limits
> request attempts and returns the same public response for an otherwise valid duplicate.
> Sign-in uses a server-side session; protected changes also require an XSRF token.
> Admin has a limited, audited hired report, not general candidate-review access.

## 4. PDF-to-extraction pipeline (1:45)

**Show on screen:** [PDF processing](../../backend/app/services/pdf_processing.py),
[upload endpoint](../../backend/app/api/applications.py) and
[extraction service](../../backend/app/services/extraction.py).

**Say:**

> First, HR chooses a job and uploads a PDF. The backend checks its file extension,
> content type, PDF signature and size; the limit is 20 megabytes. Pypdf then extracts
> text. Empty, encrypted and corrupt PDFs produce explicit errors. A valid image-only
> scan is retained for manual entry, but there is no OCR to read the image.
>
> Next comes the AI step. The extraction prompt tells Gemini to return only name, email,
> phone, explicitly stated total experience and skills. If a field is not stated, the
> prompt asks for an empty value rather than a guess. For total experience, it also asks
> for a supporting excerpt and excludes ambiguous ranges.
>
> The resume is treated as untrusted data: the prompt tells Gemini to ignore instructions
> inside it. The app supplies a JSON schema, which is like a form describing the expected
> fields and types. Pydantic validates the returned structure and rejects extra fields.
> Code then checks extracted values against resume text; unsupported total experience is
> cleared. Schema validation checks the shape, not whether every answer is true.
>
> An AI failure does not by itself discard an accepted resume. HR sees the failure and
> can retry or enter details. A prompt and these checks reduce risk; they do not guarantee
> immunity to malicious text or eliminate extraction errors.

## 5. Matching and evidence (1:50)

**Show on screen:** [Matching prompt and validation](../../backend/app/services/matching.py)
and [evidence checks](../../backend/app/services/evidence.py).

**Say:**

> After a readable upload, the backend compares the resume with the job's skills, even
> if the profile is incomplete. Gemini receives the full extracted text, required skill
> names and catalog aliases. It is asked for one result per skill and a supporting quote,
> not a score, ranking or hiring recommendation. Code validates the response and rejects
> missing or invalid results.
>
> Here is the important difference between an AI claim and verified evidence. Suppose
> Gemini says Python is matched and supplies a quote. Fixed code searches for that quote
> in the extracted resume text and checks that it includes the skill or an allowed alias
> as a whole term. It normalizes case and whitespace and returns the original source line.
> If the quote cannot be substantiated, the match is unverified. Ambiguous aliases also
> need HR review. If the AI says a skill is missing but catalog search finds a verified
> occurrence, the app rejects that response and asks for a retry.
>
> The must-have label is computed by code from current results: all found, some missing,
> or cannot verify. Missing means “not found in resume,” not that the person lacks the
> skill. Unreadable, outdated or unresolved evidence leads to “Cannot verify.” HR can
> open the PDF and check context. A verified text occurrence does not prove a candidate
> has that skill, and PDF reading order can still be imperfect.

## 6. Fixed logic, failures and concurrency (1:25)

**Show on screen:** [Profile logic](../../backend/app/services/profile.py),
[summary generation](../../backend/app/services/summary.py) and
[application endpoints](../../backend/app/api/applications.py).

**Say:**

> Fixed code compares stated or HR-entered experience with the job range and builds the
> evaluation summary. The summary uses current match results and verified source lines;
> it is not a new AI-written narrative. A complete profile and current comparison are
> required. Changed inputs can make analysis outdated, so HR must rerun it.
>
> The optional suggested review order is also calculated in code from skill weights and
> verified matches. It is off by default, does not use experience, and keeps unresolved
> applications separately visible. It is not a final hiring ranking. Only HR changes status.
>
> Concurrency means two actions happening at the same time. A time-limited lock prevents
> matching and summary generation from overlapping for one application. Version checks
> reject stale edits, and input snapshots can mark results outdated if the job changes
> during analysis. SQLite transactions protect operations such as request approval.
> Service failures and quota errors are reported; an uncertain upload should be checked
> before retrying.

## 7. Security, tests and close (1:30)

**Show on screen:** [Backend tests](../../backend/tests),
[frontend tests](../../frontend/src/app/app.spec.ts), and the
[verification and limitations](../../README.md#limitations) in the project README.

**Say:**

> Resume text is sent to Gemini for extraction and matching, so this is not an offline
> or zero-disclosure system. For this project I use synthetic data only. Passwords are
> hashed, the provider credential stays on the backend, and audit records are designed
> to avoid resume content and sensitive request values. Access-request limiting uses the
> direct peer address; trusted reverse-proxy support is not implemented.
>
> Backend tests cover evidence, invalid PDFs, duplicate email handling, permissions,
> stale results and concurrency. Frontend tests cover components and workflows. The
> project records 142 backend tests and 75 frontend tests passing, and a successful build
> with budget warnings. These are recorded results, not a new run for this presentation.
> Automated AI tests mock Gemini, so they do not prove live accuracy.
>
> Direct correction of a skill-match result and embedding-based retrieval are not built.
> My next step is a complete synthetic live-AI and filter walkthrough, followed by review
> of the documented dependency and deployment risks. I present the app as decision
> support, not an automated hiring system.

## Optional deeper explanations

These are additional talking points to insert into the relevant section or use for
questions. Their times are **not included** in the 9:55 main script.

### A. Why validate AI output? (0:40)

**Show on screen:** [Extraction schema](../../backend/app/schemas.py) and
[extraction service](../../backend/app/services/extraction.py).

**Say:**

> A schema defines what a valid answer looks like: for example, skills must be a list,
> and the model must not add unexpected fields. That lets code reject malformed output
> instead of passing arbitrary text to the rest of the app.
>
> But a well-formed answer can still be wrong. I therefore check extracted values against
> the resume text and ask HR to review them. A prompt tells the model not to follow
> instructions in the resume, but it is not a security guarantee.

### B. How do aliases and source lines work? (0:45)

**Show on screen:** [Skill catalog](../../backend/app/services/skills.py) and
[evidence checks](../../backend/app/services/evidence.py).

**Say:**

> A catalog stores canonical skill names and known variants. For example, JavaScript
> has the alias JS. When Gemini proposes a match, code checks that the quote occurs in
> the extracted text and contains the skill or a permitted variant. It then displays
> the original resume line, not an invented explanation.
>
> Some short aliases have multiple meanings. Those need HR review rather than being
> treated as verified proof. A matching word alone cannot establish proficiency.

### C. How are duplicate uploads handled? (0:45)

**Show on screen:** [Upload endpoint](../../backend/app/api/applications.py) and
[upload queue](../../frontend/src/app/app.ts).

**Say:**

> There are two different checks. In the upload queue, selecting a file with the same
> name, size and modification time does not add it again. On the backend, a
> source-verified extracted email can link to an existing candidate. The same candidate
> and job is blocked, as is another open application.
>
> This is not content-based duplicate detection. A resume with no verified email may
> still create a duplicate, so HR must review the records.

### D. What happens when two people work at once? (0:45)

**Show on screen:** [Analysis locks and snapshots](../../backend/app/db.py) and
[application endpoints](../../backend/app/api/applications.py).

**Say:**

> Imagine one person starts a comparison while another changes the job requirements.
> The system saves a snapshot of the inputs used for analysis and can label the result
> outdated when those inputs change. HR can then run the comparison again.
>
> A per-application analysis lock limits overlapping analysis, and version checks reject
> stale edits. If a lock expires, the old analysis cannot publish using that expired
> ownership. Tests cover these cases, although tests cannot prove every race is impossible.
