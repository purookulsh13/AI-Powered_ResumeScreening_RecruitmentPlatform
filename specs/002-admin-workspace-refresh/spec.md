# Feature Specification: Admin Workspace Refresh

**Feature Branch**: `hr-insights`

**Created**: 2026-12-27

**Status**: Approved and implemented; manual browser review pending

**Input**: Refresh Admin Overview, Users & Roles and Audit Logs; improve Admin table spacing
and mobile layouts; remove System Settings and Notifications and their Admin APIs.

**Implemented change**: [Multiple administrators](../004-multi-admin/spec.md)
supersedes the candidate-level Admin hired-list exception and conflicting account
management descriptions below. Manual desktop and mobile checks remain pending.

**Superseded flow**: [HR access requests](../003-hr-access-requests/spec.md) replace the Add
HR user flow below. See that feature's task list for implementation and verification status.

This approved change supersedes conflicting Admin workspace requirements in
[the previous specification](../001-resume-screening/spec.md).

## User Scenarios & Testing

### User Story 1 - Understand Admin activity (Priority: P1)

An Admin sees platform counts, the number of distinct candidates uploaded by each HR user,
and readable recent job, upload and HR account activity.

**Why this priority**: The Overview is the Admin's starting point.

**Independent Test**: Create synthetic jobs and applications under different HR accounts;
verify the counts and recent events without exposing candidate details.

**Acceptance Scenarios**:

1. **Given** active and inactive HR accounts, **When** an Admin opens Overview, **Then** the
   active HR, job and application counts appear, but the inactive HR count card does not.
2. **Given** an HR user uploaded multiple applications for the same candidate, **When** the
   Admin checks that user's count, **Then** that candidate counts once. Unknown historical
   upload attribution is not assigned to an HR user.
3. **Given** job, application-upload, HR account and application-status events, **When** the
   Admin views recent activity, **Then** job, upload and HR account creation or activation
   changes appear with the actor's real name when known; application-status events do not.

### User Story 2 - Manage HR accounts (Priority: P1)

An Admin can find and manage HR accounts in a legible table or mobile cards.

**Why this priority**: Admins need clear account identity and safe activation controls.

**Independent Test**: Create an HR account, search for it by real name, edit an existing HR
account's real name, and confirm or cancel deactivation.

**Acceptance Scenarios**:

1. **Given** an Admin opens Users & Roles, **When** accounts load, **Then** each HR account
   shows an initials avatar, real name, login name, fixed role, active state and last activity.
2. **Given** the Admin selects Add HR user, **When** the Admin supplies a real name, login
   name and initial password, **Then** the HR account is created through the existing
   authorization and validation protections.
3. **Given** an existing HR account lacks a real name, **When** an Admin supplies one,
   **Then** it is saved; until then the name is shown as unavailable, not invented.
4. **Given** an active HR account, **When** the Admin chooses Deactivate, **Then** a
   confirmation is required; cancelling makes no change. Activation remains available.

### User Story 3 - Read audit history (Priority: P1)

An Admin can filter and page through plain-language, privacy-safe audit history.

**Why this priority**: Audit information must be understandable without exposing applicants.

**Independent Test**: Generate synthetic events, filter by person, action and date, and inspect
multiple pages and missing historical targets.

**Acceptance Scenarios**:

1. **Given** recorded activity, **When** an Admin opens Audit Logs, **Then** each entry has
   date and time, person, a coloured action badge, item and a plain-language change, such as
   “Changed status: New → Shortlisted”; raw IDs and JSON are not displayed.
2. **Given** an event targets a job, HR user or application, **When** its item is available,
   **Then** show the job title, HR real name, or a stable non-identifying application reference
   and job title respectively. Unavailable historical targets or names are labeled unavailable.
3. **Given** filters for person, action and date, **When** the Admin applies them or changes
   pages, **Then** only matching events appear; an empty result has a clear empty state.

### User Story 4 - Use a simpler Admin workspace (Priority: P2)

An Admin can use uncrowded tables on larger screens and cards on mobile, without System
Settings or Notifications.

**Why this priority**: The workspace should remain readable while removing unwanted sections.

**Independent Test**: Check every Admin table at desktop, tablet and mobile widths; verify
the personal theme toggle and removal of the two sections and their Admin endpoints.

**Acceptance Scenarios**:

