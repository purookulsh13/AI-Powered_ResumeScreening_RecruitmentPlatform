# Data Model: Human-Controlled Resume Screening

**Source**: [plan.md](./plan.md), §3

## Admin workspace data changes — implemented

Approved in [spec.md](./spec.md):

- `jobs.created_by` references `users.id` and is nullable for historical jobs;
  `jobs.is_archived` defaults to false. Archive/restore uses the existing job version.
  Implemented and migration-tested.
- `applications.uploaded_by` references `users.id` and is nullable for historical
  applications. Personal application counts include only the signed-in user's uploads;
  personal job counts include only their created jobs. Attribution and personal counts are
  implemented and tested.
- `audit_events`: opaque ID, nullable actor user ID, allowlisted action and target type,
  opaque target ID when known, structured allowlisted change metadata, and UTC timestamp.
  Entries are append-only and never contain arbitrary free text, candidate details, job skill
  names, filenames, credentials or resume content. Do not invent actors for failed logins.
  Implemented; database triggers reject updates/deletes and application writes validate
  action-specific metadata. Failed-login actors are unknown.
- `platform_settings`: one platform default theme used only when no browser preference exists;
  session duration and upload limit are read-only existing configuration, not stored secrets.
  Implemented with versioned updates.
- `notifications`: opaque ID, recipient Admin ID, allowlisted event type, safe event reference,
  UTC creation time and nullable read time. Each recipient's read state is separate.
  Implemented; each notification references a safe audit event.

The migration must retain all existing job, application, resume and status data and never
backfill an unverified person. Reports can use retained creation timestamps; deleted or
unattributed history cannot be reconstructed. A saved audit event and its associated mutation
must commit together where applicable.

## Conventions

- IDs are opaque identifiers.
- Timestamps are stored in UTC and rendered in the user’s local timezone.
- Candidate and application records are not deleted through the HR interface in this build.
- Candidate-facing profile details are resolved for each application from that application’s
  resume extraction and HR corrections. The candidate identity email is shared for matching.
- Every editable record has an integer `version` starting at `1`. Reads return the current
  version; edits submit the version they read. A version check and update are atomic. A stale
  edit changes nothing and returns `409 STALE_VERSION`.
- `input_version_snapshot` records the source resource identifiers and their versions or
  revisions captured when an analysis stage starts. Include relevant extraction identity,
  candidate and correction versions, job requirements and skill-weight versions, and, for
  summaries, the canonical match and match-correction versions actually used.

## Entities

### UserAccount

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identifier. |
| `login_name` | Unique login name. |
| `password_hash` | Salted password hash; never returned by an API. |
| `role` | `admin` or `hr`. |
| `is_active` | Inactive accounts cannot access protected routes. |
| `created_by`, `created_at`, `updated_at` | Account administration metadata. |

The first Admin is provisioned by the seed process from credentials supplied through
environment configuration. Admin creates HR accounts; there is no public registration.
My Profile shows only login name and role. Theme preference is stored in the browser, not
in this table.

### Session

| Field | Meaning and constraint |
|---|---|
| `id` | Opaque session identifier. |
| `user_id` | Account that owns the session. |
| `created_at`, `expires_at` | Session creation and expiry timestamps. |

Every protected request checks the account’s current active state; an existing session does
not preserve access after deactivation.

### LoginBackoff

The `login_backoff` table stores a login name, failed-attempt count, and optional expiry.
Five failures block that name for ten minutes; successful login or expiry clears the count.

Existing AI-generated summaries are retained and marked Outdated until regenerated as
deterministic summaries. A persisted summary format distinguishes the two.

### Candidate

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identity; allows a provisional candidate without an email. |
| `email_display` | Current identity email; nullable until supplied. |
| `email_normalized` | `email_display.strip().casefold()`; unique when non-null. No other email transformations are applied. |
| `version` | Integer starting at `1`; incremented atomically when candidate identity email changes. |
| `created_at`, `updated_at` | Identity record timestamps. |

Email collision is a conflict, never a profile merge. On upload or HR save, the authorized
HR user receives a reference to the existing candidate and the conflicting change is not saved.
Email-based identity matching is not duplicate-resume detection.

