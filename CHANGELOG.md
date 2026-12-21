# Changelog

Notable changes to agent-workshop. Versions follow `.claude-plugin/plugin.json`.

## [Unreleased]

### Changed

- `eval/README.md` states that the 61/61 baseline is a fit to the suite, not
  held-out evidence.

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
