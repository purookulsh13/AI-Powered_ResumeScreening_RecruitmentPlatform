# Validation Guide: Admin Workspace Refresh

This guide describes checks to run after implementation, not completed results. Use only
synthetic data and the existing local setup in [README](../../README.md).

1. Back up the configured SQLite database outside the repository and integrity-check the
   backup before starting a version that performs the additive migration.
2. Start the updated backend and frontend. Verify old accounts, applications, audit history,
   PDF access and personal theme preference remain intact; repeat startup and confirm
   application references remain unchanged.
3. As Admin, create an HR account with a real name; name an existing account, search for it,
   inspect last activity, and cancel then confirm deactivation. Verify deactivated access is
   denied and activation works.
4. Upload synthetic applications as different HR users, including the same candidate for
   multiple jobs. Check distinct-candidate counts and safe Overview activity.
5. Generate synthetic job, upload, account and status events. Verify Audit Logs' labels,
   status transition, filters, pagination, missing-data fallbacks and empty state; confirm
   no candidate details or raw IDs appear.
6. Verify all Admin tables on desktop, tablet and mobile, including the hired list. Confirm
   personal theme selection works and removed pages and endpoints are unavailable.
7. Verify HR/Admin role denials, failed-login protection and the existing hired-list view audit.
   Run backend and frontend suites and the production build using the existing README commands.
   Record results, warnings and any unperformed manual checks.