### Job

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identifier. |
| `title` | Job title. |
| `min_experience_years` | Non-negative inclusive lower bound. |
| `max_experience_years` | Non-negative inclusive upper bound; minimum must not exceed maximum. |
| `requirements_revision` | Incremented when skills or experience bounds change. |
| `version` | Integer starting at `1`; incremented atomically for job edits. |
| `created_at`, `updated_at` | Job timestamps. |

A job can be deleted only after confirmation and only if it has no applications.
Job edits use `Job.version`; skill/range changes also increment `requirements_revision`.

### SkillCatalog and SkillAlias

**Approved change, implemented**: catalog entries gain a category and aliases may
refer to multiple canonical entries. An alias tied to multiple meanings is ambiguous.
Existing job and catalog IDs remain unchanged; migration stops with a conflict report instead
of merging ambiguous existing identities. AI proposals remain transient until HR confirms.

`SkillCatalog` stores an ID, canonical display name, category and unique trimmed, case-folded
name. `SkillAlias` maps a variant and catalog ID; several entries may share an abbreviation.
Search also normalizes spacing, hyphens and simple plurals and tolerates limited long-term typos.
An authenticated HR user's explicit selection creates an entry; unknown skills are not
implicitly created by saving a job.

### JobSkill

| Field | Meaning and constraint |
|---|---|
| `id` | Stable identifier for an unchanged normalized requirement. |
| `job_id` | Owning job. |
| `display_name` | HR-visible required skill. |
| `normalized_name` | Trimmed and case-normalized comparison form; unique within a job. |
| `catalog_skill_id` | Catalog identity; a selected catalog entry cannot appear twice in a job. |
| `requirement_type` | `must_have` or `nice_to_have`; informational only, default `must_have`. |
| `weight` | B4 weight; default `1` and positive. |
| `version` | Integer starting at `1`; incremented atomically when the required skill or its B4 weight is edited. |

Reuse a skill identity when the normalized requirement is unchanged. A changed requirement
gets a new identity. A required-skill-set edit is guarded by `Job.version` and increments the
version of each changed existing `JobSkill`; a new skill starts at version 1. An independent
B4 weight edit is guarded by `JobSkill.version`.

During migration retain existing skill IDs, names, weights and versions. Existing skill names
are registered in the catalog without silently merging conflicting identities. An ambiguity
aborts migration without partial changes.

### SavedJob

`user_id`, `job_id`, and `created_at`; `(user_id, job_id)` is unique. Both identifiers are
foreign keys. Saving and listing always use the authenticated user's ID; deleting a job
removes its bookmarks. Bookmarks do not alter shared job visibility.

### Application

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identifier. |
| `candidate_id`, `job_id` | Foreign keys; the pair is unique, enforcing at most one application per candidate per job. |
| `status` | `New`, `In Review`, `Shortlisted`, `Interview`, `Offer`, `Hired`, or `Not Proceeding`; default `New`. |
| `status_changed_by`, `status_changed_at` | Actor and time for the latest manual HR change. |
| `version` | Integer starting at `1`; incremented atomically when application status changes. |
| `created_at` | Application creation time. |

Only `Hired` and `Not Proceeding` are closed. A different-job application is allowed only
when all prior applications are closed. A second application for the same job is always
blocked, including after closure.

### AnalysisLock

| Field | Meaning and constraint |
|---|---|
| `application_id` | Unique application identifier; at most one matching or summary run holds its lock. |
| `owner_token` | Opaque, unique identifier for this run; checked atomically before committing its outputs or releasing the lock. |
| `expires_at` | 90-second timeout after which the lock is recoverable; expired owners cannot publish outputs. |

Acquire atomically before matching or summary and return `409 ANALYSIS_IN_PROGRESS` if the
application is already locked. Matching and summary are separate actions using the same lock.
Release on success, failure, or timeout. After timeout or process interruption, an expired
lock can be replaced atomically; the previous owner cannot publish or release the replacement.
Changes to inputs during a run make its output `Outdated`.

