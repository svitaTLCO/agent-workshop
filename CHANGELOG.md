# Changelog

Notable changes to agent-workshop. Versions follow `.claude-plugin/plugin.json`.

## [Unreleased]

### Added

- `guarded-production-write`: one-off changes to live data, files or settings,
  with a change set, backup, preconditions, read-back and a rehearsed undo.
  Ships a guarded bulk-update template for PostgreSQL. Trigger selection is
  not measured yet (`docs/skill-authoring-standard.md`, V1-V4).
- `verify-delivered-artifact`: build, inspect and try the package a recipient
  gets. `scripts/manifest.py` lists a folder, tar or ZIP-based package and fails
  on missing files, secrets, unsafe paths and altered binaries; covered by
  `scripts/test-manifest.py` in `ci-local.sh`. Trigger selection is not measured
  yet.
- `guarded-release`: update a server already in use without touching its data
  and settings, with a rehearsed rollback. `scripts/drift-check.sh` (read-only)
  compares a server with the repository and shows the image in use and where the
  data is; covered by `scripts/test-drift-check.sh` in `ci-local.sh`. Trigger
  selection is not measured yet.
- `read-only-contract-check`: verify with read-only calls how an external API,
  database or vendor service really behaves before building on it. Trigger
  selection is not measured yet.
- `worktree-safety`: create, share and remove worktrees and project copies
  without losing work. `scripts/inspect-worktree.sh` (read-only) shows what a
  removal would lose: local changes, ignored files, commits on no branch, nested
  repositories, links that lead outside, processes and containers in use;
  covered by `scripts/test-inspect-worktree.sh` in `ci-local.sh`. Trigger
  selection is not measured yet.
- `controlled-comparison`: compare two versions, settings, models or methods with
  a rule fixed in advance. `scripts/ab.py` alternates two commands, or reads
  values measured elsewhere, and claims a difference only when a rank-based
  interval supports it; covered by `scripts/test-ab.py` in `ci-local.sh`.
  Trigger selection is not measured yet.
- `mcp-client-proof`: prove that an updated MCP server, app page or `.mcpb`
  connector works in the client people use. `scripts/mcp-snapshot.py` starts the
  package from an empty folder, records tools and pages in both protocol eras
  (2026-07-28 and earlier), and stops an update with an unchanged version or page
  address; covered by `scripts/test-mcp-snapshot.py` in `ci-local.sh`. Trigger
  selection is not measured yet.
- `guarded-history`: keep secrets and private data out of a push, and take them
  out of the history on explicit request, stopping before the forced push.
  `scripts/scan-history.py` reads commits, messages and leftover objects without
  printing the values, and proves that nothing is left after a rewrite; covered by
  `scripts/test-scan-history.py` in `ci-local.sh`. Trigger selection is not
  measured yet.
- `visual-check`: see how a page really looks at several widths, themes and in
  print, and compare it with an earlier version or an original.
  `scripts/visual-check.mjs` uses the installed Chrome, Edge or Chromium without
  packages, reports what can be measured, names the text and rows that changed and
  never says that a page looks right; covered by `scripts/test-visual-check.mjs`
  in `ci-local.sh`. Trigger selection is not measured yet.
- `env-windows`: traps for Windows PowerShell 5.1 encoding, `ConvertTo-Json`
  depth, Python text encoding, regex backslashes, `sed -i` on CRLF files,
  `grep -q` with `pipefail`, and the `python3` Store alias.
- `env-wsl`: how to send commands from Windows, `pkill -f` self-match, and
  `--network host` under Docker Desktop.

### Changed

- `quality-gates`: rung 6 adds one independent review for changes that touch
  data, security or production, span several components, or go to a customer
  (`references/independent-review.md`). A new test or check must be seen
  failing once. The description is unchanged, so skill selection is too.

### Fixed

- `env-windows` recommended junctions without a warning. `git worktree remove`
  follows a junction inside the worktree and deletes the target's files, even
  without `--force`; the skill now says so and gives the safe removal order.

