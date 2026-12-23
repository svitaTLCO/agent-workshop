---
name: guarded-history
description: Keep secrets and private data out of a git repository, and take them out of its history when the user asks. Use before the first push, before making a repository public, when a key, password, dump or customer name was committed, or when asked to clean or rewrite history. Do NOT use for ordinary rebase or commit cleanup, or to check a built package (verify-delivered-artifact).
license: Apache-2.0
---

# Guarded History

Deleting a file removes it from the last commit only. Anything pushed must be treated as read by others.

Token budget: this file only. Load `references/rewrite.md` only after the user asked to rewrite. `scripts/scan-history.py` runs without being read (`--help`; Python 3.8+ and git).

**Never print a value.** Not in commands, messages, commits, issues or this chat. Name a secret by its type, file and number in the scan ("value 2, `config/app.yml`"). To see the lines around it use `--context 2`, which hides values; do not open or print a file the scan has flagged, or an untracked one it has not read. If a value shows up here anyway, say so at once: it is exposed, and goes in the list of step 5.

## Before a push

1. **Scan what the push would publish:** `git fetch`, then `scan-history.py --push`. For a first push, or before a repository becomes public: `--refs`. Then `--folder`: files git does not have yet, which the next `git add` would take. Add `--values-from .env` for every local file with real values. **Personal data is searched only if you say what it is:** `--data-from <table>` looks for each cell of a list of customers or people elsewhere, `--terms <file>` for private words, kept outside the repository. If nobody gave you any, report that it was not searched. A dedicated scanner knows more key formats: when the project has one, run it too, with values hidden (`gitleaks git --redact`).
2. **Judge every line.** STOP: real until shown otherwise. `check`: look at the context; test data, local defaults and placeholders are harmless, and are reported as such. A file "only in the history" is published like the others.
3. **Only in local commits?** Nothing leaked yet, and the value can stay valid. Do not push. Rebuild those commits in a temporary clone (`git cherry-pick -n`, take the value out, commit with the same message and date), scan it with the same options, and show the result. Changing the user's commits needs a yes; then keep a backup branch until the push, and delete it after.
4. **Stop the repeat:** ignore rule, value read from the environment, example file with empty values, and the scan in the project's own checks.

Before making a repository public, also look where a scan of git does not reach: issues, pull requests, wiki, releases and packages, build logs and artifacts.

## A secret was already pushed

5. **Revoke first.** A rewrite does not take back a copy. Give the user a list: what it is, what it opens, where it is used, since when it was exposed, who can revoke it. Private repository or unknown readers do not make it safe. You do not revoke or create credentials: the user does.
6. **Order of the change:** published in the open → revoke at once, accept the outage, and say so. Otherwise → new value, put it in every place that uses it, check, revoke the old one. In both cases prove that **the old one is refused**, and look at the access log for the exposed period. Generate new values straight into the secret store or a protected file, not on screen.
7. **Remove it from the current files,** with the ignore rule of step 4. `git rm --cached` keeps the local file.
8. **Is a rewrite still needed?** Usually not for a revoked secret: it costs new hashes, lost signatures, broken pull requests and every clone redone. Usually yes for what cannot be revoked: personal data, customer files, private documents. Explain, recommend one, and let the user decide.

## Rewriting the history

9. Only on an explicit request, following `references/rewrite.md`: verified backup, rewrite in a separate clone, proof of zero, **stop before the forced push**, separate yes for that repository and those branches.

"Clean it up" authorizes the scan, the report and the local preparation. It does not authorize a forced push, deleting a branch or a repository, or switching off a protection.

Example: "make this repository public" → scan of all references, with the customer list as `--data-from`: `.env` deleted in March but only in the history, with 2 values; one customer name in a commit message → list for the user: revoke 2 keys, now → recommendation: rewrite, because the customer name cannot be revoked → backup, rewrite in a clone, scan with the same terms: 0 → question before the forced push.

Quality gate: quote (1) the scan command and its last line, before and after, (2) each value found, by type and place, with "revoked, old one refused", "to be revoked by <who>", "never published, taken out of the local commits" or "harmless because ...", (3) what was not searched, (4) what still holds the old data: clones, forks, pull requests, backups, packages. Without the proof in (2) write "removed from git, still valid".
