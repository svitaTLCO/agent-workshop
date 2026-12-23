# Rewriting the history

Load only when the user has explicitly asked to remove something from the history of a repository. Works on a separate clone; the user's folder is not touched until the end.

## Prepare

1. **Freeze.** Nobody pushes from step 4 to the end: the user has to tell the colleagues, and collect work not pushed yet. You can prepare everything meanwhile; if the server moves, start again from step 4. List what a rewrite breaks: open pull requests (merge or close them first), signed commits and tags, releases, submodules and deployments that point to a hash, branches of colleagues, other worktrees.
2. **Look at the server** (read-only): forks, open pull requests, protections that refuse a forced push, default branch (does it exist? otherwise new clones are empty), other branches and tags. Never switch off a protection yourself: ask, or prepare a pull request with clean content and say that the history stays.
3. **Save local work.** Uncommitted changes, stashes, untracked files and local-only branches in the user's folder are not in a clone, and the first ones not in a bundle: list them, and save `git diff --binary HEAD` with the backup.
4. **Back up** outside the repository and outside temporary folders: `git clone --mirror <origin> backup.git`, plus `git bundle create local.bundle --all` from the user's folder, and `git bundle verify`. Compare the number of references and the hash of each branch. The backup holds the secret: restrict its permissions, and agree when it will be deleted.

## Rewrite

5. Save the targets once: `scan-history.py --refs [--data-from ...] [--terms ...] [--values-from ...] --write-replacements <private folder>/targets.txt`. For a list of people already deleted, `--data-from <commit>:<path>`: it also finds the names in notes and commit messages, and lists every old name of the file. Add to `--terms` the parts people use alone, such as a surname or a mail domain. Add `--identities` when a name or address must go. Remove the harmless lines from the file by their number, without showing the values. Short or common words are good for searching but would damage other text when replaced: keep those in a separate file, only for the search.
6. Work in a fresh clone: `git clone --mirror --no-local <origin> work.git`. Combine what is needed, `filter-repo` options in one command:

| What must go | How |
|---|---|
| Whole files | `git filter-repo --sensitive-data-removal --invert-paths --path <p1> --path <p2>`. One `--path` for every name the scan lists |
| Words inside files and messages | `git filter-repo --sensitive-data-removal --replace-text targets.txt --replace-message targets.txt`. Exact case: the file from step 5 lists every spelling found. Binary files are not changed: remove those by path |
| Author name or address | `--mailmap <file>`, lines like `New Name <new@example.com> <old@example.com>`. Changes the hash of every commit of that person and all later ones |
| The history has no value | One new commit without parents, built from the current files: `git commit-tree <clean tree>` |

`git filter-repo` is a separate program (2.47 or later for `--sensitive-data-removal`). If it is missing, ask before installing it. With git alone, for a few files: `git filter-branch --index-filter '<script>' --msg-filter '<script>' --tag-name-filter cat -- --all`, where the script does `git rm -q --cached --ignore-unmatch <paths>` and replaces the content of the named files (`git hash-object -w`, `git update-index --cacheinfo`). It leaves the old commits under `refs/original`: delete them (`git for-each-ref --format='delete %(refname)' refs/original | git update-ref --stdin`). Step 8 decides whether it worked.

7. After the rewrite the clone must have no `origin` until the push, so nothing leaves by mistake. `filter-repo` keeps it with `--sensitive-data-removal`, and ends by suggesting `git push --force --mirror origin`: do not run that (step 11). Do `git remote remove origin`, and add it again for the approved push.

## Prove zero

8. In the rewritten clone: `git reflog expire --expire=now --all && git gc --prune=now`, then `scan-history.py --everything --terms targets.txt` with the same options as step 5: it must say `to settle: 0`. Run the same command on the backup too: it must find something, or the proof is worth nothing. Only here "every object" matters: something may remain without a branch.
9. **Nothing else changed.** For each branch, `GIT_ALTERNATE_OBJECT_DIRECTORIES=<backup.git>/objects git diff --stat <old tip> <new tip>` shows only the intended files (without `--stat` it prints the values). Same number of commits, except those left empty. The project's tests pass on a checkout of the new tip.
10. **Stop.** Show the user: repository, branches and tags to overwrite, old and new hash of each, commits changed, what will break, how to go back. Ask for a yes to exactly this. It is a public and irreversible step.

## Publish

11. Check that the server has not moved since the backup (`git ls-remote` against the saved hashes); if it moved, start again from step 4. Push only the approved references, each with its expected old value: `git push --force-with-lease=<ref>:<old hash> origin <ref>`. Do not use `--mirror` when the server has references the user did not approve: it deletes them.
12. **The old commits stay on the server.** They can be opened by hash, from closed pull requests and from forks. On your own server, `git reflog expire --expire=now --all && git gc --prune=now` in the bare repository removes them: include it in the question of step 10. On GitHub, for data that cannot be revoked, Support can remove them (give repository, number of pull requests, first changed commit, never the value); or delete and create the repository again, which also loses issues, stars and settings. Both need the user.
13. Clone again from the server into an empty folder and repeat step 8 there with `--refs`.

## After

14. **Every old clone can bring the data back** with one pull and push. Colleagues, servers, build machines and the user's own folder: clone again, move local work with `rebase` or `cherry-pick`, never `merge`. Check a week later with the same scan.
15. Delete, after asking: backup, bundle, `targets.txt`, working clone. Until then say where they are.

## When it goes wrong

- *The forced push is refused:* a protection. Report it; do not look for a way around.
- *The scan still finds something:* another path, a tag, a message, a binary file, base64 or UTF-16 text. Add it and rewrite from a new clone, not over the rewritten one.
- *`git update-index --remove` did not drop a file:* it skips files still on disk; use `--force-remove`, and check with `git ls-tree -r`.
- *Someone pushed the old history again:* stop, compare with the backup, save the new commits with `cherry-pick`, repeat the push only after a new yes.
