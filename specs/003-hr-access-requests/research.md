# Research: HR Access Requests

## Pending requests and account creation

- **Decision**: Store requests separately from users; create an active HR account only after
  Admin confirmation and approval, in the same transaction as the decision and audit event.
- **Rationale**: Existing authentication reads active `users`; a Pending or Rejected request
  must not authenticate, and repeat decisions must not create multiple accounts.
- **Alternative**: Insert inactive users at submission; rejected because it complicates the
  pending/rejected sign-in and retry-after-rejection rules.

## Passwords and non-enumeration

- **Decision**: Use existing `PasswordHash.recommended()`, validate the confirmation without
  storing it, and remove request-row hashes after rejection or approval. Give otherwise valid
  duplicate and new submissions identical response status and body; apply limits to both.
- **Rationale**: Reuses the established password mechanism and does not reveal account
  existence in the public response.
- **Alternative**: Return a duplicate-specific error or retain rejected hashes; rejected
  because it violates the approved privacy requirements.
- **Limitation**: Clearing a database field does not guarantee forensic removal from prior
  backups, SQLite journals, or filesystem copies; no such erasure is claimed.

## Uniqueness and legacy logins

- **Decision**: Compare normalized work emails and employee IDs; reserve them for Pending
  requests and all existing HR accounts, including inactive accounts. Use SQLite write
  transactions to check both tables and enforce atomic state changes.
- **Rationale**: Partial indexes alone cannot enforce uniqueness across two tables. Rejected
  request rows retain history but no longer reserve either identifier.
- **Alternative**: Automatically merge or rename conflicting legacy accounts; rejected to
  avoid data loss and unintended access changes.

## Rate limit and domains

- **Decision**: Store minimal per-peer attempt timestamps in SQLite for a rolling ten-minute
  limit; use the actual peer address and remove expired entries. Compare each submitted work
  and manager email against explicitly configured exact domains, case-insensitively.
- **Rationale**: SQLite shares limits across app workers on the local host, and explicitly
  configured domains avoid implicit subdomain access.
- **Alternative**: Process-local counters or unchecked forwarded headers; rejected because
  limits could be bypassed or addresses spoofed.
- **Operational constraint**: A reverse proxy must be configured so that only a trusted
  proxy can supply the actual client address; otherwise clients may share a limit.

## Historical accounts

- **Decision**: Preserve existing exact login names and hashes. Add a non-conflicting email
  alias when Admin completes a legacy account; list legacy accounts without inventing request
  or approval history.
- **Rationale**: Existing HR accounts must remain usable and retain their recruitment data.
- **Alternative**: Replace old logins with email or require profile completion before login;
  rejected because it could lock out existing users.
