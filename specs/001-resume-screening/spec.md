# Feature Specification: Human-Controlled Resume Screening

**Feature Branch**: `hr-insights`

**Created**: 2026-12-25

**Status**: Core workflows and Admin workspace implemented with automated tests;
the complete synthetic browser journey and live AI behavior are not verified in this run.

**Input**: Build a local-first recruitment application for HR users to manage job openings, upload PDF resumes, review extracted candidate details, compare skills with evidence, and make all hiring decisions themselves.

**Implemented change**: [Multiple administrators](../004-multi-admin/spec.md)
supersedes the candidate-level Admin hired-list exception and conflicting account
management descriptions below. Manual desktop and mobile checks remain pending.

**Implemented change**: [Admin workspace refresh](../002-admin-workspace-refresh/spec.md)
supersedes conflicting Admin requirements below. Manual browser review remains pending.

## HR insights — sections 1–4 implemented

Approved on 2026-12-27. Sections 1–4 are implemented and manually approved by the user. Where older
baseline descriptions below differ, this section specifies the approved replacement.

1. **Automatic comparison**: After each saved single or bulk upload, run the existing canonical
   matching once using readable resume text, even when other profile details are incomplete.
   Process each upload and comparison sequentially within its queue; different HR users' queues
   may run concurrently. A failed extraction or comparison never removes an accepted upload:
   show the failure and offer the appropriate retry on the existing application. An unreadable
   resume remains available for manual entry. Preserve existing duplicate-upload safeguards,
   analysis locks, stale-result labels, corrections and manual status changes.
2. **Must-have result**: With current results, show **All must-haves found** only if every
   must-have has verified resume evidence. Show **Some must-haves missing** if at least one is
   not found and none is unresolved. Show **Cannot verify** if results are missing, outdated,
   unverified, unreadable or failed, or if no must-haves were specified. Show source evidence,
   missing skills as “not found in resume”, and the existing experience label. This is not a
   rejection or hiring recommendation.
3. **Manual Not Proceeding**: HR explicitly confirms the transition and supplies a nonblank
   reason. Store it in HR-only status history; never include it in Admin responses or audit
   details. Existing historical transitions without a reason remain unchanged.
4. **Suggested review order**: Per job, offer an opt-in order, off by default and labeled
   decision support only. Calculate `sum(weights of verified matched skills) / sum(weights
   of all job skills) × 100` in code, including must-have and nice-to-have skills, without
   experience or AI-generated scores. Show the formula and inputs; equal values tie. List
   applications with missing, outdated or unverified skill results separately. An otherwise
   eligible job with no must-haves may still use the weighted order while its must-have label
   remains Cannot verify. All applications remain available; no score changes their status.
   No retrieval-augmented generation is included.
5. **Vacancies**: HR may enter a positive whole-number vacancy count on a job. Existing jobs
   retain an unset value; hired-versus-vacancy comparisons show unavailable until set.
   Vacancies are informational and never limit applications or trigger status changes.
6. **My Profile**: Show the signed-in HR user's counts of uploads, manual status changes,
   existing jobs created, pending reviews and recent activity. A review is counted once per
   HR user and application when they explicitly open the review. Pending means that user's
   uploaded applications they have not reviewed, regardless of status. Historical activity
   without attribution is not invented.
7. **Admin insights**: Show per-HR counts of existing jobs created, uploads, distinct reviews
   and current hires attributed to the HR user who last marked each application Hired.
   Show each job's current hired count versus vacancies. A separate current-hired list exposes
   only candidate name, email, job, HR who marked Hired and date; unknown values remain unknown.
   Log each successful list view with the Admin actor and time, without the returned personal
   data. This narrow list is an explicit exception to the former blanket Admin ban on candidate
   names and contact details; all other candidate data and routes remain inaccessible to Admin.

**Acceptance**: Test successful, partial, failed, scanned and simultaneous uploads; all three
labels and their evidence; confirmed reasons and stale writes; formula, ties, default-off order,
unverified/outdated separation and no automatic status changes; personal attribution and
unavailable history; vacancy migration; Admin/HR role denials, hired-only field allowlists and
privacy-safe audit entries. Build in order 1–4 as requested, stopping after each section for review.

## Admin workspace expansion — approved

The approved Admin workspace is implemented. The supplied image is a layout reference; unrelated
mock data and features are not included. Manual visual verification remains.

1. **Users & Roles**: Admin creates, activates and deactivates HR accounts; only the fixed
   Admin and HR roles exist. Existing deactivation and session enforcement remain.
2. **Jobs Management**: Admin sees job title, creator, archive state and application count,
   but no job skills or applicant information. Admin may archive or restore, not create or
   edit jobs. Archiving prevents new uploads while preserving existing applications.
3. **Audit Logs**: Append-only entries capture actor where known, action, opaque target ID,
   safe change information and UTC time for logins, failed logins, account/job changes,
   uploads and manual status changes. Filter by user, action and date. Do not record arbitrary
   submitted text, candidate details, filenames, resume content, secrets or stack traces.
   A failed-login actor is unidentified; a known target account is represented only by ID.
4. **Overview**: Show real active/inactive HR, job and application counts and recent safe
   audit activity; unavailable data is an error, not a fabricated zero.
5. **Reports**: Show aggregate jobs created and applications per day and activity per HR user;
   currently returns no applicant records or candidate attributes to Admin. Historical data that cannot
   be reconstructed must be identified, not invented.
6. **System Settings**: Admin can set a default theme and see read-only session duration and
   upload limit; never show or change secrets. HR retains personal browser preferences.
7. **Notifications**: Admin receives in-app alerts for account changes and repeated failed
   logins, with per-Admin read/unread state. No email or external notifications.
8. **Admin Profile and Sign Out**: Show the signed-in Admin's existing login name and role
   read-only; sign-out invalidates the server session.

Currently, all Admin endpoints are server-authorized. Admin cannot access candidate profiles, upload,
review, change application status or obtain candidate names, contacts, skills, resume content,
files, summaries or evidence through any endpoint, audit, report or notification. HR cannot
access Admin routes, audit logs or platform settings. Status decisions remain exclusively manual.
HR keeps access to the existing shared recruitment workflows.

**Acceptance and edge cases**: Check role denials with direct requests; archive and restore with
existing applications; reject an upload even if archiving races with processing; preserve data
through migration; verify safe audit contents and append-only behavior; test filters and per-user
notification reads; show meaningful empty and error states. Audit/report history before event
recording begins may be incomplete and must not be presented as complete.

**Clarified behavior**:

1. HR-facing recruitment counts, including dashboard and per-job counts, are personal and
   clearly labeled. Jobs count their creator's jobs; applications count those uploaded by that
   HR user. Status totals use the current status of that user's uploads. Shared job and
   application lists remain available for the existing HR workflows.
