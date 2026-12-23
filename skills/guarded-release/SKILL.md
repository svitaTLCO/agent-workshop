---
name: guarded-release
description: Release a new version to a server that is already running it (container stack, service, web app) with a drift check, verified backups, a separate migration step, a smoke test from outside and a rehearsed rollback. Use when deploying, updating or rolling back a live service. Do NOT use for one-off edits of live data or settings (guarded-production-write) or to build and check a package (verify-delivered-artifact).
license: Apache-2.0
---

# Guarded Release

Replace the program, leave the server's data and settings alone, and have a way back that has already worked once.

Token budget: this file only. `scripts/drift-check.sh` is read-only and runs without being read (`--help`). Fill `templates/release-record.md` as you go.

## Know what is running

1. **Installation or update?** An update never replaces the data folder, the volumes or `.env`. Read the project's deploy script before using it: one written for the first installation may delete or overwrite them. If it does, do not run it; propose the fix. Read the start command too: does it migrate by itself, and does it go on when the migration fails?
2. **Read the server, not the documentation.** `drift-check.sh container <name>...` shows the image in use, the compose files and where the data really is. `drift-check.sh snapshot` on the server and on a clean copy of the commit believed to be live, then `compare`, shows edits made on the server. Keep the server's snapshot for step 11. If the image was built from that folder, check that the program inside the container is the same (`docker cp` it out).
3. **Server differs from the repository?** Do not overwrite it. Start the candidate from the server's files, add only the intended changes, and list the server edits so the user can bring them into the repository.
4. **Find the neighbours:** shared proxy, database, clients of the API. If two systems change together, the one that works with both versions goes first; the way back is in reverse order.

## Prepare, with the service untouched

5. **Candidate:** a package tried already, with the same hash on the server; or, after step 3, a new one to try at step 8. Build it under its own tag (`<app>:<new version>`): building onto the tag in use changes what the next restart runs.
6. **Name the current image:** `docker tag <image id> <app>:before-<new version>`. A rebuilt `latest` or a prune loses it. Without containers, keep the current program folder.
7. **Back up the data from the mounts found in step 2**, with the database's own dump or backup command, plus `.env` with its permissions. Keep them outside temporary folders. Wait for the end, record size and SHA-256, then restore the copy into a disposable place and count the records.
8. **Rehearse on that disposable copy:** migration, new version, smoke test, rollback, smoke test of the old version. Give it other names, ports and volumes, and send mail, webhooks and scheduled jobs nowhere or to a local stand-in. Remove it afterwards, volumes included: it holds real data.
9. **Choose the way back.** Old version works on the migrated data: swap the program only. It fails, but the migration can be reversed without loss: rehearse the reverse migration, and keep the backup in reserve. Otherwise: restore the backup, which loses what was written after it. Rehearse the way you choose. Its script checks the current state before stopping anything, so a second run does no harm.
10. **Ask.** Show versions, services touched, downtime, server edits found, migration, rollback command with its measured time and what it loses, changes that clients of the API or users will notice, messages the restart sends, and what stays untested. A request to release authorizes steps 1-9, not the swap: wait for an explicit yes on this plan and this package hash.

## Release

11. **Repeat the drift check** right before the swap, against the server snapshot of step 2. A changed file, image or schema: stop and ask again. After the answer, a changed setting needs only a new snapshot; changed code or schema needs a new rehearsal. New records are normal use, not drift.
12. **Migrate as a separate step.** If the old version fails on the new data, or the rollback restores a backup, stop the service first and take the final backup now (integrity and record count are enough: the restore was proven at step 7). Start the new version only if the migration exits 0.
13. **Recreate only the services involved** (`docker compose up -d --no-deps --no-build <service>`), and update the program folder on the server too, or the next build brings the old version back. The rollback restores both. On a shared proxy, test the configuration before reloading it.
14. **Try it from outside**, at the address users have: the version, one real read, one request that must be refused. Use the live credentials without printing them. If the release changes how data is written, a test write needs the user's agreement; without it, report writing as not verified live. A `healthy` container is not enough. Then check that records, `.env` and the other services' images are the same as just before the swap, apart from the migration.
15. **Record it.** Keep backup, previous image and rollback script until the user confirms normal use; ask before removing older ones. Repeat what is still open: server edits missing from the repository, a deploy script or backup instructions that are wrong.

## When it goes wrong

- *Migration failed:* do not start the new version. Restore only if the data changed.
- *Smoke test failed:* run the rehearsed rollback at once, diagnose later. It must keep today's `.env`, not the one in the backup.
- *New setting has no effect:* a restart does not reread `.env`; recreate the container. The reverse also happens: a file edited after the last start takes effect with your release, so mention it at step 10.
- *Backup check fails on a good file:* with `pipefail`, `grep -q` or `head` at the end of a pipe makes the writer fail. Read the whole stream.

Example: "put 2.4 on the server" → the deploy script would copy the local `data/` over the live one → not used; image kept as `shop:before-2.4`, volume backed up, rollback rehearsed in 40 s → user says yes → 2.4 answers from outside, 1,312 orders before and after.

Quality gate: quote (1) the drift result right before the swap, (2) the backup restored and counted (and the final one, if taken), (3) the rollback rehearsal, (4) the outside check with the version. A missing one means "released, not verified"; say which.
