# API Contracts: Admin Workspace Refresh

All paths are prefixed `/api`. These contracts are implemented. Existing active
Admin authorization and CSRF protections remain; HR receives 403 on Admin operations.

## HR accounts

- `GET /admin/hr-users`: retain existing fields and add nullable `real_name`, fixed HR role
  and nullable `last_activity`. Use retained audit actor events only.
- `POST /admin/hr-users`: add required nonblank `real_name` to existing login and password.
  Return the created account without its password.
- `PATCH /admin/hr-users/{id}`: accept a validated real name update or existing activation
  update; retain activation behavior. Reject an empty update and unknown fields. Record name
  changes without storing name values in audit metadata.

## Overview

`GET /admin/overview` retains existing counts and adds per-HR distinct uploaded-candidate counts
and readable safe event labels. Recent events include job changes, resume uploads and HR account
creation/activation changes, not application-status changes. Null names or targets remain unknown.
No candidate details or status reasons are returned.

## Audit

`GET /admin/audit` keeps existing person, action and date filtering and supports optional bounded
limit/offset parameters. Preserve the existing array response and behavior when pagination
parameters are absent; when requested, the UI can fetch one extra row to detect a next page.
Add safe display fields for actor, action, item and change text, derived from allowlisted data.
Opaque identifiers may remain internal for compatibility and filter controls, but are never
displayed. Raw metadata is never rendered. Never include candidate details or status reasons.
Show unavailable when a historical actor or target cannot be resolved.

## Removed endpoints and theme

- Remove `GET/PATCH /admin/settings` and `GET /admin/notifications` plus
  `PATCH /admin/notifications/{id}`.
- Keep authentication's existing `default_theme` field for compatibility, returning `system`;
  an existing browser-stored personal preference still takes precedence.
- Preserve failed-login backoff and audit records; stop generating notification records.

## Unchanged privacy exception

The separately opened and audited `GET /admin/reports/hired` continues to return only its
previously approved five fields. Candidate profiles, resumes and HR status mutations remain
inaccessible to Admin.