2. Existing jobs and applications without recorded creator/uploader show unknown attribution
   and are excluded from personal totals. Platform-wide totals retain them.
3. The platform default theme applies when HR has no browser preference; an effective theme
   can be supplied on sign-in without giving HR access to Admin settings. An existing personal
   preference takes precedence.

## Visual presentation

Use the supplied product reference for layout and hierarchy, and the supplied website
screenshots for color mood and typography feel: cream `#FFF9E5`, navy, and gold. Keep the
same visual language across existing and future screens. At laptop and mobile widths, all
labels, decision-support notice, controls, and feedback must remain readable and aligned with
sufficient contrast. Reference images determine styling only, not features or statuses.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Manage access and openings (Priority: P1)

An authorized HR user signs in, creates a job opening with its required skills and inclusive experience range, and sees it on the dashboard. Currently, an Admin provisions HR accounts but cannot see candidate or resume information.

**Why this priority**: Controlled access and job requirements are prerequisites for every candidate workflow.

**Independent Test**: Create an Admin and HR account, verify their permitted actions, then create and view a job as HR.

**Acceptance Scenarios**:

1. **Given** an active HR account, **When** the HR user signs in, **Then** the dashboard shows the shared job and candidate workspace.
2. **Given** an Admin account, **When** the Admin signs in, **Then** the Admin can manage HR accounts but cannot access candidate profiles, resumes, or candidate search.
3. **Given** a job with a minimum and maximum experience requirement, **When** a candidate is assessed against it, **Then** the range endpoints are treated as inclusive.

### User Story 2 - Upload and review a resume (Priority: P1)

An HR user uploads a PDF for a job, reviews the extracted candidate details, and corrects or supplies details when extraction is incomplete or fails.

**Why this priority**: Reliable, reviewable candidate intake is the foundation of useful decision support.

**Independent Test**: Upload synthetic text-based and scanned PDFs, confirm extracted fields and error states, and manually complete an incomplete profile.

**Acceptance Scenarios**:

1. **Given** a valid PDF no larger than 20 MB, **When** HR uploads it for a job, **Then** the resume and application are retained and the application starts as New.
2. **Given** a resume with all required profile details, **When** extraction completes, **Then** HR can review the structured details and their resume evidence.
3. **Given** missing required details or an extraction failure, **When** HR views the profile, **Then** the profile remains visible, identifies missing details or shows “Extraction failed,” and offers correction/manual entry and retry where applicable.
4. **Given** a scanned PDF with no extractable text, **When** processing is attempted, **Then** HR sees a clear message that text cannot be extracted and can enter details manually.
5. **Given** a verified email matches a candidate who has an application for the target job or any application not in a closed status, **When** HR uploads that resume, **Then** linking is blocked, the staged PDF is discarded, no profile/application is created, existing data is unchanged, and HR sees why.
6. **Given** a verified email matches a candidate whose existing applications are all closed and who has no application for the target job, **When** HR uploads the resume, **Then** a separate application with its own resume and `New` status is created without overwriting prior resumes or corrections.
7. **Given** a candidate already has an application for the target job, **When** HR uploads another resume for that job, **Then** the upload is blocked even if the existing application is closed.

### User Story 3 - Assess and decide (Priority: P1)

An HR user reviews each candidate’s skill and experience comparison, checks evidence in the resume, reads a neutral evaluation summary, and changes the application status only when the HR user chooses.

**Why this priority**: It delivers explainable decision support while keeping hiring authority with HR.

**Independent Test**: Complete an eligible profile, compare it with a job, check every displayed quote against the resume, and change the application status.

**Acceptance Scenarios**:

1. **Given** a complete profile and a job with required skills, **When** matching runs on readable text, **Then** each required skill is shown as matched with evidence or “not found in resume”; without readable text show “Cannot verify - no readable text” and no match percentage.
2. **Given** a proposed evidence quote that is absent from the resume text, **When** the result is displayed, **Then** the quote is labeled “unverified” and is not represented as verified evidence.
3. **Given** an incomplete profile with readable resume text, **When** matching runs, **Then** matching proceeds; summary generation still requires a complete profile.
4. **Given** any application status, **When** an HR user changes it, **Then** the selected status, HR user, and change time are shown; no AI result or score changes it.

### User Story 4 - Find candidates (Priority: P1)

An HR user searches and filters shared candidates and applications so they can focus their review without losing visibility of other candidates.

**Why this priority**: Search and filtering are mandatory workflow needs for an HR user reviewing multiple applications.

**Independent Test**: Search synthetic applications using each supported filter, including an optional experience filter.

**Acceptance Scenarios**:

1. **Given** applications across jobs, skills, and statuses, **When** HR applies any supported filters, **Then** only matching results are shown and HR can clear the filters.
2. **Given** experience comparisons are available, **When** HR applies the optional experience filter, **Then** the filtered results are shown and the filter is off by default.

### User Story 5 - Correct a skill match (Priority: P2, Deferred)

**Deferred; not implemented.** After all mandatory journeys pass, an HR user could correct an incorrect skill-match result while keeping the original AI result distinguishable.

**Why this priority**: Human correction is useful only after mandatory extraction and evidence handling are reliable and tested.

**Independent Test**: After mandatory checks pass, override a synthetic false positive and false negative; verify the original AI result remains visible and status is unchanged.

**Acceptance Scenarios**:

1. **Given** a skill-match result, **When** HR overrides it, **Then** the AI result and HR correction remain distinguishable.
2. **Given** HR marks a skill matched, **When** the correction is saved, **Then** its quote must exist in the resume and contain the skill or a listed variant as a whole word; failed verification is shown as “unverified.”
3. **Given** the profile is reprocessed or unchanged job skills are re-run, **When** new AI results are received, **Then** the HR correction is retained for unchanged normalized requirements and does not change application status.

### User Story 6 - Review a weighted match percentage (Priority: P2, Deferred)

**Deferred; not implemented.** After mandatory requirements and B3 pass, an HR user could review relevant resume passages through the same canonical matching result and sort by a transparent weighted percentage.

**Why this priority**: Retrieval and a percentage are optional decision-support aids and must not precede reliable mandatory review or B3 correction.

**Independent Test**: After mandatory and B3 checks pass, verify relevant evidence, the percentage formula, sorting without a cutoff, and that status remains unchanged.

**Acceptance Scenarios**:

1. **Given** B4 retrieval is enabled, **When** per-skill matching runs, **Then** retrieved passages feed the same matching step and the profile, summary, and score use the same per-skill results.
2. **Given** the required skills have positive weights, **When** the percentage is calculated, **Then** it equals `sum(weights for matched skills) / sum(weights for all required skills) × 100`, and the inputs are visible.
3. **Given** HR sorts candidates by percentage, **When** results are shown, **Then** every candidate remains available without a score cutoff or status change and the decision-support disclosure is visible.
4. **Given** job requirements change or retrieval misses its approved three-hour cutoff, **When** B4 results are reviewed, **Then** stale results are marked “Outdated” until re-run and the approved full-resume fallback is used and disclosed when required.