## [0.3.0] - 2026-12-21

### Changed

- `scripts/install.sh` and `scripts/install.ps1` are now thin wrappers around
  the shared [skills-installer](https://github.com/svitaTLCO/skills-installer)
  1.1.0, a git submodule in `tools/installer` configured by `installer.conf`.
  Clone with `--recurse-submodules`; a plain clone fetches it on first run.
- Copies are tracked by a hash manifest (`.agent-workshop-manifest.tsv` next
  to the installed skills) instead of a marker file inside each copy.
  **Behavior change:** a copy edited by hand is no longer overwritten on
  re-install; it is reported as `DRIFTED` (exit 2) and kept until `--force`.
  Existing links are taken over. A copy made by the 0.2 installer is taken
  over when it equals the current skill; otherwise (edited, or a skill that
  changed since, such as `agent-onboard` in this release) it is reported as
  `DRIFTED`: run `--copy --force` once.
- The `airgapped` rule is a `modifier` row in `scripts/profiles.tsv`,
  generated from the profiles spec, no longer code in the installers.
- `eval/README.md` states that the 61/61 baseline is a fit to the suite, not
  held-out evidence.

### Added

- `install.sh doctor`, `uninstall` as a subcommand, `--force`, `--dry-run`,
  `--symlink`; the same on PowerShell (`doctor`, `-Force`, `-DryRun`).

## [0.2.1] - 2026-12-21

### Fixed

- Skill selection: `repo-review` no longer triggers on a plain question about
  one file, `quality-gates` no longer triggers on ordinary coding tasks, and
  `template-skill` is no longer shadowed by `skill-creator`. Four descriptions
  reworded; `eval/runs/baseline-003` scores 61/61 (was 55/61).
- `skill-creator` frontmatter is valid YAML again.
- `eval/run.py`: amending the suite no longer rewrites the summaries of
  earlier full-suite runs.

### Added

- Azure eval call cap raised from 1,500 to 2,500.
- Eval scenarios for `repo-review` (the suite grows from 56 to 61 records) and
  a new reference run, `baseline-002`.

## [0.2.0] - 2026-12-21

### Fixed

- Installers: one ownership rule for symlink and copy mode. A skill directory
  or link the installer did not create is refused (exit 2) before anything
  changes; switching mode works in both directions; skill names are validated;
  `install.ps1` accepts comma-separated lists.
- A symlink into another tool's `skills/<name>` directory is no longer
  treated as ours; only links to this clone, or dangling ones left by a moved
  clone, are replaced.
- Skills installed on their own are self-contained: `agent-onboard` ships its
  references and templates, and the environment probe lives in `env-detect`.
- `eval/run.py` validates run ids (a path-like id could delete a directory
  outside `eval/runs`); `eval/spend.log` is tracked, as documented.
- `detect-env.sh`: `CPU_CORES` on Linux, container detection beyond
  `/.dockerenv`, project MCP config looked up at the repository root.
- `local-models`: corrected two model names against the Ollama registry
  (Llama 3.1 8B, Qwen2.5-Coder 32B).

### Added

- `install.sh --profile` / `install.ps1 -Profile`: install the skill set of a
  documented profile, `[airgapped+]<level>[+<platform>]`.
- `install.sh --uninstall` / `install.ps1 -Uninstall`.
- `memory-system`: wiring for OpenCode, Claude Code, Codex, Pi, Aider, Cursor.
- `.claude-plugin/marketplace.json`: the repo can be added as a Claude Code
  plugin marketplace (it had a plugin manifest but no marketplace file).
- `scripts/ci-local.sh`: the full gate, run locally (no hosted CI).

### Changed

- `templates/CLAUDE.md` is now the one-line import `@AGENTS.md`.
- `validate-skills.py` parses frontmatter as YAML (needs PyYAML).

## [0.1.0]

Initial public version.
