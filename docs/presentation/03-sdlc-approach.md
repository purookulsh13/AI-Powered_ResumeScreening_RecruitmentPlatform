# SDLC approach for beginners

**Target: 5 minutes 50 seconds.** Times include screen transitions.

## 1. What is SDLC? (0:40)

**Show on screen:** This simple lifecycle:

```text
Understand the need -> Plan and design -> Build -> Test -> Use and improve
          ^                                                    |
          +---------------- Feedback and changes --------------+
```

**Say:**

> Imagine building a house. I would first ask who will live there and what they need or requirement.
> Then I would agree on a plan, build it, check that it is safe, and repair or improve
> it after people start using it.
>
> Software has a similar process called the Software Development Life Cycle, or SDLC.
> It is a way to organize work from an idea through building, testing and ongoing
> improvement. It is not necessarily a straight line: feedback can send me back to an
> earlier step.

## 2. How to use the lifecycle (0:50)

**Show on screen:** The lifecycle above and the
[project README](../../README.md#feature-status).

**Say:**

> To use SDLC on a project, I start by asking: who will use this, what problem do they
> have, and how will we know the solution works? Next, I decide what to build and how.
> Then I build small parts, test them against the agreed needs, and make the result
> available for use. Afterward, I collect feedback, fix problems and handle changes.
>
> For my project, the intended user is an HR person. The need is to review resumes
> against a job with visible evidence, while keeping hiring decisions with the person.
> This version runs locally; a public deployment is not something I am claiming.

## 3. What is spec-driven development? (0:55)

**Show on screen:** [Constitution](../../.specify/memory/constitution.md) and
[core specification](../../specs/001-resume-screening/spec.md).

**Say:**

> I used a more specific approach within that lifecycle: spec-driven development.
> A specification, or spec, is a written agreement about what the software should do
> and how to check it. It is like a blueprint; it guides the build but is not itself
> proof that the building is finished.
>
> My constitution records the project's governing rules, including privacy, evidence
> and human control. The spec turns the needs into user stories, examples and acceptance
> checks. When something is unclear, I clarify it instead of guessing. I seek approval
> before moving to the next phase; an approved change goes into the spec before code.

## 4. Example: turn a requirement into a check (0:55)

**Show on screen:** The evidence and HR insights sections of the
[core specification](../../specs/001-resume-screening/spec.md), then
[evidence checks](../../backend/app/services/evidence.py).

**Say:**

> For example, “show matching skills” is too vague on its own. What if the AI invents
> a quote, or a skill is not mentioned? The spec says the app must check evidence
> against the resume. If a quote cannot be verified, it is labeled unverified. If a
> skill is not found, that does not mean the candidate does not have it.
>
> I can now test those examples instead of judging only whether the screen looks good.
> A later approved change made comparison run automatically after upload, but HR still
> changes the application status. The result is assistance with evidence, not an
> automatic hiring decision.

## 5. From blueprint to working software (1:00)

**Show on screen:** [Research](../../specs/001-resume-screening/research.md),
[plan](../../specs/001-resume-screening/plan.md),
[tasks](../../specs/001-resume-screening/tasks.md), and the
[HR access request spec](../../specs/003-hr-access-requests/spec.md).

**Say:**

> After the spec, I document the chosen approach in research and a plan. The plan
> describes how the screens, server and storage fit together. I break it into tasks:
> small pieces that can be built and checked. I review each stage against the agreed
> requirements rather than adding unrelated features.
>
> A real change was replacing Admin-created HR accounts with access requests. Before
> implementation, the updated spec defined pending requests, Admin approval or rejection,
> and keeping existing logins. The tasks included a backup before updating stored data,
> implementation and tests. The app creates an active account only after approval.
>
> The newer spec supersedes the older account-creation flow. That is why I check the
> latest approved change instead of relying on an outdated section alone.

## 6. Test, fix and improve (0:45)

**Show on screen:** [Upload tests](../../backend/tests/test_uploads.py),
[access request tests](../../backend/tests/test_access_requests.py), and
the [recorded verification](../../README.md#end-to-end-check).

**Say:**

> Testing asks whether the software behaves as agreed, including when things go wrong.
> My tests cover examples such as unreadable PDFs, unsupported evidence, permissions and
> two people acting at the same time. Git history records a concurrency-hardening change
> and a later update to a patched PDF library.
>
> The README records passing backend and frontend tests and a build with warnings. Those
> are earlier results, not a fresh run. The AI tests use substitutes, or mocks; they do
> not establish live Gemini accuracy. An image-only scan still needs manual entry.

## 7. My role, AI help and next steps (0:45)

**Show on screen:** [AI tools used and limitations](../../README.md#ai-tools-used).

**Say:**

> My role was to set requirements, make scope decisions, review the documents and approve
> stages. I used GitHub Copilot to assist with specifications and implementation. The
> project also records Claude as assistance with prompts and document review. I remain
> responsible for checking their work and explaining its limits.
>
> My next step is to verify the complete workflow with synthetic data and the live AI
> service, then review the documented risks. SDLC gives me a repeatable way to learn
> from that feedback and improve the product.