1. **Given** any Admin table, **When** viewed on desktop or tablet, **Then** headers align
   with readable, padded rows and columns; **When** viewed on mobile, **Then** rows are
   presented as readable cards.
2. **Given** an Admin signs in, **When** navigating the workspace, **Then** System Settings
   and Notifications are absent, while the personal light/dark toggle still works.
3. **Given** a request to a removed System Settings or Notifications Admin endpoint, **When**
   it is made, **Then** the removed feature is not accessible through that endpoint.

### Edge Cases

- Unknown, deleted or unattributed actors and targets must not be reconstructed; show
  “Name unavailable” or “Unavailable” as appropriate. Do not expose attempted login names.
- Existing HR accounts without real names remain usable and can be named by an Admin.
- Missing prior activity is shown as unavailable, not an invented date.
- Historical audit entries remain append-only. A missing historical application or job does
  not justify exposing its opaque ID or fabricating its title.
- Repeated applications for the same candidate are counted once per uploader; a candidate
  uploaded by different HR users can count once for each.
- Display loading, empty and error states, including retry where data could not be loaded.
- Existing notification and platform-setting records are preserved; new notifications cease.
- Preserve existing account, job, application, resume, audit and personal theme data.

## Requirements

### Functional Requirements

- **FR-001**: Remove only the inactive-HR count card from Overview; retain inactive accounts
  and their activation controls.
- **FR-002**: Show each HR user's count of distinct candidates in that user's retained uploads,
  without candidate names or contact details. Do not attribute unknown historical uploads.
- **FR-003**: Show recent job, application-upload and HR account creation/activation changes
  with known actor real names; omit application-status events from Overview.
- **FR-004**: Provide real names for new HR accounts and an Admin-controlled way to add or
  edit them for existing HR accounts. Keep unknown names explicitly unavailable.
- **FR-005**: Show initials, real name, login name, role badge, active/inactive badge and
  last activity for each HR account; support real-name search and confirmation before
  deactivation.
- **FR-006**: Make all Admin tables well-spaced and aligned, with mobile card layouts.
- **FR-007**: Present audit date/time, person, action badge, item and changes in plain language;
  support person, action and date filters, pagination and an empty state.
- **FR-008**: Use stable non-identifying application references and job titles for audit items;
  show unavailable where historical information cannot be resolved. Do not display raw IDs,
  raw JSON, candidate names, contacts or status reasons in Overview or Audit Logs.
- **FR-009**: Remove the System Settings and Notifications sections and their Admin APIs.
  Stop creating notifications, preserve existing records, and retain personal theme choice;
  use the system theme when no personal preference exists.
- **FR-010**: Preserve login protection, audit recording, server-side role checks and all
  unrelated HR workflows. Admin candidate access remains limited to the previously approved
  audited hired-list exception. Status changes remain manual.
- **FR-011**: Use no new libraries. Back up and integrity-check the database before any
  schema migration; preserve existing records without inventing historical values.

### Key Entities

- **HR account**: Real name when known, login name, role, activation state and last activity.
- **Application reference**: A stable, non-identifying label associated with an application.
- **Audit event**: An immutable actor, action, target, safe changes and time, subject to
  historical availability.
- **Personal theme preference**: The user's existing browser preference, independent of
  removed platform settings.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All tested HR accounts show the requested identity, role, state and available
  last activity, and deactivation requires confirmation.
- **SC-002**: All tested counts equal the distinct candidate uploads per HR, including
  duplicate-candidate and unknown-attribution cases.
- **SC-003**: All tested audit rows use the specified columns, safe labels and plain-language
  changes; filtering and pagination return the correct events without candidate data.
- **SC-004**: All Admin tables tested on desktop, tablet and mobile have aligned, readable
  content, with mobile cards.
- **SC-005**: Both removed Admin sections and their APIs are inaccessible, personal theme
  selection remains functional, and historical records remain intact in migration tests.
- **SC-006**: Server-side role-denial and privacy tests pass, including the existing hired-list
  exception and manual status behavior.

## Assumptions

- Only synthetic data is used for testing and demonstration.
- Existing application/job/HR behavior outside this change remains in scope as regression
  protection, not as a redesign.
- The identity of unknown historical actors is not inferred from other fields.
- The complete implementation approach and migration will be planned after approval.
