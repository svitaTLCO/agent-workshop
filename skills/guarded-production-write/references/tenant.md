# Tenant writes — load for CRM, Power Platform, Microsoft 365 or another SaaS configured through an API

- **Identity first.** Print tenant, environment and signed-in account, and compare them with the expected ones in the script. Keep an allowlist of environments; writes stay off by default behind one explicit parameter.
- **Two backups.** The platform's export (for Power Platform, the unmanaged solution) plus the raw JSON of each object touched, in a folder named after the change. The script refuses to run if they are missing.
- **Stale check.** Compare the live object with the copy just before writing. Send the version you read (`If-Match` with the ETag) where the API supports it.
- **Partial updates.** Know whether the call merges or replaces. A replace built from an incomplete read deletes what was not returned. Follow pagination to the end.
- **Publishing.** Some changes are stored but inactive until published. Verify as a normal user, not as an administrator.
- **Permissions.** Before changing roles or sign-in fields, make sure a second administrator can still get in.
- **Throttling.** Honour `Retry-After`. After a timeout, query the object before sending again.

Undo: write back the saved JSON fields, not a full import, unless the import was the change. Rehearse it on a test object in a non-production environment.
