# Feature Specification: HR Access Requests

**Feature Branch**: `hr-insights`

**Created**: 2026-12-27

**Status**: Approved on 2026-12-27; implementation and verification status are in [tasks.md](./tasks.md).

**Input**: Replace Admin-created HR accounts with HR access requests and Admin decisions.

**Implemented change**: [Multiple administrators](../004-multi-admin/spec.md)
extends account management while preserving access-request history. Manual checks remain pending.

**Implemented, live deployment unverified**: An opt-in synthetic-demo mode may use a shared
access-request rate limit instead of the per-client limit, as specified below. The default
protection is unchanged. Set `DEMO_SHARED_ACCESS_REQUEST_LIMIT=true` to enable it; an unset value
or `false` leaves it off.

This change supersedes the Add HR user flow in the
[Admin workspace specification](../002-admin-workspace-refresh/spec.md). Existing account,
recruitment, role and privacy requirements otherwise remain in effect.

## User Scenarios & Testing

### User Story 1 - Request HR access (Priority: P1)

A prospective HR user requests access from the sign-in page without selecting a role.

**Why this priority**: Requests are the entry point to HR access.

**Independent Test**: Submit synthetic valid and invalid requests and attempt sign-in before
an Admin decision.

**Acceptance Scenarios**:

1. **Given** requests are configured, **When** an applicant selects Request HR access,
   **Then** the form asks for full name, work email, phone, employee ID, department,
   designation, reporting manager name and email, password and password confirmation.
   Office location and reason are optional; all other fields are required.
2. **Given** valid new details and matching passwords, **When** the applicant submits,
   **Then** a Pending request is saved and cannot sign in until approved.
3. **Given** an existing account or pending request shares the work email or employee ID,
   **When** otherwise valid details are submitted, **Then** no duplicate is created and the
   applicant receives the same status and message as for a new eligible request.
4. **Given** a previously rejected request, **When** the applicant requests again with
   otherwise available identifiers, **Then** a new Pending request can be created.
5. **Given** invalid input, a non-allowed email domain, unconfigured domains or rate limiting,
   **When** the applicant submits, **Then** no request is saved and a clear, non-enumerating
   error is shown.
6. **Given** the explicitly enabled synthetic-demo mode, **When** an applicant opens the
   access-request form, **Then** a visible warning explains that requests share a rate limit
   and that the deployment is not production-ready.

### User Story 2 - Review access requests (Priority: P1)

An Admin reviews requests and explicitly approves or rejects each pending applicant.

**Why this priority**: Only an authorized Admin may grant HR access.

**Independent Test**: Review synthetic Pending, Approved and Rejected requests and verify
account creation, rejection and access checks.

**Acceptance Scenarios**:

1. **Given** requests exist, **When** an Admin opens Users & Roles, **Then** Pending,
   Approved and Rejected tabs show request details except passwords and password hashes;
   a badge shows the Pending count.
2. **Given** a Pending request, **When** an Admin confirms the person has been verified
   and approves, **Then** one active HR account is created and the decision is recorded.
3. **Given** a Pending request, **When** an Admin confirms the person has been verified
   and rejects, **Then** no HR account is created and the stored request password hash is
   deleted. Non-password request details remain visible to Admin in the Rejected tab.
4. **Given** a request has already been decided, **When** another decision is attempted,
   **Then** no additional account or conflicting decision is created.
5. **Given** an HR user or unauthenticated visitor, **When** they attempt Admin request
   management, **Then** the server denies access.
6. **Given** no allowed email domains are configured, **When** an Admin opens the workspace,
   **Then** the Admin sees the manual step: set `ALLOWED_EMAIL_DOMAINS` in the local `.env`
   and restart the backend. Do not display configuration values or other secrets.

### User Story 3 - Preserve and maintain HR profiles (Priority: P1)

Existing HR accounts retain their data and sign-in; HR users can view and update only their
permitted contact fields.

**Why this priority**: The transition must not lock out existing users or change hiring data.

**Independent Test**: Use synthetic legacy and newly approved HR accounts to exercise sign-in
and profile access and editing.

**Acceptance Scenarios**:

1. **Given** an existing account without completed details, **When** its user signs in with
   the existing login, **Then** sign-in and existing data continue to work.
2. **Given** an Admin adds a unique work email to an existing HR account, **When** that HR
   user signs in, **Then** both the original login and work email work with the existing
   password. A new approved HR account signs in using its work email.
3. **Given** a signed-in HR user, **When** viewing their own details, **Then** they can see
   their available profile and request details, excluding passwords and hashes, and edit only
   phone and office location. They cannot view or edit another HR user's details.
4. **Given** an existing HR account, **When** an Admin completes its missing details or
   activates/deactivates it, **Then** existing login, recruitment data and permissions are
   preserved. Deactivation continues to take effect on protected requests.

### Edge Cases

- Pending and rejected requests never authenticate; rejected requests retain no password hash.
- Admin role requests are impossible; unexpected role fields are rejected on the server.
- Competing submissions and decisions must not bypass uniqueness or create duplicate accounts.
- Rejecting one request releases its identifiers only if no active account or other Pending
  request already reserves them.
