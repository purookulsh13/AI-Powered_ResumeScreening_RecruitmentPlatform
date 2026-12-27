# Presentation recording guide

## Recording order

1. [Technical deep dive](01-technical-deep-dive.md) — 8–10 minutes.
2. [End-to-end demo](02-end-to-end-demo.md) — 6–8 minutes.
3. [SDLC approach](03-sdlc-approach.md) — 5–6 minutes.

The timings are targets, including transitions and demo interaction. Rehearse and adjust
the delivery; do not claim a result that is not visible or independently verified.

## Setup and checks before recording

- [ ] Use an isolated, synthetic-only demo database and private PDF storage. Do not disturb
  an existing database; follow the backup and setup instructions in the
  [project README](../../README.md).
- [ ] Start the backend and frontend using the local run instructions in the project README.
  Verify that the intended browser tab points to that instance, not another running instance.
- [ ] Privately configure an allowed email domain and the Gemini service. Verify both are
  working without displaying configuration files, keys, passwords, terminals containing
  secrets, browser autofill, or password-manager prompts. Pause recording while entering
  any credentials, and resume only after the sensitive screen is gone.
- [ ] Prepare an Admin account and a fresh synthetic HR request with a unique work email
  and employee ID. Both the work and manager email domains must be allowed. Confirm the
  applicant is not already pending or registered. Requests are rate-limited; a repeat
  submission can receive the same generic response without creating a new request.
- [ ] Prepare a synthetic job and rehearse the demo using the
  [sample PDFs](../../test-data/synthetic). Use a fresh job and identifiers for the actual
  take, so earlier uploads do not accidentally trigger duplicate rules.
- [ ] Verify a live Gemini extraction and comparison, source-line display, correction,
  regenerated comparison and summary. AI output and service availability can vary. If
  anything fails, show the actual error and say the step is unverified; do not fake it.
- [ ] Rehearse the scanned-PDF and duplicate cases in the demo script. Candidate duplicate
  blocking depends on a verified extracted email; selecting the same file twice only checks
  file metadata and is not content-based duplicate detection.
- [ ] Verify the actual filters and Admin views with synthetic records; avoid displaying
  unrelated accounts, candidates, audit entries, local notifications or browser tabs.
- [ ] Verify the current test/build results if quoting numbers. The checked-in
  [project README](../../README.md) records earlier results and limitations, not a new run.
- [ ] Check the three scripts' links, pacing and screen transitions. Hide notifications,
  close unrelated windows, and keep only synthetic content visible.

The app has no scanned-PDF OCR or general duplicate-resume detection. Its automated AI
tests use mocks; a successful live demo is a separate check, not an accuracy benchmark.
