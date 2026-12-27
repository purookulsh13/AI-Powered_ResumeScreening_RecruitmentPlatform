# SDLC approach

**Target: 5 minutes 30 seconds.** Times include screen transitions.

## 1. Opening: why start with a spec (0:40)

**Show on screen:** [Project constitution](../../.specify/memory/constitution.md).

**Say:**

> For a recruitment tool, a working screen is not enough. I need to know what the
> system is allowed to do, what evidence it shows and who remains responsible for a
> decision. I used spec-driven development to make those rules visible before building.
>
> The constitution sets the boundaries: approved scope, human-controlled decisions,
> verified evidence, privacy and honest reporting. It also says the constitution is
> a set of requirements, not proof that the implementation is complete.

## 2. From requirements to an approved plan (1:05)

**Show on screen:** [Core specification](../../specs/001-resume-screening/spec.md),
[research](../../specs/001-resume-screening/research.md),
[plan](../../specs/001-resume-screening/plan.md) and
[tasks](../../specs/001-resume-screening/tasks.md).

**Say:**

> I started with the user's goal and turned it into stories, acceptance scenarios and
> edge cases. I used clarifications to make uncertain behavior explicit, rather than
> treating assumptions as facts. The spec records both the baseline and later approved
> changes, so I check the newer superseding sections instead of assuming every older
> paragraph still describes the current interface.
>
> The research documents the chosen stack and scope boundaries. The plan maps the
> workflow to APIs, storage and validation; the task list breaks implementation and
> checks into smaller steps. Approval gates separate these phases. For a later change,
> I update the spec and obtain approval before changing code. The goal is traceability,
> not paperwork for its own sake.

## 3. Example: evidence and human control (0:55)

**Show on screen:** The evidence and HR insights sections of the
[core specification](../../specs/001-resume-screening/spec.md), then
[evidence checks](../../backend/app/services/evidence.py).

**Say:**

> One important decision was how to represent a missing or uncertain skill. The spec
> says “not found in resume,” not “the candidate does not have it.” It also requires
> source evidence and marks unsupported quotes unverified. In code, I check the quote
> and skill against the extracted text; HR can open the original PDF.
>
> A later approved change made comparison automatic after upload, even for an incomplete
> profile. The spec also defines a “Cannot verify” outcome and keeps status changes manual.
> An optional weighted review order exists, but it is not a final hiring decision.
> These rules let the tool assist without quietly making the decision for HR.

## 4. Example: changing access safely (1:05)

**Show on screen:** [HR access request specification](../../specs/003-hr-access-requests/spec.md),
[research](../../specs/003-hr-access-requests/research.md) and
[tasks](../../specs/003-hr-access-requests/tasks.md).

**Say:**

> Another example is the change from Admin-created HR accounts to access requests.
> The approved spec spells out pending, approved and rejected states, domain checks,
> duplicate responses and preservation of existing logins. Its research compares storing
> requests separately with creating inactive users; the chosen design keeps pending
> requests out of the sign-in user table.
>
> The tasks include backup before migration, validation, transactional approval, privacy
> checks and tests for concurrent decisions. Existing logins remain usable, while a newly
> approved user signs in with a work email. Rejected request hashes are cleared from the
> live row, but the documentation does not claim forensic erasure from old backups or
> journals. That qualification is part of the design, not an afterthought.

## 5. Build, test and fix (1:05)

**Show on screen:** [Backend upload tests](../../backend/tests/test_uploads.py),
[access request tests](../../backend/tests/test_access_requests.py),
the [project README](../../README.md#end-to-end-check), and Git history showing commits
`c748678`, `5609c31`, and `45c0f08`.

**Say:**

> Implementation proceeded in increments, with focused tests and later full checks.
> Git history records a concurrency-hardening commit, a pypdf upgrade to a patched
> release, and the HR access-request implementation. The tests cover evidence, stale
> writes, retries, authorization and concurrent requests; they are evidence for those
> cases, not proof that every situation is safe.
>
> The README records 142 backend tests and 75 frontend tests passing, and a successful
> build with budget warnings. It also says the automated AI tests use mocks and that
> live AI and the complete browser journey were not independently verified in that
> documentation run. I would rerun and date the checks before making a current claim.

## 6. My role, AI assistance and closing (0:40)

**Show on screen:** [AI tools used and limitations](../../README.md#ai-tools-used).

**Say:**

> I set the requirements, made scope decisions, reviewed the specifications and approved
> the stages. I used GitHub Copilot to assist with specification and implementation,
> and the project records Claude as assistance for prompts and document review. I am
> still responsible for reviewing their output, testing it and explaining its limits.
>
> The next step is a clean, synthetic live-AI walkthrough and further review of the
> documented dependency and deployment risks. The process makes decisions and evidence
> easier to trace; it does not replace human judgment.
