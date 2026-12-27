# Validation Guide: Multiple Administrators

Do not run these checks against real candidate data or an unbacked-up existing database.
Use isolated synthetic test databases and synthetic accounts. Before any startup that
may migrate an existing database, follow the verified external backup instructions in
the [project README](../../README.md).

## Automated checks

After implementation, from the project root:

```powershell
cd backend
..\.ven\Scripts\python.exe -m pytest tests -q
cd ..\frontend
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js test --watch=false
.\node_modules\node\bin\node.exe .\node_modules\@angular\cli\bin\ng.js build
```

Record actual counts, failures and build warnings; do not claim a live or manual check
passed based only on mocks.

## Synthetic manual checks

1. In a separate synthetic local database, request and approve an HR account. Sign in
   as Admin; open Users & Roles and check All, Admins, HR, Pending, Approved and Rejected.
2. Promote the active HR account using the acting Admin's password and confirmation.
   Verify all existing sessions of the promoted user are rejected, then sign in again
   and confirm Admin pages work but candidate profiles and PDFs do not.
3. Sign in as a different Admin and demote the promoted user. Check that their sessions
   end, their original HR data remains associated with them, and a new HR sign-in works.
4. Attempt self-demotion, self-deactivation, promotion of inactive HR, wrong-password
   confirmation and a last-active-Admin removal/deactivation. Confirm no unintended
   role or session change occurs.
5. Confirm the role-change audit shows actor, target, old role, new role and time without
   passwords or candidate details. Check aggregate reports and request history, and
   verify the former hired-list route cannot expose candidate information.
6. Exercise simultaneous Admin changes with the automated concurrency tests; UI-only
   checks are insufficient to establish the atomic invariant.
7. Check the existing theme and responsive account views at desktop and mobile widths.
   Never display real account information, passwords, keys or configuration files.
