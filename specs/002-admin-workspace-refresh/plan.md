# Implementation Plan: Admin Workspace Refresh

**Branch**: `hr-insights` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

**Status**: Approved and implemented; manual browser review pending.

## Summary

Extend the existing FastAPI/SQLite Admin data and Angular workspace to provide real HR names,
distinct uploaded-candidate counts, readable privacy-safe activity and audit pages, responsive
tables, and removal of the two unwanted sections and their Admin APIs. Keep personal themes,
login protection, historical records and the existing audited hired-list exception.

## Technical Context

- **Stack**: Python 3.12, FastAPI, SQLite, Angular 21, TypeScript, existing CSS and RxJS.
- **Tests**: Existing pytest and Angular test suites; Angular production build; synthetic data only.
- **Scope**: Existing Admin workspace, account/audit endpoints and directly dependent theme code.
- **Constraints**: No new libraries; no candidate names, contacts or status reasons in Overview
  and Audit Logs; no inferred historical data; no automatic status changes.
- **Performance**: Paginate audit queries server-side; compute aggregates in SQLite.
- **Migration**: Before any schema change, make and integrity-check a SQLite backup outside
  the repository. Additive, idempotent migration only; preserve existing records.

## Constitution Check

- Approved scope and approval: specification and plan approved before implementation.
- Human decisions: no status changes, recommendation or candidate-ranking changes.
- Evidence: no changes to resume extraction, verification or matching.
- Privacy/security: retain server role checks, audit protections and existing hired-list exception;
  present only allowlisted event details.
- Simplicity: use existing stack, patterns and tests; no new dependencies.

**Post-implementation gate**: Backup, migration and role/privacy checks passed. Synthetic
mocked browser viewport checks passed; manual visual review remains pending.

## Project Structure

```text
backend/app/models.py                 SQLite schema
backend/app/db.py                     migration, audit and aggregate queries
backend/app/schemas.py                Admin request validation
backend/app/api/admin.py               Admin endpoints
backend/app/api/auth.py                authentication theme default
backend/tests/                         backend tests
frontend/src/app/app.ts                existing Admin component state and actions
frontend/src/app/app.html              Admin views
frontend/src/styles.css                responsive Admin styling
frontend/src/app/app.spec.ts           frontend tests
specs/002-admin-workspace-refresh/     approved specification and design
```

## Proposed Implementation

1. **Backup and additive migration**: Back up and integrity-check the configured database.
   Add nullable HR real names and a stable, non-identifying application-reference mapping.
   Populate references for retained legacy applications in deterministic order, never infer
   names or historical actors, and create references atomically for new uploads. Repeat startup
   safely without changing existing references. See [data-model.md](./data-model.md).
2. **Admin backend**: Extend existing HR create/update/list operations for names and last
   recorded activity; audit name changes without storing the name as audit metadata. Add
   distinct-candidate counts and filtered, safely labeled recent activity to Overview.
   Resolve audit actor/target labels server-side from allowlisted fields, with unavailable
   fallbacks; retain old events and status history. Add optional, bounded audit pagination
   and preserve existing filters and unpaged clients. See [contracts/api.md](./contracts/api.md).
3. **Remove unwanted features**: Remove Admin settings and notification routes and their UI;
   stop creating notifications but keep historical rows. Replace the platform theme default
   with `system` when no personal browser preference exists. Preserve login backoff and audit
   events, including historical settings events.
4. **Angular**: Redesign Users & Roles with name search, add/edit forms, badges, activity and
   deactivation confirmation. Show counts and recent activity in Overview; present paginated
   audit rows as human-readable entries. Add clear loading/error/empty states, keyboard-friendly
   controls, table spacing and mobile cards for every Admin table. Keep the hired list's
   explicit-view and data-clearing protections.
5. **Verify and document**: Run focused migration, authorization, privacy, audit, pagination,
   account, theme and responsive component tests, then full backend/frontend tests and build.
   Check desktop/tablet/mobile layouts with synthetic data where a browser is available;
   report any manual checks not performed. Update affected existing documents after approval
   and implementation. Stop for user review.

Verification: backend 113 passed, frontend 71 passed, production build passed with existing
bundle/CSS budget warnings. A configured-database backup passed integrity check before changes;
the configured database has been migrated. Its integrity and foreign-key checks passed, and
every row in the backup remains present unchanged. A browser check with synthetic mocked
responses verified Admin tables at 300, 614, 800 and 1152 CSS pixels without page-level
horizontal overflow. Live AI and manual visual checks were not run.

## Design Artifacts

- [Research](./research.md): decisions and tradeoffs.
- [Data model](./data-model.md): additive fields, references and retention.
- [API contracts](./contracts/api.md): Admin, audit and theme behavior.
- [Quickstart](./quickstart.md): validation steps.

## Complexity Tracking

No constitution violations or new frameworks are proposed. A reference mapping is needed to
show stable non-identifying application labels without exposing existing opaque IDs.