## Approved workflow and interface changes

The existing skill picker remains in place. T035–T039 cover the sidebar, status view,
read-only profile, browser-only themes and per-HR saved jobs. Automated tests pass; manual
mobile and contrast checks remain. B3 and B4 (T022–T029) remain deferred. Upload uses a
frontend-only sequential queue of up to ten PDFs for one job;
the seven approved statuses and multi-job rule are unchanged.

### UX1 — Skill selection

**User story**: As HR, I want to find and select individual skills so job requirements and
later skill filters and corrections are explicit.

**Approved change, 2026-12-26 — implemented**: Expand the catalog across technical,
business and interpersonal skills. Search names and aliases ignoring case, spacing, hyphens
and plurals; tolerate small typos only for longer terms. Show canonical names with abbreviations
and present all meanings of an ambiguous abbreviation. On no catalog match, request a
schema-validated Gemini suggestion using only the typed term; label it as AI-generated and
save it only when HR selects it. Offer manual addition last. Do not silently duplicate aliases.
Stop migration and report conflicting existing entries without merging or losing jobs.
Matching and candidate filtering use whole-word catalog aliases and resume-line evidence;
ambiguous abbreviated evidence is unverified and included for HR review. A corrected skill
without a matching resume line does not satisfy the skill filter.

**Acceptance criteria**:

- **Given** the job form, **When** HR types a skill or an alias, **Then** matching catalog
  suggestions appear after a short debounce, regardless of case, and selecting a suggestion
  adds one visible chip.
- **Given** an absent skill, **When** HR explicitly selects “Add” for the typed value,
  **Then** the trimmed value is added to the catalog using its first-entered casing and selected.
  Selection is the approval; there is no separate approval workflow.
- **Given** selected skills, **When** HR edits a chip, **Then** it can be removed or marked
  must-have/nice-to-have and given a positive weight. Existing and newly selected requirements
  default to must-have and weight 1 unless an existing weight is already set.
- **Given** a label or weight, **When** matching or scoring runs, **Then** neither label
  excludes a candidate or changes status. Both labels contribute by their configured weights
  to the existing B4 formula; the score is available only after B4's prerequisites.
- **Given** the picker, **When** HR uses arrow keys, Enter, Backspace on an empty input, or
  Escape, **Then** suggestions, selection, last-chip removal, and closing are keyboard
  operable and announced with accessible combobox/listbox semantics.
- **Given** a candidate skill filter or B3 override screen is implemented, **When** it needs
  skill selection, **Then** reuse this picker; B3 remains deferred.
- **Given** HR corrects extracted profile skills, **When** the picker is shown, **Then**
  existing extracted or corrected skill text is retained without automatically adding it to
  the catalog; additional skills require explicit selection.
- **Given** unconfirmed typed text, **When** HR attempts to save, **Then** the picker asks
  for an explicit selection instead of adding it silently. The server independently rejects
  an empty list, duplicate selection, nonexistent catalog entry, or invalid weight.

**Edge cases**: Aliases and casing identify the same catalog skill; concurrent creation of the
same name; pasted comma-separated text is not silently split or added; existing jobs and
their skill identities, weights, and versions must not be lost during migration.

**Out of scope**: Automatic qualification, rejection, or a separate catalog-approval system.

### UX2 — Navigation and status board

**User story**: As HR, I want clearly labeled navigation to the existing workflows so I can
find and review work on desktop and mobile.

**Approved Dashboard refresh, implemented**: Show the signed-in HR user's own job
count, application counts by status, and five most recent uploaded applications, without
ranking. Keep the existing review action and decision-support notice. Provide a status chart
with equivalent text, loading skeletons, empty and error states, and retry. Refresh every
30 seconds only while the dashboard and browser tab are visible; refresh on returning to a
visible dashboard. Respect reduced-motion preferences. Admin cannot access the HR dashboard
data. Broader screen-by-screen refresh is deferred; the separately approved sidebar and
in-place review changes are implemented. Manual visual review remains.

**Acceptance criteria**:

- **Given** an application, **When** HR selects Review, **Then** open
  the review in place of the list and scroll to the top. Show “Loading candidate” while
  fetching, ignore stale responses, and provide Back to Applications, restoring filters and
  scroll. Confirm before discarding unsaved profile or status edits. Existing API permissions
  apply. The dedicated URL, Previous/Next and other larger review-flow changes are deferred.
- **Given** an authenticated HR user, **When** they navigate, **Then** a sidebar and mobile
  drawer provide links only to working sections and identify the active section.
- **Given** Dashboard, **Then** HR sees job count, counts by status and recent applications,
  without ranking. Existing job, upload and application review workflows remain.
- **Given** Job Openings, **Then** show real totals for jobs, applications and jobs without
  applications; support title search, required-skill filter, clear and empty states, and a
  table with title, skills, experience, application count and View Details.
- **Given** job details, **Then** HR can create, edit, delete or bookmark using existing rules.
  Provide quick links to the working upload, applications, status and saved-jobs sections and
  with browser-persisted theme controls in the sidebar. If data fails to load, do not show fabricated counts.
- **Given** applications in any approved status, **When** HR opens Status, **Then** they
  are grouped by the seven allowed statuses without ranking or score-based ordering.
  Only an explicit HR action changes status and records its history.
- **Given** an unauthenticated or unauthorized user, **When** a protected route or API is
  requested, **Then** access is denied by the server.

**Edge cases**: No jobs, no applications, small screens, and stale status edits.

**Out of scope**: HR job-status filters, mock-up notification counts, candidate
ranking, new statuses, status changes by drag-and-drop, and automatic decisions.
The implemented Admin archive flag is distinct from application status.

### UX3 — Saved jobs

**User story**: As HR, I want to save jobs for myself so I can find them again.

**Acceptance criteria**:

- **Given** an HR account, **When** HR bookmarks or removes a bookmark, **Then** the Saved
  Jobs page reflects that account's selections.
- **Given** two HR accounts, **When** either reads saved jobs, **Then** only its own
  bookmarks are returned; shared job access remains unchanged.

**Edge cases**: An empty saved list, repeated bookmark requests, and a deleted job.
**Out of scope**: Shared bookmarks or candidate bookmarking.

### UX4 — Account profile

**User story**: As HR, I want to view my account information and sign out securely.

**Acceptance criteria**:

- **Given** an HR session, **When** HR opens My Profile, **Then** the login name and role
  are read-only and no password hash is exposed.
- **Given** sign-out, **When** HR chooses the action, **Then** the server invalidates the
  current session and the browser returns to sign-in.

**Edge cases**: Expired sessions. **Out of scope**: Profile editing and password changes.

### UX5 — Light, dark, and system theme

