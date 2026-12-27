# Data Model: Admin Workspace Refresh

These changes are implemented and migration-tested with synthetic data. The configured database
has been migrated; integrity and foreign-key checks passed, and every backup row remains present
unchanged.

## User

- `User.real_name`: nullable trimmed text up to 200 characters. Existing values remain null; new HR accounts
  require a nonblank value. Admin can set or edit an existing HR user's name.
- `User.last_activity`: derived from the most recent retained audit event whose known actor
  is that user. Null means unavailable, not no activity ever.
- Initials are derived from the real name in the UI; unknown names use a neutral fallback.
- Name changes create a safe audited account-change event without copying either name into
  audit metadata. The current name is used as a display label when available.

## Application reference

- `ApplicationReference.number`: persistent unique positive integer used for display.
- `ApplicationReference.application_id`: unique reference to an existing application. Assign
  exactly one reference to each retained application during migration and atomically to each
  newly committed application.
- Backfill deterministically; never reassign existing references on startup or recycle a
  previously assigned number. Preserve existing application IDs and data.
- Resolve job title from the retained application and job. Missing historical targets show
  unavailable; do not reconstruct deleted data.

## Audit event

Existing append-only event fields and safe metadata remain unchanged. Resolve actor name and
item labels at read time. Account-name edits use an allowlisted action and no name values in
metadata. Failed-login actors and unresolved targets stay unknown. Present only allowed status
transitions; never render arbitrary metadata, candidate data or free-text reasons.

## Retained inactive features

Existing `notifications` and `platform_settings` rows remain intact. No new notifications are
created, and neither table is exposed through the removed Admin endpoints. The user's personal
theme remains in browser storage; absent preference uses system theme.

## Migration safety

Before migration, back up and integrity-check the configured database outside the repository.
Apply additive, idempotent changes and verify repeat startup, referential integrity, original
record counts and reference stability. Abort and report errors rather than guessing or losing data.
