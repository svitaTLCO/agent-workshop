---
name: worktree-safety
description: Create, share and remove Git worktrees or temporary project copies without losing data or colliding with other sessions. Use for parallel branches, A/B copies, several agents on one repository, cleaning up old worktrees and their branches, or deleting a project folder that may hold junctions or symlinks. Do NOT use for ordinary branch switching or commits in a single checkout, or for general disk clean-up.
license: Apache-2.0
---

# Worktree Safety

A worktree shares its history with the repository, but its ignored files, detached commits and links belong to it alone. Git deletes them without a word.

Token budget: this file only. `scripts/inspect-worktree.sh` is read-only and runs without being read (`--help`; on Windows run it with Git Bash).

## Create

1. **Look first:** `git worktree list` and `git status`. Another session's uncommitted work stays where it is: do not stash, commit or move it to make room.
2. **Place it beside the repository** (`git worktree add ../<repo>-<topic> -b <branch> <base>`), never inside a build, ignored or temporary folder that a clean-up would sweep away. Name the base commit instead of trusting what happens to be checked out. For a comparison use `--detach <commit>`: no branch is left to delete. A worktree does not contain uncommitted changes; if they are part of what you compare, run that side from the original folder with separate data and port.
3. **Do not link real data into it.** Give models, databases and media to the program with a path setting or an environment variable, or copy them. A junction to them can cost the originals at removal.
4. **It starts without** ignored files (`.env`, dependencies) and with empty submodules. Install dependencies there; copy settings only if the copy may touch the same services.

## Work side by side

5. **Separate what is shared outside Git:** ports, Compose project name (`docker compose -p`), database, output folders, global caches. Before starting a program, look for what it writes: a trial from the original folder also ends up in the real data. If a value is fixed in the project, change it from outside (option, variable, small launcher); if you cannot, run one copy at a time. Check that each port is held by the copy you mean. Tests that fail while two copies run: repeat them alone before looking for a bug.
6. **One writer per folder and per file.** For parallel work start every branch from the same commit, assign files to each, and decide the merge order in advance. Generated files are regenerated after a merge, not merged by hand.
7. **Before you continue a branch,** check whether its pull request is still open. If it was merged halfway, put the remaining commits on a new branch from the updated base.

## Remove

8. **Inspect:** `inspect-worktree.sh <folder>`, or `--all` for every linked worktree. It lists changes, ignored files, commits on no branch, nested repositories, links that lead outside, and processes and containers in use. Read the notes too: they say what was not checked. Exit 0 means nothing found, not permission to delete.
9. **Settle each STOP line** (settled means decided, not gone: an ignored file you agreed to lose is still listed at step 11). What you made in this session you can judge yourself. Anything else, or anything you do not recognize, goes to the user: name the files, their age, and what you propose. A request to remove the folder covers its rebuildable content, not work nobody mentioned.
   - Another worktree inside: `git worktree move <inner> <beside the repository>` first; it takes uncommitted files along. Ask whether it is in use. `git worktree remove` on the outer one deletes it unasked when it sits in an ignored folder.
   - Commits on no branch: `git branch <name> <commit>` keeps them.
   - Ignored files that may be the only copy: move them out, then compare size or hash.
   - Containers and processes: stop only those this copy started. Leave Docker volumes unless the user includes them.
10. **Detach the links** (reversible, so it need not wait for the other answers; note link and target). On Windows `cmd /c rmdir "<link>"`, never with `/s`; in Git Bash write `cmd //c rmdir "$(cygpath -w <link>)"`, because `/c` is taken for a path and nothing is removed. Elsewhere `rm <link>` with no trailing slash. Then check that the target is still full. `git worktree remove` was seen emptying the target of an ignored junction with exit code 0 and no `--force` (Git for Windows 2.53).
11. **Inspect again, then `git worktree remove <folder>`** without `--force`. A refusal is information: read it. `--force` is fine only for the clean submodule the script names, or for changes the user agreed to lose. For a separate clone or a plain copy there is no safety net: push or export what is worth keeping first.
12. **Branches are a separate decision.** Removing the folder keeps the branch. Delete it only if asked, with `git branch -d`; refresh what you know of the remote right before. After a squash merge `-d` refuses: compare with `git cherry -v <base> <branch>` and `git diff <base>...<branch>`. If something exists only there, name it and ask before `-D`, even when the deletion was requested; the same goes for a remote branch. Report the deleted hash: `git branch <name> <hash>` restores it until Git cleans up.
13. **Check:** `git worktree list`, link targets with the same files as before, other worktrees untouched. A listed folder that is missing may be on a disconnected disk: look before `git worktree prune`.

## When it goes wrong

- *A link target was emptied:* stop writing to that disk and tell the user at once. Look for the files in built packages, backups, other copies and the original download, and say what is lost for good.
- *A detached commit vanished with its folder:* `git fsck --no-reflogs --lost-found` in the main checkout, before any `git gc`; then give it a branch.
- *Removal stopped halfway on Windows:* a program holds a file. Find it, close it if it is yours, and repeat; the folder may already be missing files, so do not use it.

Example: "remove the comparison copy" → STOP: `./media` leads to the real archive, `./notes.db` is ignored and exists only there → link detached, archive still 214 files; user wants the notes → moved out, same hash → removed without `--force`, branch kept.

Quality gate: quote (1) the last inspection before removal, (2) how each STOP was settled and by whom, (3) link targets, and real data used by a trial, the same before and after, (4) the final `git worktree list`, (5) hashes of deleted branches. Say what you kept and where.