**User story**: As a user, I want a readable theme preference so the application is
comfortable in different environments.

**Acceptance criteria**:

- **Given** signed-in HR or Admin, **When** they use the sidebar, **Then** a moon-style
  light/dark switch and a System option control only that browser's theme. Personal theme
  controls do not appear in other sections; the empty HR Settings section is removed.
  The Admin platform-default setting remains separate and unchanged.
- **Given** desktop or mobile width, **Then** sidebar content remains a readable single column
  and navigation remains available through the existing mobile drawer.
- **Given** light, dark, or system selection, **When** the user returns in the same browser,
  **Then** the preference is restored from browser storage only.
- **Given** any theme or supported screen width, **When** the user reads controls, feedback,
  chips, tables, dialogs, or status indicators, **Then** text meets WCAG AA contrast,
  match states have text or icons as well as color, and the decision-support notice remains
  visible.

**Edge cases**: System preference changes and shared browsers. **Out of scope**: Server-side
personal theme preferences or additional themes. The Admin platform default is implemented.

## Requirements *(mandatory)*

### Functional Requirements

#### FR1 — HR login and dashboard

**User story**: As an authorized HR user, I want to sign in and reach a clear dashboard so I can continue to the next recruitment task.

**Acceptance criteria**:

- **Given** an active HR account with valid credentials, **When** its user signs in, **Then** the user reaches the shared HR dashboard.
- **Given** invalid credentials or an inactive HR account, **When** sign-in is attempted, **Then** access is denied with a clear message.
- **Given** five failed sign-ins for the same login name, **When** another sign-in is attempted
  within ten minutes, **Then** return HTTP 429; the same rule applies to unknown login names.
  Reset the failure count on successful sign-in or expiry.
- **Given** an Admin account, **When** the Admin signs in, **Then** the workspace provides HR-account administration and the safe Admin sections above. Candidate profiles and resume content remain inaccessible; the hired-list exception is described above.
- **Given** an active HR user is deactivated, **When** the user next makes a request, **Then** access is denied immediately, including to previously available candidate and resume data.
- **Given** no Admin account exists, **When** the initial setup is performed, **Then** the first Admin can be provisioned through the agreed seed process using credentials supplied outside the application source.

**Edge cases**: Repeated sign-in attempts with inactive credentials; a user session that remains open when that user is deactivated.

**Out of scope**: Public signup; Admin access to candidate data other than the hired-list exception; multiple role levels beyond Admin and HR.

#### FR2 — Create and manage job openings

**User story**: As an HR user, I want to create and update job requirements so candidate comparisons use the requirements I set.

**Acceptance criteria**:

- **Given** an HR user, **When** they create or update a job opening, **Then** they can specify its identifying title, one or more required skills, and minimum and maximum years of experience.
- **Given** a job’s minimum and maximum, **When** experience is compared, **Then** both limits are inclusive.
- **Given** a candidate’s stated or HR-corrected total years of experience, **When** it is compared with the job range, **Then** the result is “Within range,” “Below range,” or “Above range”; if experience is not stated or cannot be compared, it is “Not stated / not comparable.” When stated in the resume, show its evidence line. These labels never hide a candidate or change application status.
- **Given** invalid experience limits (including a minimum greater than the maximum or negative years), **When** HR saves the job, **Then** the change is rejected with a clear validation message.
- **Given** a saved job, **When** an active HR user views the dashboard, **Then** the job is available to all active HR users.
- **Given** a job has no applications, **When** HR chooses to delete it and confirms, **Then** the job is deleted.
- **Given** a job has one or more applications, **When** HR attempts to delete it, **Then** deletion is blocked with a clear explanation.
- **Given** HR changes a job’s required skills or experience range, **When** the change is saved, **Then** existing matches, B4 scores, and summaries for its applications are marked “Outdated” until re-run. HR match corrections remain applicable to skills whose normalized requirement did not change.
- **Given** HR edits or deletes a job using a version that another HR user has already changed, **When** the stale operation is submitted, **Then** no change is saved or deleted and HR sees “Someone else updated this record. Reload and try again.”

**Edge cases**: Empty or duplicate skill entries; equal minimum and maximum; invalid numeric values; attempted deletion of a job that has applications; concurrent edits or deletion from stale job data.

**Out of scope**: Job descriptions, compensation fields, external job-board publishing, or automatic candidate filtering; deleting a job that has applications.

#### FR3 — PDF resume upload

**User story**: As an HR user, I want to upload a resume PDF to a job so the candidate can be reviewed.

**Acceptance criteria**:

- **Given** an authorized HR user and a PDF no larger than 20 MB that is not blocked by the candidate-linking rules, **When** the user uploads it for a job, **Then** the PDF is retained privately, a candidate application is created or linked under the multi-job rule, and its initial status is New.
- **Given** the system verifies an extracted email against the resume and it matches an existing candidate after ignoring letter case and surrounding spaces, **When** processing completes, **Then** no second candidate profile is created; the application is attached to that candidate only if the multi-job rule allows it and that candidate has no application for the target job.
- **Given** the matching candidate already has an application for the target job, or cannot be linked under the multi-job rule, **When** processing completes, **Then** no profile or application is created, the newly uploaded PDF is discarded, the existing candidate and applications remain unchanged, and HR sees why the upload was blocked.
- **Given** linking to an existing candidate is allowed, **When** the new application is created, **Then** it retains its own uploaded resume and does not overwrite any earlier resume or HR corrections.
- **Given** a non-PDF file or a PDF larger than 20 MB, **When** upload is attempted, **Then** the file is rejected with a clear reason and no successful application is implied.
- **Given** up to ten selected or dropped PDFs for one job, **When** HR starts uploading, **Then**
  send one file at a time and display each file's size, status, reason and review action when an
  application exists. Invalid files do not stop other files; duplicate selections are not added twice.
- **Given** extraction fails for a saved application, **When** HR retries, **Then** retry that
  application's extraction rather than upload it again. Show progress and final status counts.
- **Given** an upload response is lost, **When** HR wants to retry, **Then** require them to check
  the job's applications first and explicitly confirm that no application was created before
  sending the file again. If one exists, HR reviews it and retries its extraction instead.
- **Given** a session expires, **When** a queue is running, **Then** pause it and ask HR to sign
  in. Disable job changes while processing and warn before leaving.
- **Given** an empty, corrupt, or encrypted PDF, **When** processing is attempted, **Then** HR sees a specific error; these files are rejected and no application is created.
- **Given** an image-only/scanned PDF, **When** processing is attempted, **Then** the user is told that text extraction is unavailable and can manually enter candidate details.
- **Given** an unauthorized or deactivated user, **When** they request a stored resume, **Then** access is denied by the protected data operation, not merely by hiding a screen.

**Edge cases**: Upload interrupted or extraction unavailable; repeated upload for a job that already has an application; an email-matched candidate already has an application for the target job or an application that is not closed.

