# Research: Human-Controlled Resume Screening

**Date**: 2026-12-25  
**Status**: Approved decisions transcribed; alternatives below are scope boundaries, not new choices.

## Purpose

Record the approved technology decisions and their documented rationale. The approved source
documents fix the stack. They do not record benchmarks or a comparative evaluation, so this file
does not claim that alternatives were experimentally tested.

## Technology Decisions

### Frontend: Angular

- **Decision**: Use Angular only.
- **Rationale**: It provides a structured, typed frontend for the HR workflow and built-in
  XSRF cookie/header support. The Angular development server can proxy same-origin `/api`
  requests to the local backend.
- **Alternatives considered**: React is explicitly prohibited by the constitution. No other
  frontend choice is approved.

### Backend: FastAPI with Python

- **Decision**: Use FastAPI.
- **Rationale**: The approved design selects it for readable server code, request validation,
  and integration with PDF processing and Gemini.
- **Alternatives considered**: No alternative backend framework is approved or benchmarked.

### Persistent storage: SQLite and private local PDF storage

- **Decision**: Use SQLite for persistent application data and a private local directory for
  PDFs.
- **Rationale**: This supports durable local operation without a separately managed database
  service. Stored files remain outside public/static assets and are served only after backend
  authorization.
- **Alternatives considered**: A separately managed database or public/static PDF storage is
  not part of the approved local-only design.

### AI provider: Gemini API

- **Decision**: Use the Gemini API; the user supplies the credential. Text and embedding model
  names are configurable in backend-only configuration.
- **Rationale**: Gemini is the provider selected for structured extraction, matching,
  and optional B4 embeddings. Summaries are deterministic. Free-tier availability and quotas can affect
  processing; failures must remain visible and permit retry/manual entry where specified.
- **Alternatives considered**: No other provider is approved or comparatively evaluated.

### PDF text extraction: pypdf; no scanned-document OCR

- **Decision**: Use pypdf for ordinary PDF text extraction. Do not add OCR.
- **Rationale**: This keeps the local PDF path simple. Image-only/scanned PDFs receive a clear
  message and can proceed through manual entry.
- **Implementation**: The supported range is `>=7.2.0,<8`; the lockfile selects 7.2.0,
  the first patched release for GHSA-vxwm-8m4v-3m2w. The backend tests passed with this version
  on 2026-12-27 (102 passed), including checks for synthetic two-column and scanned PDFs.
  The two-column check verifies selected text, not reading order or general extraction accuracy.
- **Alternatives considered**: OCR is explicitly out of scope. Word documents and direct image
  uploads are also out of scope.

### B4 retrieval: SQLite-stored embeddings and application-side cosine similarity

- **Decision**: When approved B4 work is reached, store resume chunks and Gemini embeddings in
  SQLite and retrieve passages using application-side cosine similarity.
- **Rationale**: This keeps retrieval inspectable and avoids adding a separate vector database.
  Retrieved passages are supplied to the one canonical matching step. If retrieval is not
  functional within three hours after B4 work begins, use the full-resume fallback and disclose
  the limitation.
- **Alternatives considered**: A separate vector database is not selected. A second match
  result is not an alternative; it is expressly prohibited.

### Testing tools

- **Decision**: Use pytest for backend tests and Angular CLI tests/build for frontend checks.
- **Rationale**: These are the test tools selected for the respective application stacks.
- **Alternatives considered**: No checked-in Playwright suite exists. Use focused existing
  runner tests and browser checks rather than adding a new test dependency for UX expansion.

### Skills, navigation and themes

- **Decision**: Use a SQLite skill catalog with explicit aliases, in-page Angular navigation
  and CSS custom properties with browser-local theme preferences and an Admin platform default.
- **Rationale**: These meet the requested workflows within the fixed stack and avoid a
  heavyweight component or theme library. The database migration preserves existing records.
- **Alternatives considered**: Unconfirmed free-text splitting and additional frameworks
  are not approved.

## Fixed Constraints

- The app runs locally; public deployment and public signup are excluded.
- The backend alone accesses SQLite, private PDFs, and Gemini credentials.
- Resume text and retrieved passages are sent to Gemini when an approved AI feature uses them;
  uploaded PDFs and derived data otherwise remain local.
- No private credential may be committed or exposed in browser code, API responses, or logs.
- Only synthetic candidate data may be used for development and demonstration.
