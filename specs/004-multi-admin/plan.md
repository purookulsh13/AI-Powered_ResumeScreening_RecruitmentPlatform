# Implementation Plan: Multiple Administrators

**Branch**: `multi-admin` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

**Status**: Approved and implemented; synthetic desktop/mobile checks remain pending.

## Summary

Extend the existing two-role account model so an Admin can promote active HR users or
demote other Admins. Verify the acting Admin's password, prevent self-removal and
deactivation, preserve at least one active Admin atomically, end target sessions on role
change and audit the transition. Add the requested account tabs and actions, preserve
access-request history, and remove Admin candidate-level hired-list access.

## Technical Context

- **Language/version**: Python 3.12+; TypeScript with Angular 21.
- **Dependencies**: Existing FastAPI, Pydantic, pwdlib, Angular and test tools; no new libraries.
- **Storage**: Existing SQLite users, sessions, login-backoff and append-only audit tables.
  Existing role values already allow `admin` and `hr`; no schema migration is expected.
- **Testing**: Existing pytest backend suite, Angular CLI tests and production build.
- **Target**: Local web application and synthetic data; no deployment change.
- **Performance/scale**: No new numeric throughput target is approved.
- **Constraints**: Server-side permissions; no candidate/resume access for Admins; preserve
  existing records and prior HR access-request behavior; no new role types.

## Constitution Check

| Principle | Plan |
|---|---|
| Approved scope and approval | Spec approved; obtain plan and task approval before code. |
| Human-controlled decisions | No hiring or application status automation is added. |
| Evidence and untrusted input | Existing candidate workflows remain unchanged. |
| Privacy and security | Enforce role checks and session revocation server-side; remove hired-list exception. |
| Simplicity and honest delivery | Reuse existing tables, protections and runners; document unfinished checks. |

**Gate**: Pass before and after the design, subject to approval. If a schema migration
becomes necessary, stop and update the approved plan; create and verify an external backup
before any migration. Do not start a backend against an existing database without the
backup required by the existing setup instructions.

## Project Structure

### Documentation

```text
specs/004-multi-admin/
  spec.md
  research.md
  data-model.md
  contracts/api.md
  quickstart.md
  plan.md
  tasks.md             # created only in the later tasks phase
```

### Source and tests

```text
backend/app/api/admin.py       # account and role endpoints; remove hired-list route
backend/app/api/dependencies.py # reuse session, XSRF and role checks
backend/app/db.py              # atomic account operations, audit and aggregate attribution
backend/app/schemas.py         # strict role and activation request schemas
backend/tests/                 # focused role, race, audit and privacy regressions
frontend/src/app/app.ts        # account state, actions, confirmation and API calls
frontend/src/app/app.html      # tabs, badges, menu and password confirmation
frontend/src/app/app.spec.ts   # focused UI tests
frontend/src/styles.css        # existing-theme styling if needed
README.md and affected specs   # accurate implemented behavior and limitations
```

## Implementation Approach

1. **Authentication and atomicity**: Reuse the existing password verifier and shared
   login backoff. Within a serialized write transaction recheck the acting session, active
   Admin role, the verified password hash and target state, enforce self and
   last-active-Admin rules, update the role, delete all target sessions and write the
   audit event. Commit or roll back the role, session deletion and audit together.
   Wrong-password backoff and its existing safe failure audit must persist without
   performing a role change.
2. **Activation safeguards**: Extend account management for other Admin accounts while
   retaining HR profile updates and deactivation confirmation. Apply the same transactional
   actor/session recheck and active-Admin invariant to every account-activation route,
   including existing compatibility routes. Do not end target sessions merely for a
   failed role change. Existing active-session checks continue to deny deactivated users.
3. **Privacy and history**: Remove the candidate-level hired-list API and UI for every
   Admin; retain safe aggregate reports and old audit entries. Preserve account IDs,
   names and historical attribution across role changes. Correct current-role-only
   aggregate queries so known former-HR activity and hire attribution do not become
   falsely unknown after promotion; label current and former HR contributors accurately.
4. **Interface**: Add All, Admins, HR and Pending tabs, a role badge and context-specific
   menu. Preserve access to Pending, Approved and Rejected request history. Use a
   password-masked confirmation with a clear explanation of the role and session effects;
   clear password state on cancel, failure, success and sign-out.
5. **Verification and delivery**: After approval and before changing code, mark older
   conflicting specifications as superseded without claiming the feature is built.
   Add targeted server and component tests for
   authorization, passwords, self/last Admin, racing operations, session termination,
   audit rollback, privacy, request history and preserved attribution. Run the existing
   suites and build; report actual results and any unverified manual checks. Update the
   README and implementation-status notes only when they accurately describe the result.

Details and testable response shapes are in [data-model.md](./data-model.md),
[contracts/api.md](./contracts/api.md), [research.md](./research.md) and
[quickstart.md](./quickstart.md).

## Complexity Tracking

No constitution violations or new dependencies are proposed.