**Out of scope**: Word documents, image files as direct uploads, automated text recognition for scanned PDFs, or duplicate-resume detection. Email-based candidate reuse is required behavior, not B2 duplicate-resume detection; profiles are never merged.

#### FR4 — Extract, review, and correct candidate details

**User story**: As an HR user, I want to review and correct structured resume details so the candidate record reflects what the resume states.

**Acceptance criteria**:

- **Given** a readable resume, **When** extraction completes, **Then** the system returns only these fields: name, email, phone, total years of experience, and skills. Unstated values remain empty; the system does not invent information.
- **Given** extracted name, email, phone, or skill values, **When** the system checks them against the resume text, **Then** values found in the text are marked verified and their supporting source line is shown in review; values not found are marked “unverified.”
- **Given** a candidate profile, **When** HR reviews it, **Then** HR can correct extracted fields, and the original extracted values remain distinguishable from HR corrections.
- **Given** reprocessing after HR corrections, **When** new extraction results are returned, **Then** they do not overwrite HR corrections.
- **Given** an extraction retry produces a verified email, **When** that email matches another existing candidate after trimming surrounding spaces and ignoring case, **Then** retain the application and its resume, do not set or merge the conflicting email, show the existing candidate, and mark the application's old matches and summaries “Outdated.”
- **Given** HR enters or corrects an email, **When** it matches another candidate’s email after ignoring letter case and surrounding spaces, **Then** the save is blocked and the existing candidate is shown; candidate profiles are not merged.
- **Given** HR edits candidate details, **When** the application correction version is stale, or the candidate version is stale while email is included, **Then** neither change is saved and HR sees “Someone else updated this record. Reload and try again.”
- **Given** a profile without a name, without at least one of email or phone, or without any skill, **When** completeness is evaluated, **Then** it is marked “Incomplete,” lists each missing required detail and remains visible. Readable text can be matched; summary still requires completeness.
- **Given** HR enters the missing required details, **When** HR saves them, **Then** the profile can proceed to matching.
- **Given** experience is absent, **When** the profile is shown, **Then** experience reads “Not stated” and does not prevent processing.
- **Given** extraction fails or reaches an AI service limit, **When** the failure is returned, **Then** the resume remains stored, the profile shows “Extraction failed,” and HR can retry or enter details manually.

**Edge cases**: A contact has only email or only phone; ambiguous, conflicting, or non-numeric experience; a resume with multiple skill mentions; a field that is present but unreadable; a stale concurrent profile or email edit.

**Out of scope**: Extracting fields beyond those listed; inferring missing values; automatic rejection or hiding of incomplete profiles.

#### FR5 — Compare skills with verifiable evidence

**User story**: As an HR user, I want each job skill compared with resume evidence so I can verify the basis for a match myself.

**Acceptance criteria**:

- **Given** readable resume text, **When** required skills are compared, **Then** every job skill is identified as matched, “not found in resume,” or unverified.
- **Given** a resume has no readable text, **When** its skills are reviewed, **Then** show “Cannot verify - no readable text” instead of “not found in resume,” and do not show a match percentage.
- **Given** a required skill and a common variant such as “JS” for “JavaScript,” **When** the resume contains that variant, **Then** it counts as a match and the resume line containing the variant is shown.
- **Given** a matched skill, **When** evidence is shown, **Then** the quote exists in the resume and contains the required skill or a listed variant as a whole word. Verification ignores letter-case, spacing, and line-break differences, and the source line is shown.
- **Given** skills C, C++, C#, .NET, or Node.js, **When** evidence is checked, **Then** each complete skill name can match as a whole term, and C does not match inside C++ or C#.
- **Given** a proposed quote is absent from the resume or does not contain the required skill or listed variant as a whole word, **When** a result is shown, **Then** it is marked “unverified” and not presented as verified evidence.
- **Given** a skill is not found in readable resume text, **When** the result is shown, **Then** the wording is “not found in resume,” not a claim that the candidate lacks the skill.
- **Given** candidate experience and job experience bounds, **When** experience is compared, **Then** it is labeled “Within range,” “Below range,” “Above range,” or “Not stated / not comparable,” using inclusive bounds; show the resume line as evidence when experience is stated. This label never hides a candidate or changes application status.
- **Given** B4 evidence retrieval is enabled, **When** a skill comparison is performed, **Then** retrieved passages supply evidence to this same matching step; B4 does not create a separate matching result.
- **Given** a candidate application has a matching result, **When** the profile, summary, or B4 score is displayed, **Then** all three use the same per-skill results.
- **Given** an incomplete profile, **When** matching is requested, **Then** readable resume text can be compared without requiring the other profile fields.
- **Given** matching is running, **When** any input used by that run changes before it completes, **Then** the resulting match and dependent score are marked “Outdated” and are not presented as current.
- **Given** matching or summary is already running for an application, **When** another matching or summary request is made for it, **Then** reject the second request with “Analysis in progress”; release the existing run's lock on success, failure, or timeout.
- **Given** an analysis lock has been held for 90 seconds, **When** it expires, **Then** another
  run may acquire it; the expired owner cannot publish results or release a replacement lock.

**Edge cases**: A skill is mentioned with a common variant or in a table; evidence is split across lines or differs in spacing/case; no suitable evidence is found; the resume contains prompt-like or instruction-like text; a matching run finishes after its inputs change.

**Out of scope**: Concluding that a candidate does or does not possess an unstated skill; automatically changing application status; a final hiring recommendation.

#### FR6 — Candidate profiles and application status

**User story**: As an HR user, I want candidate profiles and per-job application statuses so I can track review progress without an automated decision.

**Acceptance criteria**:

- **Given** a candidate linked to a job, **When** HR views the profile, **Then** the candidate details and that job’s application status are displayed.
- **Given** a candidate has applications for different jobs, **When** HR views or changes one application, **Then** the other applications’ statuses remain independent.
- **Given** an upload matches an existing candidate by email after ignoring letter case and surrounding spaces, **When** HR links the application, **Then** the existing candidate profile is reused and no second profile is created, subject to the one-application-per-job and multi-job rules.
- **Given** a candidate already has an application for a job, **When** HR uploads another resume for that same candidate and job, **Then** the upload is blocked; a candidate can have only one application per job.
- **Given** an upload is blocked because its email matches an existing candidate, **When** the block is applied, **Then** no new profile or application is created, the new PDF is discarded, and the existing candidate data, applications, resumes, and HR corrections remain unchanged.
- **Given** a candidate is linked to another job, **When** the new application is created, **Then** that application keeps its own resume and does not overwrite earlier resumes or HR corrections.
- **Given** an HR user changes a status, **When** the change is saved, **Then** the new status, the HR user who changed it, and the time of change are visible.
- **Given** an application in any status, **When** an HR user selects another allowed status, **Then** the change is permitted; AI extraction, matching, and score operations never change it.
- **Given** a candidate has any application not in Hired or Not Proceeding, **When** HR attempts to link that candidate to another job, **Then** linking is blocked with a clear message.
- **Given** all current applications are Hired or Not Proceeding, **When** HR links the candidate to another job, **Then** a separate application is created with status New.
- **Given** no current application exists, **When** HR links a candidate to a job, **Then** the first application is created with status New.
- **Given** HR changes an application status using a version another HR user has already changed, **When** the stale update is submitted, **Then** no status change is saved and HR sees “Someone else updated this record. Reload and try again.”

