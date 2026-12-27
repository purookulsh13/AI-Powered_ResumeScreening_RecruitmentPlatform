# Research: Multiple Administrators

## Atomic role changes and activation

- **Decision**: Serialize role and activation mutations with SQLite write transactions.
  Recheck the actor's current Admin role, active state and presented session within the
  transaction. Recheck the target and active Admin count before writing. Commit role,
  session removal and audit together.
- **Rationale**: The existing dependency checks authorization before the endpoint's write;
  that check alone can become stale. Two Admins removing each other must not both succeed.
  Existing `BEGIN IMMEDIATE` patterns already serialize access-request decisions.
- **Alternatives**: UI-only checks and a count read before the transaction are rejected
  because concurrent requests could leave no active Admin.

## Password confirmation

- **Decision**: Verify the acting account's existing password using the existing password
  mechanism and shared account login-backoff policy. Reuse or extract the authentication
  logic so its transactions do not nest; recheck the acting session, account and verified
  password hash inside the final role-change transaction. Do not create a new session or
  accept a target's password.
- **Rationale**: An already signed-in session alone does not meet the approved
  reauthentication requirement. Shared backoff avoids an unlimited separate password
  guessing path and prevents aliases from bypassing the account limit.
- **Alternatives**: A browser-only password prompt or a new unrestricted password-check
  endpoint is rejected. Password confirmation is not added to activation changes.

## Sessions and historical data

- **Decision**: Delete all target sessions in the same transaction as a successful role
  change. Retain the same user ID, profile, access-request link, job/application ownership
  and audit references. Existing in-flight responses cannot be recalled; subsequent
  authenticated requests using deleted sessions must fail.
- **Rationale**: A fresh sign-in makes the role transition explicit without destroying
  historical records. Atomic audit failure must also roll back session deletion.
- **Alternatives**: Keeping old sessions or replacing the account is rejected.

## Preserving aggregate attribution

- **Decision**: Keep aggregate recruitment activity for known current and former HR
  contributors, including people who are now Admin. Determine attribution from existing
  creator, uploader, reviewer and status-history links rather than current role. Label
  account activity accurately if it includes events from both roles. Do not infer missing
  historical roles or expose candidate-level details.
- **Rationale**: Current aggregate queries filter by the user's current role; promotion
  would otherwise hide known history or label a known hire as unattributed.
- **Alternative**: Copying or rewriting historical records on promotion is rejected.

## Admin privacy and interface

- **Decision**: Remove the Admin hired-list route and view, retain non-identifying
  aggregates and historical safe audit events, and present role changes using an
  effect-specific confirmation with a masked password field.
- **Rationale**: The approved change removes the earlier candidate-level exception and
  requires informed reauthentication without changing the project's visual stack.
- **Alternatives**: Hiding the list in the browser while leaving its route accessible, or
  collecting the password in an unmasked prompt, is rejected.