### ApplicationStatusHistory

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identifier. |
| `application_id` | Application whose status changed. |
| `old_status`, `new_status` | Values from the allowed application status set. |
| `changed_by` | HR account that initiated the change. |
| `changed_at` | Status-change timestamp. |

Each HR status change appends one row. The latest row supplies the current status actor/time
shown with the application. AI operations never change status.

### Resume

| Field | Meaning and constraint |
|---|---|
| `id` | Primary identifier. |
| `application_id` | Owning application; one resume per accepted application. |
| `private_file_path` | Storage location outside public/static assets; never returned to the browser. |
| `byte_size` | Uploaded PDF size; at most 20 MB. |
| `content_type` | Must represent an accepted PDF upload. |
| `processing_state` | Resume extraction/processing state. |
| `extracted_text` | Text used for evidence checks and approved analysis. |

The PDF belongs to its application and is not overwritten by an upload for another
application. Reads pass through an authorized backend operation.

### ExtractionResult

| Field | Meaning and constraint |
|---|---|
| `id`, `resume_id` | Extraction-attempt identity and source resume. |
| `name`, `email`, `phone` | Original extracted values; each may be null. |
| `total_experience_years` | Non-negative total years explicitly stated in the resume; null if unstated or non-comparable. |
| `skills` | Explicitly stated skills; empty array when none are stated. |
| `experience_evidence` | Exact supporting excerpt for an explicitly stated total, otherwise null. |
| `verification_states_and_source_lines` | Code-checked verification state and source line for name, email, phone, skills, and experience evidence. |
| `processing_state`, `created_at`, `failure_code` | Attempt state, timestamp, and user-safe failure reason. |

Each extraction attempt is retained and linked to its resume. The extracted candidate details
are limited to name, email, phone, total years of experience, and skills. Experience evidence
is provenance, not an additional candidate detail. Reprocessing adds a result and never
overwrites HR corrections. On retry, source-verified email is compared with other candidates
using normalized email. A clash retains the existing application/resume, does not set or merge
the conflicting email, shows the existing candidate, and marks earlier matches and summaries
`Outdated`.

### FieldCorrection

| Field | Meaning and constraint |
|---|---|
| `application_id` | Application/resume profile being corrected. |
| `corrected_values` | HR corrections to name, phone, experience, and/or skills; separate from extracted values. |
| `version` | Integer starting at `1` for the application’s correction state; incremented atomically when corrected values change. |
| `editor_id`, `edited_at` | HR account and timestamp for the correction. |

The effective application profile is the latest extraction overlaid by saved HR corrections.
Corrections are distinct from original extraction values.

Email is the candidate identity field. An email correction updates identity only after the
normalized uniqueness check succeeds; the original extracted email remains in its extraction
result. A correction that includes email checks both `FieldCorrection.version` and
`Candidate.version` atomically. If either is stale or the normalized uniqueness check fails,
nothing is saved and no profiles are merged.

A new application for an existing candidate gets a separate resume, extraction result, and
correction set. It does not overwrite earlier resumes or corrections.

Completeness is derived from the effective profile: name, at least one of email/phone, and at
least one skill. Incomplete profiles remain visible but cannot be matched or summarized.

### MatchResult

| Field | Meaning and constraint |
|---|---|
| `application_id`, `job_skill_id` | Application and job requirement being matched. |
| `raw_ai_label` | AI output before any separate HR correction. |
| `evidence_quote` | Proposed quote; verification requires presence in the complete resume and a whole-word required skill or listed alias. |
| `evidence_verification_state` | Verified or `unverified` after code checks; case, spacing, and line-break differences are ignored. |
| `job_requirements_revision` | Revision used for this result. |
| `matching_run_id` | Analysis run that produced the result. |
| `version` | Integer starting at `1`; incremented atomically when this canonical result is re-run or corrected by B3. |
| `input_version_snapshot` | Versions/revisions of the source inputs used by the run, used to determine whether its output is `Outdated`. |
| `freshness_state` | `Current` or `Outdated`; Outdated when a source snapshot or job requirements revision is no longer current. |