**Allowed statuses**: New, In Review, Shortlisted, Interview, Offer, Hired, Not Proceeding. Hired and Not Proceeding are the only closed statuses for the multi-job rule.

**Edge cases**: A candidate has several applications and only some are closed; a second application is attempted for the same job; status is changed repeatedly to correct an earlier choice; simultaneous HR edits using the same version.

**Out of scope**: Candidate self-service applications; automatic status changes; status-based deletion or hiding of candidates.

#### FR7 — Search and filter

**User story**: As an HR user, I want to find applications by job, skill, and status so I can focus my review.

**Acceptance criteria**:

- **Given** the shared candidate workspace, **When** HR searches or filters by job, skill, or application status, **Then** results match the selected criteria.
- **Given** one or more selected skills, **When** HR applies the skill filter, **Then** an
  application is included if any selected skill or listed alias occurs as a whole term in its
  resume. Show the source line and label ambiguous abbreviations unverified for HR review.
- **Given** job, status, skill, or experience filters are combined, **When** HR applies them,
  **Then** the selected filter categories are combined with AND; selected skills use OR.
  The current search does not rank results or provide a match-all toggle; the implemented
  separate opt-in per-job review order is described above.
- **Given** experience comparisons are available, **When** HR optionally selects an experience-range filter, **Then** results reflect that filter; it is off by default.
- **Given** no filter matches, **When** results are displayed, **Then** a clear empty state is shown and HR can clear filters.
- **Given** any experience comparison or match score, **When** HR views the candidate list, **Then** no candidate is hidden or rejected automatically.

**Edge cases**: Filters used together; no available candidates; “Not stated / not comparable” experience.

**Out of scope**: Candidate filters based on protected or demographic characteristics; automatic shortlist or rejection.

#### FR8 — Candidate evaluation summary

**User story**: As an HR user, I want a readable summary of a candidate’s evidence and requirement gaps so I can make an informed decision.

**Acceptance criteria**:

- **Given** a complete candidate application, **When** HR requests or views its summary, **Then** it presents required and matched/missing skills, evidence, and the experience comparison with its evidence when stated.
- **Given** a candidate’s experience is stated or HR-corrected, **When** it is summarized against the job range, **Then** the summary uses “Within range,” “Below range,” or “Above range,” with inclusive limits; if missing or not comparable, it says “Not stated / not comparable.” Show the resume line as evidence when experience is stated. This label never hides a candidate or changes status.
- **Given** the profile, summary, and B4 score are displayed, **When** they report skill matches, **Then** they reflect the same per-skill matching result.
- **Given** HR changed the job’s required skills or experience range, **When** the summary is viewed before analysis is re-run, **Then** it is marked “Outdated.”
- **Given** a missing skill in readable text, **When** the summary is generated, **Then** it says “not found in resume”; if the resume has no readable text, it says “Cannot verify - no readable text” instead.
- **Given** a quote that fails verification, **When** the summary is displayed, **Then** it is marked “unverified” and is not stated as proof.
- **Given** an incomplete profile, **When** HR requests a summary, **Then** no evaluation summary is generated until the required details are supplied.
- **Given** any summary, **When** it is displayed, **Then** it is decision support only and contains no automatic hiring decision, rejection, or final ranking.
- **Given** a summary, **When** it is generated, **Then** it is assembled deterministically
  from the canonical results and experience comparison, without an AI-generated narrative.
  Existing AI summaries are marked Outdated until regenerated.
- **Given** summary generation is running, **When** any input used by that run changes before it completes, **Then** the resulting summary is marked “Outdated” and is not presented as current.
- **Given** matching or summary is already running for an application, **When** another matching or summary is requested for it, **Then** reject the second request with “Analysis in progress”; release the lock on success, failure, or timeout.

**Edge cases**: No verified evidence for a requirement; experience not stated or not comparable; summary generation failure; a summary run finishes after its inputs change.

**Out of scope**: A final hire/no-hire recommendation; automatic shortlist, rejection, or ranking; role-specific interview questions.

### Acceptance Criteria

#### AC1 — Create a job and upload a PDF

**User story**: As an HR user, I want to set up a job and upload a PDF so I can start reviewing an application.

- **Given** an active HR user, **When** the user saves a job with required skills and experience bounds and uploads a valid PDF, **Then** the job and application are persisted and the application starts at New.
- **Edge cases**: Invalid job bounds, unsupported file type, and PDF over 20 MB produce clear errors.
- **Out of scope**: External job publishing.

#### AC2 — Review and correct extracted details

**User story**: As an HR user, I want to correct extraction errors so the profile is accurate without losing what the system originally extracted.

- **Given** extracted or missing candidate fields, **When** HR corrects or supplies them, **Then** the profile clearly distinguishes HR-entered corrections from original extraction and preserves the corrections on reprocessing.
- **Edge cases**: Only one contact method is supplied; experience is missing; one or more required details remain missing.
- **Out of scope**: Editing source resume content.

#### AC3 — Inspect evidence and missing requirements

**User story**: As an HR user, I want to check exact resume evidence and see missing requirements so I can validate each comparison.

- **Given** a complete profile and job requirements, **When** HR reviews the comparison, **Then** each matched skill has a quote verified against resume text that contains the skill or a listed variant as a whole word, every skill missing from readable text says “not found in resume,” and any quote that fails either check says “unverified.” With no readable resume text, show “Cannot verify - no readable text” instead and no match percentage.
- **Edge cases**: No text can be extracted; evidence appears in a table or is split across lines.
- **Out of scope**: Treating absence of evidence as proof the candidate lacks a skill.

#### AC4 — Restrict access to authorized users

**User story**: As an organization, we want role-specific, server-enforced access so candidate data and resume files are available only to authorized HR users.

- **Given** an active HR user, **When** they request HR workspace data or a stored resume, **Then** access is granted.
- **Given** an Admin, inactive HR user, or unauthenticated user, **When** they request a candidate profile or resume, **Then** access is denied by the protected operation. The Admin hired-list exception is limited to the fields specified above.
- **Given** an Admin manages an HR user, **When** the Admin adds, activates, or deactivates that account, **Then** the change is reflected in access; deactivation takes effect immediately.
- **Edge cases**: A deactivated HR user has an existing session; an Admin tries to access a candidate through a direct link.
- **Out of scope**: Admin access to candidate profile or resume content; only the hired-list fields are excepted.

