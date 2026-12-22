---
name: guarded-production-write
description: Change data, files or settings on a live system people already use (website, database, CRM, SaaS tenant) with a backup, preconditions, a minimal write, read-back and a rehearsed undo. Use for one-off production fixes and bulk updates of live records. Do NOT use to deploy a new build, or for changes limited to local or test data.
license: Apache-2.0
---

# Guarded Production Write

Turn "just fix it in production" into a change that stops on surprises and can be undone.

Token budget: this file only. Load one reference for the system at hand: `references/sql.md`, `references/wordpress.md` or `references/tenant.md`.

## Before writing

1. **Find the real source.** Read the current value where the live system reads it. Compare live code and schema with the repository; if they differ, stop and realign first, because a fix based on stale code can overwrite a live one. No repository available: say so and go on.
2. **Find who depends on it.** Logins, notifications, shipping, automations, reports. A correct value in a key field can still lock someone out. Put each dependent item in the question at step 6: include it, exclude it, or leave it as it is.
3. **Build the change set.** One row per item: id, expected old value, new value. This file is the preview, the precondition and the undo source. Never derive the old value at write time.
4. **Back up** what will change, outside temporary folders; if only a temporary place is available, tell the user. Record path, size and SHA-256, and read the copy back.
5. **Rehearse apply and undo** on a disposable copy, using the same code that will run live. A dry run that skips the write path proves nothing about it. If no copy is possible, say so and let the user decide.
6. **Ask.** Show target system, number of items, sample differences, undo command and what stays untested. A request to fix something authorizes the investigation, not the write: wait for an explicit yes on this change set. A yes already given covers only the values it was given on; if one has moved, ask again.

## Writing

7. Check the target's identity and every old value, then write, in one transaction where the system has one. **Any mismatch cancels everything**: report the items that moved; do not skip them silently and do not refresh the expected values to make the check pass.
8. For multi-step changes without a transaction, write a journal entry before each step, so an interrupted run can be resumed or undone.
9. Read back the raw stored value from a new session. Differences between before and after must be exactly the change set, plus the side effects listed in step 2 (audit rows, timestamps).
10. **Check the effect**, through the channel users see. A stored value is not proof that the system uses it.
11. Remove temporary scripts, endpoints and credentials. Keep the backup until the user confirms normal use. If anything was written, fill `templates/change-record.md`.

## When it goes wrong

- *Success reported, nothing changed:* the system reads another field, a cache or a compiled copy. Find it before writing again.
- *Stored value differs from the one sent:* stop. The write function is transforming it; use a lower-level one and rehearse again.
- *Timeout or lost connection:* the outcome is unknown. Look for the result in the target before any retry.
- *Side effect on something else:* run the rehearsed undo, not an improvised fix. The undo must not overwrite edits made after your write.

Example: "set these 124 product weights on the live shop" → change set with 124 rows, 1 row changed since the export → nothing written, row 8812 reported with expected and current value, user decides.

Quality gate: quote (1) the undo rehearsal output, (2) items expected = written = read back, (3) the user-visible check. A missing one makes the change "written, not verified"; say which.
