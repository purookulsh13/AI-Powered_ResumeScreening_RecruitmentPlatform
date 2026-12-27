# Technical deep dive

**Target: 9 minutes 20 seconds.** Times include screen transitions.

## 1. Opening: the problem (0:50)

**Show on screen:** Synthetic HR dashboard and a synthetic application review.

**Say:**

> When an HR team has a job opening and a pile of resumes, finding relevant skills is
> slow, and an unexplained AI answer is hard to trust. I built this local recruitment
> workspace to organize applications and show what the resume actually says. It does not
> hire or reject anyone. HR reviews the evidence and makes the decision.
>
> The key design choice is to separate the AI's suggestions from checks written in code.
> I will follow one resume through the system, then explain the privacy boundaries,
> failure cases and tests. The data in this presentation is synthetic.

## 2. Architecture and technology (1:15)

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

> Angular provides the interface and sends API calls through the local development proxy.
> FastAPI owns the workflow, authorization and validation. SQLite persists records, and
> PDF files stay in a private local directory. The backend calls Gemini with resume text;
> the browser never needs the provider credential. If a skill search has no catalog
> result, an AI suggestion can also be requested using only the typed term; HR must
> confirm it before it is saved.
>
> These choices fit the approved local-first design. SQLite avoids a separate database
> server, but it and local files are not a complete hosted deployment. A managed database
> and persistent object storage would be deployment alternatives, not features I have
> implemented. The spec fixes Angular, FastAPI, SQLite and Gemini; I have not benchmarked
> alternative frameworks or AI providers. The app uses pypdf rather than OCR, so it cannot
> read text from image-only scans.

## 3. Data, API and access (1:05)

**Show on screen:** The data-model table in the
[project README](../../README.md#data-model) and
[API dependencies](../../backend/app/api/dependencies.py).

**Say:**

> Jobs have requirements and experience ranges. Candidates link to job applications,
> and each application has a resume, extraction attempts, separate HR corrections,
> matching results, summaries and status history. Other tables support accounts, sessions,
> access requests and audit events. This separation matters: a retry can add a new
> extraction without silently replacing HR corrections.
>
> A prospective HR user submits a request; it stays pending until an Admin confirms and
> approves it. The public response does not reveal whether an otherwise valid request is
> a duplicate. The server validates allowed email domains and rate-limits submissions.
> Sign-in creates a server-side session and cookies. Protected changes require an XSRF
> token, and backend role checks guard routes and PDF downloads. Admin and HR access are
> different; the Admin reports include a narrowly scoped, audited hired list, not general
> candidate-profile access.

## 4. PDF-to-extraction pipeline (1:10)

**Show on screen:** [PDF processing](../../backend/app/services/pdf_processing.py),
[upload endpoint](../../backend/app/api/applications.py) and
[extraction service](../../backend/app/services/extraction.py).

**Say:**

> HR picks a job and uploads a PDF. The backend checks the extension, content type,
> file signature and size, then pypdf reads its text. Empty, encrypted or corrupt files
> produce explicit errors. A valid scan with no readable text is kept for manual entry,
> but there is no OCR.
>
> For readable text, Gemini is asked for only name, email, phone, stated total years of
> experience and skills. The prompt marks the resume as untrusted data, tells the model
> to ignore instructions inside it and asks it not to fill gaps. The backend supplies a
> JSON schema and validates the response with Pydantic. A prompt is not a guarantee
> against malicious input or incorrect output, so the subsequent checks still matter.
>
> The resume and application are saved even when extraction fails. The interface exposes
> the failure and allows HR to retry or enter details manually.

## 5. Matching and evidence (1:25)

**Show on screen:** [Matching prompt and validation](../../backend/app/services/matching.py)
and [evidence checks](../../backend/app/services/evidence.py).

**Say:**

> After a readable upload, the backend runs a comparison against the job's skills.
> Gemini receives the full extracted resume text, required skills and known aliases.
> Its prompt asks for one result per skill, a supporting quote, and no score, ranking or
> hiring recommendation. The response is schema-validated and checked for missing or
> invalid results.
>
> Fixed code then checks the proposed quote against the extracted text and checks that
> the skill or an allowed alias appears as a whole term. Matching normalizes case and
> whitespace; the displayed source line comes from the resume text. A quote that cannot
> be substantiated is unverified, not proof. Ambiguous aliases also require HR review.
> The code can reject an AI response that says a skill was not found when its own
> catalog search finds a verified occurrence.
>
> “Not found in resume” is deliberately different from saying the person lacks a skill.
> The must-have label is computed in code from current verified results; unresolved,
> outdated or unreadable results produce “Cannot verify.” HR can open the PDF and check
> the context. These checks improve traceability but do not prove that the resume itself
> is accurate or that extraction always preserves the right reading order.

## 6. Fixed logic, failures and concurrency (1:25)

**Show on screen:** [Profile logic](../../backend/app/services/profile.py),
[summary generation](../../backend/app/services/summary.py) and
[application endpoints](../../backend/app/api/applications.py).

**Say:**

> The experience label, must-have label and evaluation summary are fixed application
> code, not an AI narrative. The summary uses current match results and their verified
> source lines; a complete profile and current comparison are required before it can
> be generated. HR corrections are marked separately from original extraction. If
> inputs change, existing analysis can be marked outdated and must be rerun.
>
> The app also has an optional, explicitly opened suggested review order based on
> configured skill weights and verified matches. It is decision support, not a final
> hiring ranking; unresolved applications remain separately visible. No AI output or
> score changes an application status.
>
> For competing operations, a time-limited per-application analysis lock prevents
> overlapping matching and summary work. Version checks protect edits, and input
> snapshots identify results made stale by changes during analysis. SQLite transactions
> protect decisions such as approving an access request. If a service call fails or
> reaches its quota, the app reports the problem rather than presenting a fabricated
> success. An uncertain upload needs checking before retrying.

## 7. Security, tests and close (2:10)

**Show on screen:** [Backend tests](../../backend/tests),
[frontend tests](../../frontend/src/app/app.spec.ts), and the
[verification and limitations](../../README.md#limitations) in the project README.

**Say:**

> The system is for local use with synthetic data. Resume text is sent to Gemini for
> extraction and matching, so I would not describe this as an offline or zero-disclosure
> system. The backend keeps credentials out of the frontend, hashes account passwords,
> limits access requests and uses role checks. Audit records are designed to avoid resume
> content and sensitive request values. Rate limiting uses the direct peer address; trusted
> reverse-proxy support is not implemented.
>
> The backend tests cover cases including invalid PDFs, scanned documents, evidence
> verification, duplicate email handling, permissions, stale results and concurrent
> operations. Frontend tests exercise components and workflows. The recorded project
> verification reports 142 backend tests and 75 frontend tests passing, and a production
> build passing with bundle and component CSS budget warnings. Those are the recorded
> results, not a fresh run for this presentation. Automated AI tests mock Gemini.
>
> The biggest remaining check is a real synthetic-data run against the configured
> Gemini service, including the complete review and filter journey. Direct correction
> of a skill-match result and embedding-based retrieval are not implemented. The project
> also documents dependency alerts and deployment limitations. My next step is to verify
> the live workflow, address the reported risks and assess extraction quality with a
> broader synthetic set. Until then, I present this as assistive software, not an
> automated hiring system.
