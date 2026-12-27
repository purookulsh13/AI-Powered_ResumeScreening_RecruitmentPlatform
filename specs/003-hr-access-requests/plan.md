# Implementation Plan: HR Access Requests

**Branch**: `hr-insights` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

**Status**: Approved on 2026-12-27; implementation and verification status are in [tasks.md](./tasks.md).

## Summary

Replace Admin-created HR accounts with public HR requests, reviewed by Admins. Preserve
existing accounts and recruitment data, keep candidate permissions unchanged, and expose
only the request/profile details authorized by the specification.

## Technical Context

- **Stack**: Python 3.12, FastAPI, SQLite, Angular 21, TypeScript, RxJS and existing CSS.
- **Passwords**: Use the existing `pwdlib` password-hashing mechanism; no new dependencies.
- **Configuration**: Add `ALLOWED_EMAIL_DOMAINS` to `.env.example` and setup documentation;
  configuration values and secrets are never returned to the browser or written to logs.
- **Testing**: pytest, Angular tests and production build; synthetic data only. No live AI.
- **Migration**: Before schema changes, back up and integrity-check the configured database
  outside the repository. Additive, idempotent migrations preserve users, recruitment data
  and audit records. Do not invent missing legacy profile details.
- **Security**: Server role checks and session/XSRF handling remain authoritative. Public
  submissions receive non-enumerating responses; no email is sent.
- **Scope**: Local single-host app; IP limits use the actual peer address. Access requests with
  forwarding headers are rejected; trusted reverse-proxy client-address handling is not implemented.

## Constitution Check

- **Approved scope**: Specification, plan and tasks approved. Implementation is limited to
  that scope and replaces the existing Add HR user functionality.
- **Human control**: Admin explicitly decides account access; HR hiring decisions remain manual.
- **Evidence**: No changes to resume extraction, matching or evidence.
- **Privacy**: Apply server-side role checks, narrow response allowlists, safe audit events and
  existing candidate-data restrictions, including the audited hired-list exception.
- **Simplicity**: Use the existing stack, password library, SQLite transactions and test tools.

**Post-design gate**: Pass, conditional on successful backup, migration,
privacy/authorization/concurrency tests and verification. Password hashes removed from active
request rows may remain in pre-existing backups or SQLite journal history; forensic erasure is
not claimed.

## Project Structure

```text
backend/app/models.py                 schema additions
backend/app/db.py                     migrations, transactions and audit
backend/app/schemas.py                strict input validation
backend/app/api/auth.py               sign-in and public access requests
backend/app/api/admin.py              Admin request review and legacy account completion
backend/app/api/dependencies.py       existing role and XSRF guards
backend/app/main.py                   safe error handling and public-request rate limiting
backend/tests/                        backend tests
frontend/src/app/app.ts                existing sign-in, Admin and HR profile logic
frontend/src/app/app.html              request, review and profile views
frontend/src/styles.css                directly related responsive styling
frontend/src/app/app.spec.ts           frontend tests
.env.example, README.md               configuration and run instructions
specs/003-hr-access-requests/         specification and design
```

## Implementation Approach

1. **Backup and migration**: Back up and integrity-check SQLite. Add nullable legacy HR
   profile fields and an access-request record with decision state and a nullable password
   hash. Retain all existing login names and account IDs. Add indexes and constraints; use
   transactions to enforce cross-table uniqueness without rewriting historical records.
   See [data-model.md](./data-model.md).
2. **Public request and abuse controls**: Validate submitted fields and exact configured
   email domains on the server. Apply a shared SQLite rolling limit of five attempts per
   peer address per ten minutes before processing submission bodies, including invalid and
   duplicate requests. Delete expired limiter records; never trust unverified forwarding
   headers. If the peer address cannot be established, fail closed, except in the explicitly
   enabled synthetic-demo mode: it uses the shared limit across all visitors and displays a
   warning, as specified in [spec.md](./spec.md). Return the same generic accepted response
   for otherwise valid new and duplicate submissions.
3. **Atomic review**: Add Admin-only request listing, pending count and configuration status;
   never return password hashes. Require a confirmation flag before an approval or rejection.
   In one write transaction, recheck status and uniqueness, transfer the existing hash into
   exactly one active HR account on approval or clear it on rejection, record the decision
   and append safe audit events. Clear the request hash after approval as well. Concurrent
   decisions or conflicts must not create partial accounts; uniqueness checks during approval
   exclude the Pending request being approved.
4. **Existing accounts and HR profiles**: Preserve exact legacy login behavior and existing
   passwords. Add a unique normalized email alias when an Admin completes an existing HR
   profile; prevent collision with another account's email or login. Resolve aliases without
   ambiguous matches and apply existing sign-in backoff consistently across aliases. The HR
   profile read is scoped to the current user; its edit schema accepts only phone and office
   location. Admin may complete HR details without changing the existing login.
5. **Angular flows**: Add the request form to sign-in; replace Add HR user with Pending,
   Approved and Rejected request views, a pending badge and decision confirmation. Keep
   existing account activation/deactivation and display legacy accounts without inventing
   a past approval. Show the Admin-only missing-domain setup instruction. Add self-profile
   details and permitted contact edits while preserving personal recruitment analytics.
6. **Verification and delivery**: Add focused backend and frontend tests for migration,
   validation, domains, rate limits, uniform responses, races, decisions, password clearing,
   role checks, aliases, profile scoping and audit redaction. Run full backend/frontend tests
   and build; report manual browser and live-AI checks honestly. Update README and affected
   prior documentation. Commit only after the required phase approvals.

## Design Artifacts

- [Research](./research.md): implementation choices and alternatives.
- [Data model](./data-model.md): fields, validation, uniqueness and state transitions.
- [API contracts](./contracts/api.md): request, review, profile and compatibility behavior.
- [Quickstart](./quickstart.md): synthetic verification and local configuration.

## Complexity Tracking

No constitution violations or new frameworks are proposed. A dedicated request record and
short-lived rate-limit storage are needed for approval history and abuse controls.