#### AC5 — Keep hiring decisions with HR

**User story**: As an HR user, I want the application to inform rather than decide so I retain control over every hiring outcome.

- **Given** any extraction, match, experience result, or percentage, **When** it is displayed, **Then** it does not reject, shortlist, hire, or change application status.
- **Given** any candidate list or summary, **When** HR views it, **Then** it is labeled “Decision support only. This is not a hiring decision.” and no ranking is presented as a final hiring decision.
- **Given** an application status change, **When** it occurs, **Then** it is initiated by an HR user and recorded with actor and time.
- **Edge cases**: A low score, missing skills, or below-range experience never hides a candidate or changes status.
- **Out of scope**: Automated hiring decisions.

### Approved Optional Bonuses

#### B3 — HR correction of matching results (Deferred; not implemented)

**User story**: As an HR user, I want to correct an incorrect skill match so the displayed comparison reflects my review as well as the original system result.

**Acceptance criteria**:

- **Given** a skill-match result, **When** HR overrides it, **Then** the AI result and HR correction remain distinguishable.
- **Given** HR marks a skill as matched, **When** the correction is saved, **Then** its quote must exist in the resume and contain the skill or a listed variant as a whole word; verification ignores case, spacing, and line breaks. If any check fails, mark the result “unverified” and do not present it as verified evidence.
- **Given** the profile is reprocessed, **When** new AI results are received, **Then** they do not erase the HR correction.
- **Given** job skills are edited, **When** matching is re-run, **Then** corrections are retained for skills whose normalized requirements did not change.
- **Given** HR corrects the match result, **When** it is displayed, **Then** the correction does not alter application status.
- **Given** HR saves a match correction using a version that another HR user has already changed, **When** the stale correction is submitted, **Then** no correction is saved and HR sees “Someone else updated this record. Reload and try again.” For the first correction, the version of the existing match result is checked.
- **Given** two HR users start the first correction from the same match result, **When** one saves first, **Then** the other's stale first-correction request is rejected even if the new correction has the same numeric version as the original match.

**Edge cases**: HR corrects a match to “not found in resume”; evidence is no longer present after resume replacement; profile is incomplete; simultaneous corrections use the same version.

**Out of scope**: B1 interview questions and B2 duplicate detection.

#### B4 — Evidence-retrieved weighted match percentage (Deferred; not implemented)

**User story**: As an HR user, I want a transparent weighted skills-match percentage with evidence so I can sort a review list without treating the score as a decision.

**Acceptance criteria**:

- **Given** a complete profile, job requirements, and readable resume text, **When** HR uses this bonus, **Then** the system retrieves relevant resume passages for each required skill and shows each matched or “not found in resume” result with evidence.
- **Given** B4 retrieval is used, **When** matching runs, **Then** the retrieved passages are supplied to the same matching step used by the candidate profile and summary; B4 does not generate a separate result.
- **Given** the job skills or experience range changed, **When** B4 results are viewed before a re-run, **Then** the score is marked “Outdated.”
- **Given** a required skill, **When** its weight is first set, **Then** its default weight is 1 and HR can configure the weight.
- **Given** HR changes a skill weight using a version another HR user has already changed, **When** the stale update is submitted, **Then** no weight is saved and HR sees “Someone else updated this record. Reload and try again.”
- **Given** weights and verified matched results, **When** the percentage is calculated, **Then** it uses `sum(weights for matched skills) / sum(weights for all required skills) × 100`; the percentage is calculated from those inputs, not generated as a judgment.
- **Given** no readable resume text, **When** B4 results are displayed, **Then** show “Cannot verify - no readable text” and no match percentage.
- **Given** HR changes a weight or corrects a match, **When** results refresh, **Then** the percentage is recalculated from the same per-skill results shown in the profile and summary, its inputs are visible, and application status is unchanged.
- **Given** a candidate list, **When** HR sorts by percentage, **Then** all candidates remain available with no score cut-off and the label “Decision support only. This is not a hiring decision.” is visible.
- **Given** evidence retrieval has not become functional within three hours after B4 work begins, **When** the fallback is used, **Then** the same score formula uses the full resume text and the limitation is documented for submission.

**Edge cases**: No required skills or no positive total weight; no evidence found; equal scores; incomplete profile; unverified evidence; concurrent weight edits.

**Out of scope**: B1 interview questions; B2 duplicate detection; score-based application status changes; excluding candidates below a threshold.

## Edge Cases

- A PDF is not a PDF, exceeds 20 MB, is empty, corrupt, encrypted, or has no extractable text.
- Extraction fails, reaches a service limit, or returns an invalid or incomplete structure; the resume remains available and the user gets a clear status and next action.
- A profile lacks a name, at least one contact method, or at least one skill; it remains visible.
  Readable text can be matched; summary generation still requires completeness.
- A profile has no experience statement, or its experience cannot be compared to numeric job bounds; display “Not stated / not comparable,” keep the profile visible, and do not filter it by default.
- A candidate has several applications and any one is not Hired or Not Proceeding; another job link is blocked with an explanation.
- An evidence quote is not found in the resume text; show “unverified.”
- An HR account is deactivated while signed in; subsequent protected requests are denied.
- An AI or evidence-retrieval call fails; do not fabricate successful extraction or matching, and do not change status.
- Two HR users edit the same record from the same version; only the first save succeeds, while the stale save changes nothing and shows the approved conflict message.
- A matching or summary run completes after one of its source inputs changes; the output is marked “Outdated” and must not be presented as current.

## Operational Constraints and Acceptance Criteria

