# Research: Admin Workspace Refresh

## Real names and last activity

- **Decision**: Add a nullable real name to users; require it for new HR accounts and allow
  Admins to set it for existing HR accounts. Derive last activity from the latest retained
  audit event with that account as actor; show unavailable if none exists.
- **Rationale**: Login names do not establish real names, and existing audit records already
  contain known actors. Failed logins have unknown actors and must not be attributed.
- **Alternative**: Copy login names or infer missing activity; rejected because it invents data.

## Application labels

- **Decision**: Assign an internal, stable, non-identifying numeric reference to each retained
  application using an additive reference table. Backfill deterministically, create references
  atomically on upload, and show unavailable when an old target cannot be resolved.
- **Rationale**: Existing application identifiers are opaque strings and should not be shown
  in the Admin activity table. An explicit mapping remains stable across database maintenance.
- **Alternative**: Display raw UUIDs or use implicit SQLite row IDs; rejected for readability
  and stable-reference guarantees.

## Audit display and pagination

- **Decision**: Preserve append-only events and existing filters; project allowlisted actions,
  statuses and safe target labels to readable text. Add bounded optional pagination.
- **Rationale**: Historical records lack some labels, and audit metadata must not contain
  candidate names, contact details or free-text reasons.
- **Alternative**: Rewrite historical audit entries or render arbitrary stored JSON; rejected
  because it compromises integrity or privacy.

## Removed settings and notifications

- **Decision**: Remove the Admin routes and UI, stop new notifications, retain historical
  records, and default to the system theme if no personal preference exists.
- **Rationale**: This follows the approved change without deleting history or weakening login
  protection. Existing `default_theme` authentication response can remain as `system` for
  compatibility.
- **Alternative**: Delete tables or disable failed-login auditing; rejected due to data loss
  and security regression.
