# Validation Guide: HR Access Requests

These are planned checks, not test results. Use the existing local setup in
[README](../../README.md) and synthetic data only.

1. Before migration, create an SQLite backup outside the repository and verify its integrity.
   Configure a synthetic `ALLOWED_EMAIL_DOMAINS` value locally in `.env`; do not commit it.
2. Submit a synthetic request with allowed work and manager domains. Verify the generic
   response, Pending state and inability to sign in. Repeat with an existing email or employee
   ID and confirm the same public response and no duplicate.
3. As Admin, inspect Pending, Approved and Rejected tabs and the Pending badge. Cancel a
   decision, then verify the person and approve a request. Confirm HR login and role denials.
4. Reject another request, verify its password hash is cleared, then reapply using the same
   available identifiers. Test invalid fields, non-allowed domains, empty configuration
   and the five-per-IP rolling limit.
5. With a legacy HR account, confirm the old login still works. Have Admin complete its
   details and add a unique email; verify both sign-in methods, activation/deactivation,
   preserved jobs/applications and HR-only phone/location edits.
6. Inspect audit entries and all responses for password, hash and phone leakage, allowing
   profile phone display only to the authorized HR user and Admin request reviewers.
7. Run the existing backend and Angular suites and the production build. Check the request
   and review flows on desktop and mobile, and record any checks not completed.