| ID | Testable acceptance criteria | Edge case | Out of scope |
|---|---|---|---|
| **C1 — Synthetic data** | **Given** development or demonstration data, **When** candidate records and resumes are prepared, **Then** only sample or synthetic candidate data is used and no real personal data is included. | Real personal data is not a permitted test substitute. | Testing or demonstrating with real candidate data. |
| **C2 — Input validation and errors** | **Given** an application input or uploaded file, **When** it is invalid or processing fails, **Then** validation or a clear error is shown and no success is implied. Screens provide loading, empty, success, and error states. Editable jobs, skill weights, candidate emails, application correction states/statuses, and match results/corrections start at version 1; reads return the current version and edits/deletion submit the version read. A stale version saves nothing and shows “Someone else updated this record. Reload and try again.” Email edits check the correction-state and candidate versions together, and no part is saved if either is stale. | Empty, corrupt, encrypted, scanned, oversized, unsupported, service-failure inputs, and stale concurrent edits follow the handling specified in FR2–FR6 and FR8. | Additional input/document formats beyond those specified in FR3. |
| **C3 — Secret protection** | **Given** the user-supplied AI-service credential, **When** the app is configured and used, **Then** the credential is absent from source-controlled material and browser-accessible content. | Credential/service failure follows FR4’s visible failure and retry/manual-entry behavior. | Exposing private credentials to the browser or committing them to the repository. |
| **C4 — Persistence** | **Given** a saved job, profile, application, status, correction, or resume, **When** the app is restarted, **Then** the saved record remains available to an authorized HR user. | An extraction/service failure does not discard an accepted resume. | Public hosting or multi-tenant deployment. |
| **C5 — Main-journey testing** | **Given** the submission build, **When** verification is performed, **Then** the main user journeys are tested with synthetic resumes, bad inputs, and unauthorized-access attempts. | Include unavailable/failed AI processing and manual recovery where specified. | Treating untested journeys as complete. |
| **C6 — Honest completion report** | **Given** incomplete work or a limitation, **When** submission is prepared, **Then** it is identified clearly and no incomplete or untested feature is called complete. | Include any B4 full-resume fallback if used. | Claiming unsupported capabilities or hiding known limitations. |
| **C7 — Time target and deadline** | **Given** the approved schedule, **When** implementation is planned, **Then** mandatory work targets 4–6 hours; B3/B4 may exceed that target; coding ends by 26 December 2026, 8:00 AM IST, before the fixed 12:00 PM IST deadline. | If B4 retrieval is not functional within its approved three-hour window, use and disclose the full-resume fallback. | Extending or changing the fixed deadline. |

Authorization, account roles, shared HR visibility, and private resume access are specified in
FR1, FR3, and AC4. The first Admin is seeded; the expanded Admin workspace is implemented above;
there is no public signup. Inputs are validated, job deletion requires confirmation, and candidate deletion is
excluded and listed as a known limitation.

- Application logs must not contain resume text or personal data, and API error responses
  must not expose stack traces.

## Key Entities

- **HR account**: An Admin or HR user, with active/inactive state.
- **Job opening**: A job title, required skills, and inclusive minimum and maximum years of experience.
- **Candidate**: The profile derived from a resume; contains only name, email, phone, total years of experience, and skills, with original extraction and HR corrections distinguishable.
- **Resume**: The candidate’s uploaded PDF and its extractable text used for evidence verification.
- **Application**: A candidate’s unique link to one job, with its own resume, independent status, and status-change actor/time. A candidate has at most one application per job and may be linked to a different job only when all existing applications are Hired or Not Proceeding.
- **Skill comparison**: A job requirement’s match result and verified or unverified evidence; in B3, also records a distinguishable HR correction.
- **Weighted match result**: In B4, the per-skill weights, matched-skill total, percentage, and sorting value.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a synthetic-data journey, an HR user can create a job and upload a valid PDF, and the resulting job and application remain available after restart.
- **SC-002**: Every extracted candidate record contains only the five specified detail types; unstated values remain empty, and missing required details are identified before matching or summary generation.
- **SC-003**: In test resumes, every displayed verified skill or experience quote is present in the source resume text; every quote that is absent is labeled “unverified.”
- **SC-004**: A skill missing from readable resume text is displayed as “not found in resume”; without readable text, show “Cannot verify - no readable text” and no percentage. Candidates are not hidden or status-changed due to skills, experience, or score.
- **SC-005**: Unauthorized, Admin, and deactivated-user attempts to access candidate profiles or stored resumes are denied; active HR access succeeds.
- **SC-006**: The tested main journey covers successful upload, incomplete/scanned input, extraction failure/manual correction, evidence review, status change, and unauthorized access.
- **SC-007**: If B3 and B4 are completed, B4’s displayed percentage equals the specified formula for all test cases, sorted lists retain all candidates, and no score changes application status.
- **SC-008**: Submission materials include local setup/run instructions, screenshots or capture instructions, tools used, architecture and data model, and known limitations.

## Assumptions

- The product is for a non-technical HR user and should provide clear labels and an obvious next action.
- A candidate application is created or linked by an HR user; a candidate-facing portal is not requested.
- One candidate profile may have multiple job applications over time, but a new link is allowed only after all current applications are Hired or Not Proceeding.
- HR can correct extracted details as part of the mandatory scope. Correcting match outcomes is B3 and starts only after all mandatory requirements pass.
- B4 starts only after mandatory requirements and B3 pass. B1 and B2 are not included. If the approved evidence-retrieval approach has not worked within three hours of B4 work beginning, the approved full-resume fallback is used and disclosed.
- Experience comparison uses only total years stated in the resume or corrected by HR. It is never inferred; missing or non-comparable experience is “Not stated / not comparable.”
- No extra fields, pages, or features are included beyond these requirements. No additional proposals are included.
- The 4–6 hour build target is recommended for mandatory work. B3 and B4 may extend beyond that target, but the fixed deadline is Saturday, 26 December 2026, 12:00 PM IST; finish early enough to test and prepare the README and screenshots.

## Known Limitations

- Candidates without an email can be duplicated because candidate identity matching uses email.
- If HR enters or corrects an email that clashes with another candidate, the save is blocked and the application remains without that email.
- Total experience is “Not stated” unless stated in the resume or entered by HR.

## Submission Deliverables

| ID | Testable acceptance criteria | Edge case | Out of scope |
|---|---|---|---|
| **D1 — Run access** | **Given** the app is not deployed, **When** the deliverables are reviewed, **Then** clear local run instructions are provided; include a live URL only if it is later deployed. | Local instructions must remain usable when no live URL exists. | Public deployment is not part of this build. |
| **D2 — Source repository** | **Given** the submission, **When** its source is reviewed, **Then** a Git repository containing the source code is provided. | Do not include private keys or real personal data. | Repository hosting location is not specified by this deliverable. |
| **D3 — README** | **Given** a fresh local setup, **When** the README is followed, **Then** it documents prerequisites, configuration/environment variables, database setup, and run instructions. | Include the setup needed to run tests and seed the initial Admin. | Undocumented setup steps. |
| **D4 — Workflow evidence** | **Given** the main workflows, **When** the submission is reviewed, **Then** screenshots or a short recording are provided, or clear instructions state what to capture. | If a workflow is incomplete, identify it rather than showing it as complete. | Unrelated screens or workflows. |
| **D5 — AI tools** | **Given** AI tools were used, **When** the submission is reviewed, **Then** the tools and how they were used are listed. | Report tools even if they were used only during development. | Claiming tools or use that did not occur. |
| **D6 — Architecture and data model** | **Given** the submission, **When** its design is reviewed, **Then** it includes a brief architecture overview and database schema/data model. | Identify optional/incomplete B3/B4 parts. | Undocumented architecture claims. |
| **D7 — Limitations and assumptions** | **Given** the submission, **When** it is reviewed, **Then** known limitations, incomplete features, and assumptions are listed. | Include the approved candidate-email and experience limitations. | Hiding known limitations or adding unapproved features. |
