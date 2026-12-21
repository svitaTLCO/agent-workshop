---
name: agent-onboard
description: Bootstrap any coding agent on a new machine. Use when the user says init my agent, bootstrap, set up, configure my environment, what's missing, or refresh my skills.
license: Apache-2.0
---

# Agent Onboard — meta-skill

Prime directive: every machine you configure must produce higher-quality output at lower token cost. Apply `quality-gates` to your own work and `context-diet` to every file you write. Idempotent: safe to re-run. Missing API keys never block installation.

Token budget: this checklist only; per-module skill files load during their step, never bulk.

Trigger phrases (EN/中文): `init my agent`, `set up`, `bootstrap`, `configure my environment`, `what's missing`, `refresh my skills`, `开箱`, `初始化`, `配置 agent`, `补全环境`.

## Step 0 — Locate the toolkit

Paths below are relative to this skill's directory. It ships `references/` and `templates/`; the probe ships in the sibling `env-detect` skill. If `../env-detect/scripts/detect-env.sh` is missing, stop and install it beside this skill (`npx skills add svitaTLCO/agent-workshop -s env-detect`, same agents and scope), then resume.

## Step 1 — Audit current state

Run `bash ../env-detect/scripts/detect-env.sh`. Then check:

- Skills present in agent discovery paths (per-agent global + project dirs: adapter table in `references/compatibility.md`).
- Agents present: `HAS_*` flags from the probe (opencode, claude-code, codex, pi, cursor, aider).
- CLIs: `rtk`, `ollama`, `docker`, `gh`, `node`, `python3`.
- Keys: only presence (env var set?), never print values.

## Step 2 — Detect agents

Map what you found to the agent table in `references/compatibility.md`. Record project vs global scope.

## Step 3 — Diff against catalog

Compare with `references/catalog.md` (every skill this toolkit ships; online, `npx skills add svitaTLCO/agent-workshop --list` shows the live list). List installed / missing. Recommend a profile (`level × platform`, rules in `references/profiles.md`): level and platform default to the deterministic detector mapping over the probe output; the `daily`↔`power` step is asked explicitly (step 4), quoting `HAS_MCP` as heuristic evidence — it never sets a default. Offer `airgapped` when the box is offline.

## Step 4 — Ask (max 5 questions)

1. Profile: confirm detected level (override allowed) — and explicitly: does this box run MCP servers? (`daily` → `power` if yes; the `HAS_MCP` probe reading is heuristic evidence, your word decides) + confirm detected platform + agents to configure (project, global, or both)?
2. Which missing modules to install?
3. Symlink (recommended, easy update) or copy?
4. Local models? Included at `station`; elsewhere only where the platform row in `references/profiles.md` recommends them — else skip.
5. Keys now or later? If now: which keys, target file (`~/.bashrc` AFTER `case $-` guard so non-interactive shells see them, `~/.zshenv`, or `.env`).

## Step 5 — Install

- Skills: `npx skills add svitaTLCO/agent-workshop -s <names> -a <agents> [-g]`. When this skill is a symlink into a clone of the repo, use that clone's `install.sh --agents <a> --skills <s>` instead (works offline).
- CLIs: official sources only (`brew`, `apt`, `winget`, `npm -g`). Never curl-pipe unreviewed scripts.
- Keys: append `export KEY=...` to agreed env file only; ensure file is gitignored when inside a repo.

## Step 6 — Write instruction files

Generate from `templates/AGENTS.md` + selected modules. Write root `AGENTS.md` (≤ 150 lines — split overflow into a skill, never pad); add the `templates/CLAUDE.md` shim (or a `GEMINI.md` equivalent) only if that agent is a target (one-line pointer, no duplication). Wire memory per the `memory-system` skill when requested.

## Step 7 — Verify (`doctor`)

- Every skill installed in step 5 exists in its discovery path with a `SKILL.md` (`npx skills list`, or `ls` of each path).
- One trigger test: ask agent to load a new skill and summarize its `description`.
- If `rtk` installed: `rtk git status` smoke test. If Ollama: `ollama list`.

## Step 8 — Report

Installed / skipped (with reason) / keys deferred / token impact (skills added, AGENTS.md line count, `rtk` savings where measured) / verification output / next step (`refresh my skills` to re-run). Never claim success on failed checks — apply `quality-gates` ladder to this report itself.

Quality gate: every Step-7 check passes — installed skills listed, trigger test summarizes correctly; the report quotes those outputs verbatim.
