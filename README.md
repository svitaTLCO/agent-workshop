<div align="center">

# 🧠⚡️ agent-workshop

### Turn any coding agent into a disciplined engineer for your exact machine.

**Higher-quality output · smaller context · execution-proven gates · no token bloat**

<br>

![skills](https://img.shields.io/badge/skills-23%20spec--valid-brightgreen?style=for-the-badge)
![quality](https://img.shields.io/badge/quality%20gates-execution--proven-purple?style=for-the-badge)
![tokens](https://img.shields.io/badge/tokens-budgeted-blue?style=for-the-badge)
![agents](https://img.shields.io/badge/agents-opencode%20%C2%B7%20claude%20%C2%B7%20codex%20%C2%B7%20pi%20%C2%B7%20cursor-orange?style=for-the-badge)
![license](https://img.shields.io/badge/license-Apache--2.0-lightgrey?style=for-the-badge)

</div>

---

## 📑 Contents

- [Why](#why)
- [Quick Start](#quick-start)
- [How It Works](#how-it-works)
- [Supported Agents](#supported-agents)
- [Profiles](#profiles)
- [Module Catalog](#module-catalog)
- [Quality & Token Contract](#quality--token-contract)
- [Security Posture](#security-posture)
- [Repo Map](#repo-map)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Why 🚀

Most agents don’t fail because they lack intelligence. They fail because they arrive **blind**:

- 🌀 No idea whether they’re in WSL, macOS, Docker, Windows, or a bare Linux box
- 📄 Pasted prompts that bloat context and drown the model in irrelevant detail
- 🧨 Shell output flooding the window with logs, colors, and noise
- ❌ “Done” claims with no proof that anything was actually verified

**agent-workshop fixes all four.** It gives every coding agent a machine-aware, quality-gated, token-budgeted onboarding loop:

| Capability | What You Get |
|---|---|
| 🥗 **Context Diet** | Lean instruction files, progressive disclosure, zero padding |
| 🧪 **Quality Gates** | Reproduce → change → prove by execution, never “should work” |
| 🪙 **Token Budgets** | Every module declares what stays *out* of context until needed |
| 🌍 **Machine Awareness** | WSL / macOS / Linux / Windows probes drive sensible defaults |
| 🔁 **Safe Bootstrap** | Idempotent installer, no secrets, no curl-pipe chaos |

> 💡 **Say one phrase** — `init my agent` — and the agent audits your machine, detects what’s missing, asks at most five questions, installs your stack, and proves it worked.

## Quick Start ⚡

### Option A — Skills CLI (recommended)

```bash
# Browse what’s available
npx skills add svitaTLCO/agent-workshop --list

# Install everything globally
npx skills add svitaTLCO/agent-workshop -g -y

# Or pick specific skills + agents
npx skills add svitaTLCO/agent-workshop -s agent-onboard -s env-detect -a opencode -a claude-code -g
```

### Option B — Pure Bash (no Node required)

```bash
git clone --recurse-submodules https://github.com/svitaTLCO/agent-workshop.git
cd agent-workshop
./scripts/install.sh                                  # global; auto-detects agents present on this machine
./scripts/install.sh --agents opencode,claude-code --skills context-diet   # per-agent + per-skill picks (validated)
./scripts/install.sh --project --copy                 # project-scoped (./.opencode, ./.claude, ./.agents next to cwd), copied not symlinked
./scripts/install.sh --profile daily+linux             # exactly the skills of a profile: [airgapped+]<level>[+<platform>]
./scripts/install.sh doctor                           # OK / MISSING / DRIFTED / FOREIGN for every target
./scripts/install.sh uninstall                        # removes only what this installer placed (its links and tracked copies)
```

The installer is the shared [skills-installer](https://github.com/svitaTLCO/skills-installer), included as a git
submodule in `tools/installer` and configured by `installer.conf`. A clone made without `--recurse-submodules`
fetches it on the first run. A copy you edited by hand is reported as `DRIFTED` and kept; `--force` overwrites it.

### Windows

```powershell
powershell -File scripts/install.ps1                                     # global; auto-detects agents
powershell -File scripts/install.ps1 -Agents opencode,codex -Project      # per-agent picks, project-scoped (copy mode)
```

Same adapter table and ownership rules as `install.sh`; tested on Windows PowerShell 5.1 by `scripts/ci-local.sh` when it runs from WSL — details in [`skills/agent-onboard/references/compatibility.md`](skills/agent-onboard/references/compatibility.md).

### Then, inside any agent:

```text
init my agent
```

or simply: **“bootstrap”**, **“set up”**, **“what’s missing”**, **“refresh my skills”**.

### Option C — Claude Code plugin

```bash
claude plugin marketplace add svitaTLCO/agent-workshop
claude plugin install agent-workshop@agent-workshop
```

## How It Works 🧭

The core meta-skill (`agent-onboard`) runs a strict, repeatable loop:

1. 🔍 **Audit** — Run the `env-detect` probe (`detect-env.sh`) to fingerprint OS, arch, shell, WSL, container, RAM, tools
2. 🧭 **Detect Agents** — Map discovered environments to supported agents and scopes
3. ⚖️ **Diff Against Catalog** — Compare installed vs. missing modules, recommend by profile
4. ❓ **Ask (max 5)** — Profile, modules, symlink/copy, local models, keys — nothing else
5. 📦 **Install** — Copy/symlink skills, wire templates, pull CLIs from official sources only
6. ✍️ **Write Instruction Files** — Generate a lean root `AGENTS.md` (+ optional `CLAUDE.md` shim)
7. 🩺 **Verify (`doctor`)** — Run validators, smoke tests, and trigger checks before claiming success
8. 📣 **Report Evidence** — Installed / skipped / deferred / token impact / next step — always with proof

> ✅ **No step reports success without executable evidence.** That’s not a feature; it’s the floor.

## Supported Agents 🤝

One `skills/` directory, installed cleanly across ecosystems:

| Agent | Instruction Root | Skill Discovery Path |
|---|---|---|
| 🟢 **OpenCode** | `AGENTS.md` / `CLAUDE.md` | `.opencode/skills/`, `~/.config/opencode/skills/` |
| 🟠 **Claude Code** | `CLAUDE.md` | `.claude/skills/`, `~/.claude/skills/` |
| 🟣 **Codex** | `AGENTS.md` | `.agents/skills/`, `~/.agents/skills/` |
| 🔵 **Pi** | `AGENTS.md` | `.agents/skills/`, `~/.agents/skills/` |
| 🩵 **Cursor** | `AGENTS.md` | `.agents/skills/`, `~/.agents/skills/` |
| ⚪ **Aider / others** | `AGENTS.md` | `.agents/skills/` |

Root `AGENTS.md` is the single source of truth; shims point to it — no duplicated config.

## Profiles 🎛️

A profile is **level × platform** — pick a footprint, the detector picks your machine's home:

| Level | You get |
|---|---|
| 🪶 `micro` | core probes only — CI, containers, ephemeral boxes |
| 🌱 `lean` | + onboard / refresh loop — older or low-RAM boxes |
| ⚡ `daily` | + `shell-rtk`, `memory-system` — the workhorse default |
| 🔌 `power` | + `mcp-essentials` — when you run MCP servers |
| 🧪 `station` | + `local-models` — NPU/GPU research boxes |

Platforms (`linux` / `mac` / `windows-native` / `windows-wsl`) add the matching env module; `windows-wsl` loads both Windows skills. Offline? The `airgapped` modifier composes with any level. The detector proposes level and platform deterministically; the `daily`↔`power` step is always an explicit question, because no probe can know MCP usage for certain.

Full spec and mapping rules: [`skills/agent-onboard/references/profiles.md`](skills/agent-onboard/references/profiles.md) (canonical source).

## Module Catalog 🧰

```text
skills/
  🤖 agent-onboard      audit → install → verify (the brain)
  🧪 quality-gates      definition of done + verification ladder
  🥗 context-diet       subtractive context engineering + budgets
  🧭 env-detect         OS / arch / WSL / RAM / tool probe
  🪟 env-wsl            WSL2 home: paths, Docker, daemons/persistence, USB/GPU, network tuning
  🍏 env-macos          capability scan (Silicon vs Intel split), Ollama MLX, brew services, local-model tiers
  🐧 env-linux          systemd daemons, apt/dnf/pacman, toolchains & GPU stacks (CUDA/ROCm/Vulkan), USB/udev, desktop-or-headless
  🖥️  env-windows        pwsh, winget, workload routing, native builds, daemons/Ollama/Docker
  ⌨️  shell-rtk          token-optimized shell wrapper (60–99% savings)
  🧮 local-models       RAM-based model picker + agent wiring
  🔌 mcp-essentials     minimal MCP set per task
  💾 memory-system      global + project memory wiring, per agent
  🛠️  skill-creator      scaffold new skills with template + lint
  🔎 repo-review         evidence-backed repository and PR review reports
  🚧 guarded-production-write  one-off live changes: backup, guards, read-back, rehearsed undo
  📦 verify-delivered-artifact  build, inspect and try the package itself, not the sources
  🚀 guarded-release     update a live server: drift check, backup, migration step, rehearsed rollback
  🔌 read-only-contract-check  how an external API or database really behaves, without writing
  🌳 worktree-safety    parallel copies of a repo, removed without losing work or linked data
  ⚖️  controlled-comparison  is it really faster or better? alternated runs, rule fixed first
  🔗  mcp-client-proof     the updated MCP connector works in the real client, not only in tests
  🕵️  guarded-history      no secrets or private data in a push; out of the history on request
  🖼️  visual-check         how a page really looks, and what changed since before
```

Templates, scripts, and docs live alongside — see [Repo Map](#repo-map).

## Quality & Token Contract 🧾

This isn’t a slogan. It’s a binding constraint applied **horizontally across the entire core** — every skill, script, template, doc, installer path, and generated file.

- 📏 **Token budgets** declare what stays unloaded by default
- 🧪 **Quality gates** define the executable check that proves a module worked
- 🚫 **Any change that grows context without measured quality gain is a regression**

See [`docs/quality-token-contract.md`](docs/quality-token-contract.md) for the full contract.

## Security Posture 🔐

- 🔒 **Never prints or commits secrets** — key presence checks only, values stay in env files
- 📦 **Official package sources only** — `brew`, `apt`, `winget`, `npm -g`; no curl-pipe
- 🔁 **Idempotent, data-safe installer** — safe to re-run, no drift; both modes refuse to touch skill dirs or links they did not create (exit 2, checked before any change), and `--uninstall` removes only their own
- ✅ **Spec validation** — `python3 scripts/validate-skills.py` enforces naming, description, body limits, and per-skill token-budget/quality-gate declarations (structural check only, not YAML)
- 🔍 **Consumer discovery gate** — `scripts/test-skill-discovery.sh` executes the real installer CLI (`npx skills add ./ --list`) and fails on YAML parse errors or undiscovered skills

## Repo Map 🗺️

```text
agent-workshop/
├── AGENTS.md               # repo-wide agent instructions + quality/token invariants
├── README.md               # you are here
├── CONTRIBUTING.md         # how to add your own “knife”
├── LICENSE                 # Apache-2.0
├── skills/                 # 23 spec-valid agent skills
│   ├── agent-onboard/
│   ├── quality-gates/
│   ├── context-diet/
│   └── …                   # env, shell, models, memory, MCP, creator, review, live writes, packages, releases, contracts, worktrees, comparisons, MCP proof, history, page looks
├── scripts/
│   ├── check-profiles.py   # profile/doc consistency guard
│   ├── detect-env.sh       # wrapper for skills/env-detect/scripts/detect-env.sh
│   ├── gen-catalog.py      # regenerates the onboarding catalog (--check in ci-local.sh)
│   ├── install.sh          # bash installer: wrapper around tools/installer
│   ├── install.ps1         # PowerShell installer: wrapper around tools/installer
│   ├── test-install.sh     # installer regression gate
│   ├── test-install.ps1    # PowerShell installer regression gate
│   ├── ci-local.sh         # local release gate: runs every check (no hosted CI)
│   ├── check-no-internal.sh # refuses home paths, Azure hostnames, personal emails
│   ├── test-manifest.py    # package checker regression gate
│   ├── test-drift-check.sh # server drift checker regression gate
│   ├── test-inspect-worktree.sh # worktree inspection regression gate
│   ├── test-ab.py         # A/B measurement regression gate
│   ├── test-mcp-snapshot.py # MCP package snapshot regression gate
│   ├── test-scan-history.py # secret and private data scan regression gate
│   ├── test-visual-check.mjs # page capture and picture comparison regression gate
│   ├── test-skill-discovery.sh  # consumer discovery gate (npx skills add ./ --list)
│   └── validate-skills.py  # structural spec compliance linter
├── docs/
│   ├── compatibility.md    # pointer → skills/agent-onboard/references/
│   ├── profiles.md         # pointer → skills/agent-onboard/references/
│   ├── quality-token-contract.md
│   └── skill-authoring-standard.md
└── .claude-plugin/         # Claude plugin manifest
```

## Roadmap 🛰️

- [ ] Per-environment sysadmin skills (day-2 ops beyond the diagnose/verify pairs, per OS)
- [ ] Dedicated memory layer (durable cross-session store beyond `memory-system`)
- [ ] More battle-tested DevOps patterns (CI/CD, IaC, rollout/rollback runbooks)

## Contributing 🤝

Want to add your personal army-knife? Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`skills/skill-creator/SKILL.md`](skills/skill-creator/SKILL.md).

Every PR must include:

- ✅ Spec validation pass (`python3 scripts/validate-skills.py`)
- ✅ Clear statement of which machine/workflow it optimizes
- ✅ Verification evidence (`doctor` output or before/after token measurement)
- ✅ Local gate green (`bash scripts/ci-local.sh`: structure, profiles, internal identifiers, installer regression in bash and PowerShell, consumer discovery, shellcheck) — this repo has no hosted CI
- ✅ No secrets, no drift, no silent behavior changes

## License 📜

[Apache-2.0](LICENSE) — matching the `anthropics/skills` examples.

<div align="center">

**Built for engineers who refuse to waste context.**

</div>