- An email used as a legacy login must not become an ambiguous sign-in identifier for another
  account. Conflicts do not overwrite or rename existing accounts.
- Missing legacy details remain missing rather than being inferred; existing login stays usable.
- No request is accepted when the domain list is missing or empty. Allow only explicitly listed
  exact domains, case-insensitively, without implicit subdomains; this applies to submitted
  work and reporting-manager emails.
- By default, apply a limit of five submissions per IP per ten minutes, including duplicate
  submissions. Do not trust unverified client-provided forwarding headers.
- In explicitly enabled synthetic-demo mode only, apply five attempts across all visitors in a
  rolling ten-minute window instead of the per-IP limit, without relying on forwarding headers.
  One visitor can exhaust the shared allowance for everyone. Requests remain blocked if
  rate-limit storage fails.
- New passwords must contain 12–128 characters; phone numbers must contain 7–15 digits and
  may use common formatting. Employee IDs are compared case-insensitively. Names and
  organization fields are limited to 200 characters. Existing passwords remain unchanged.
- Show loading, validation, success and error states without revealing account existence.
- Audit requests and decisions without passwords, password hashes, phone numbers or arbitrary
  request-field values. Never expose submitted passwords or hashes in any response or log.
- Preserve existing jobs, applications, PDF data, users and audit records through migration.

## Requirements

### Functional Requirements

- **FR-001**: Replace Admin-created HR accounts with a public HR access-request form containing
  exactly the required and optional fields listed above. No applicant can request Admin access.
- **FR-002**: Validate every field, including email syntax and domains, password confirmation
  and required nonblank values, on the server and provide usable form feedback.
- **FR-003**: Accept requests only when `ALLOWED_EMAIL_DOMAINS` contains permitted domains;
  show the Admin the manual configuration step when it is missing or empty.
- **FR-004**: Enforce unique work email and employee ID across Pending requests and existing
  accounts; rejected requests release their reservations. Return the same submission status
  and message for an otherwise valid new request and an existing account or pending duplicate.
- **FR-005**: Hash passwords using the existing password-hashing mechanism; never store the
  confirmation. Remove the request password hash on rejection.
- **FR-006**: Apply the specified per-IP rate limit by default without allowing duplicate
  submissions to bypass it or trusting unverified forwarding headers. Allow the explicitly
  enabled synthetic-demo mode to use the specified shared limit instead; show a visible warning
  and document the limitation in the README. This mode is not suitable for production.
- **FR-007**: Provide Admin-only Pending, Approved and Rejected tabs, safe full request
  details, a pending-count badge and explicit verification confirmation before either decision.
- **FR-008**: Create one active HR account only on approval; preserve rejection history and
  prevent repeat or concurrent decisions. Retain Admin activation/deactivation of HR accounts.
- **FR-009**: Use work email for new HR sign-in. Preserve existing logins and data; allow an
  existing HR account's unique completed work email as an additional sign-in identifier.
- **FR-010**: Allow Admin to complete existing HR details without overwriting existing login
  or hiring data. HR may view only their own details and edit only phone and office location.
- **FR-011**: Audit requests and decisions without passwords, hashes, phone numbers or
  arbitrary personal values. Preserve existing server-side authorization and candidate privacy.
- **FR-012**: Send no email and add no libraries. Use synthetic data for tests and demonstrations.
- **FR-013**: Before any database migration, create an integrity-checked backup outside the
  repository and preserve existing records.

### Key Entities

- **HR access request**: Applicant details, Pending/Approved/Rejected state, decision actor
  and time, and a password hash while Pending; never a stored plaintext password.
- **HR account**: Existing or newly approved account with an optional legacy login and
  work email, profile details and activation state.
- **Audit event**: A privacy-safe record of an access request or decision, without submitted
  passwords, hashes, phone numbers or arbitrary personal values.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All tested Pending and Rejected applicants are denied sign-in; an approved
  applicant can sign in as HR and cannot access Admin-only operations.
- **SC-002**: All tested duplicate, race and retry-after-rejection cases preserve uniqueness,
  produce the specified non-enumerating submission response and create no duplicate accounts.
- **SC-003**: All tested missing configuration, exact-domain and request-rate cases enforce the
  stated restrictions; rejected requests have no stored password hash.
- **SC-004**: Existing account sign-in and recruitment data survive migration tests; HR
  profile authorization and allowed-field restrictions pass.
- **SC-005**: All tested audit records exclude passwords, hashes, phone numbers and arbitrary
  personal values; responses never expose passwords or hashes. Only an authorized Admin may
  view request details, and HR may view their own profile details.

## Assumptions

- The application sends no email; Admin verification and communicating a decision occur outside
  this feature.
- Rejection history keeps non-password details for the requested Admin Rejected tab.
- Existing account details remain optional until an Admin supplies them; no history is invented.
- The signed-in Admin remains the sole authority for granting HR access.