There is one canonical current result per application and job skill. A proposed quote is
verified only if it exists in the complete resume text and contains the required skill or a
listed alias as a whole word.

An absent skill in readable text is worded “not found in resume”; if there is no readable
text, show “Cannot verify - no readable text” and no match percentage. A quote that fails verification is
“unverified” and does not count as a verified match or B4 score match.

### MatchCorrection (B3, Deferred; not implemented)

| Field | Meaning and constraint |
|---|---|
| `match_result_id` | AI result being corrected. |
| `hr_user_id`, `created_at` | HR actor and correction timestamp. |
| `corrected_label`, `evidence` | HR-selected result and supporting evidence; a matched override must pass the same resume-presence and whole-word checks. |
| `version` | Integer starting at `1`; incremented atomically when this correction is edited. |

When present, it supplies the effective result without replacing the AI result. A matched
override requires resume-present, whole-word evidence verified under the same normalization
rules. Re-runs do not delete corrections. Corrections remain applicable only to unchanged
normalized requirements; corrections for changed or removed requirements remain history but
do not apply to a new requirement. The first correction checks `MatchResult.version`; later
edits check `MatchCorrection.version`. Creating the first correction increments the matched
`MatchResult.version` atomically and starts `MatchCorrection.version` at 1.

The correction request supplies exactly one version field: `expected_match_version` when the
client observed no correction, or `expected_correction_version` when it observed one. In one
transaction, the server looks up whether the correction exists and checks the corresponding
field against that record's version. If the request contains the field for the other state, it
returns `409 STALE_VERSION` without writing, even when both numeric versions are equal.

### Summary

| Field | Meaning and constraint |
|---|---|
| `application_id` | Application summarized. |
| `summary_text`, `evidence_json` | Neutral summary and verified evidence copied from the source match results; Outdated summaries may refer to an earlier run. |
| `format` | `deterministic` for current-format summaries; `legacy_ai` for earlier AI-generated summaries, which are always Outdated. |
| `source_match_run_id`, `source_correction_ids` | Canonical match and HR-correction inputs used. |
| `job_revision`, `state` | Source job revision and freshness state; `state` is `Current` or `Outdated` when a source input changes. |
| `input_version_snapshot` | Versions/revisions of all source inputs used to generate this summary. |

A summary is generated from the same effective profile, experience comparison, and canonical
per-skill results. Displayed evidence comes from validated stored results, not quotes invented
by the summary call. If any source version differs when generation completes, the resulting
summary is marked `Outdated` and is not presented as current.

Before committing a matching or summary output, atomically confirm the run still owns an
unexpired application lock and compare its input snapshot. If inputs changed, mark the output
`Outdated`. A run that no longer owns the lock cannot publish.

### ResumeChunk (B4)

| Field | Meaning and constraint |
|---|---|
| `resume_id` | Source resume; retrieval is restricted to this application’s resume. |
| `chunk_order`, `text` | Paragraph/line-aware resume passage; target roughly 300–500 tokens with modest overlap. |
| `embedding_model_name`, `embedding_vector` | Model provenance and vector stored with the chunk. |

Retrieved passages feed the same matching call and do not create another MatchResult.

### Weighted match result (B4)

The score is derived from the effective canonical per-skill results and current positive
weights; it is not an LLM result or a separate match. It is tied to the job revision, weight
versions, and canonical result set and becomes `Outdated` when an input changes. No percentage
is shown when the resume has no readable text. The formula is:

`sum(weights for verified matched skills) / sum(weights for all required skills) × 100`

Weights, per-skill results, and the percentage remain visible. Sorting never removes
candidates or changes status.

## Relationships

```text
UserAccount 1---* Session
UserAccount 1---* ApplicationStatusHistory
Candidate   1---* Application *---1 Job
Job         1---* JobSkill
Application 1---1 Resume 1---* ExtractionResult
Resume      1---* ResumeChunk
Application 1---1 FieldCorrection
Application 1---* MatchResult
MatchResult 1---0..1 MatchCorrection
Application 1---* Summary
Application 1---* ApplicationStatusHistory
```
