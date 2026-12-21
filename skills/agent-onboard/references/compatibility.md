# Compatibility

Single `skills/` source installs to all agents via `npx skills add` or `scripts/install.sh`.
The adapter table below is the single source of truth; the shared installer behind
`scripts/install.sh` (`tools/installer`, a git submodule) embeds it and the `env-detect` probe (`detect-env.sh`) implements the same presence probes (`HAS_*` flags).

| agent (aliases) | global skills dir | project skills dir | instruction root | presence signal |
|---|---|---|---|---|
| opencode | `~/.config/opencode/skills/` | `.opencode/skills/` | `AGENTS.md` (+ `CLAUDE.md` shim) | `opencode` binary or `~/.config/opencode` |
| claude-code (`claude`) | `~/.claude/skills/` | `.claude/skills/` | `CLAUDE.md` | `claude` binary or `~/.claude` |
| codex | `~/.agents/skills/` | `.agents/skills/` | `AGENTS.md` | `codex` binary or `~/.codex` |
| pi | `~/.agents/skills/` | `.agents/skills/` | `AGENTS.md` | `pi` binary or `~/.pi` |
| cursor | `~/.agents/skills/` | `.agents/skills/` | `AGENTS.md` | `cursor` binary or `~/.cursor` |
| aider / generic | `~/.agents/skills/` | `.agents/skills/` | `AGENTS.md` | `aider` binary or `~/.aider.conf.yml` |

Selection: `install.sh [install|uninstall|doctor] --agents a[,b] --skills s[,t] --project|--global [--copy] [--force] [--dry-run]` (or `--profile [airgapped+]<level>[+<platform>]` in place of `--skills`);
omitting `--agents` auto-detects via the presence signals, falling back to all agents.
Unknown agent/skill names exit non-zero listing valid options. Quality gate: `bash scripts/test-install.sh`.

Notes: Pi natively also reads `~/.pi/agent/skills/` (global) and `.pi/skills/` (project); Codex follows
symlinked skill dirs and scans `$CWD/.agents/skills` up to the repo root. The installer targets the shared
`.agents/skills` so one copy serves codex/pi/cursor/aider. Every install is recorded in
`.agent-workshop-manifest.tsv` next to the installed skills. A target is managed when it is a symlink to this
clone's `skills/<name>` (a dangling link ending in `skills/<name>`, left by a moved clone, also counts) or a copy
recorded in that manifest. Managed targets are replaced in either mode; a copy edited by hand is reported as
`DRIFTED` (exit 2) and kept unless `--force`; anything else is refused (exit 2) before any target is touched.
Copies made by the 0.2 installer (marker file `.agent-workshop-installed`) are taken over when they equal the
current skill; one that differs, edited or simply outdated, is reported as `DRIFTED` until `--force`.

Root `AGENTS.md` is read by Codex/opencode/Pi; `CLAUDE.md` shim points to it — no duplicated config.
OS routing: `env-detect` → `env-wsl` (IS_WSL=1) / `env-macos` (darwin) / `env-linux` / `env-windows`.

`install.ps1` mirrors the same table, validation, auto-detect, `-Project` scope, and refusal contract
(copy mode only; symlinks need dev rights). Quality gate: `pwsh scripts/test-install.ps1`
(run by `scripts/ci-local.sh`: pwsh on Linux, plus Windows PowerShell 5.1 on the host when the gate runs from WSL).
