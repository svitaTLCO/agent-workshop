---
name: memory-system
description: Wire durable global and project memory for coding agents. Use when preferences, corrections, or failure modes should survive compaction and sessions.
license: Apache-2.0
---

# Memory System

Token budget: two small `MEMORY.md` stores (global, project) loaded at session start; skills and history stay out until referenced.

- Global store: autonomous writes (standing prefs, repeated pitfalls, arch constraints).
- Project store: propose before writing — it lands in the user's repo.
- Start each store from `templates/MEMORY.md`. Never store transient branch state, row counts, or one-off details.

Wire the agent in use. Rows come from each agent's documentation; the Aider path resolution and the Cursor row are not confirmed there, so check them on the machine before relying on them:

| Agent | Global store | Project store | Wiring |
|---|---|---|---|
| OpenCode | `~/.config/opencode/MEMORY.md` | `.opencode/MEMORY.md` | `opencode.json`: `"instructions": ["~/.config/opencode/MEMORY.md", ".opencode/MEMORY.md"]` |
| Claude Code | `~/.claude/MEMORY.md` | `.claude/MEMORY.md` | import line `@MEMORY.md` in `~/.claude/CLAUDE.md`; `@.claude/MEMORY.md` in the project `CLAUDE.md` |
| Codex | `## Memory` section of `~/.codex/AGENTS.md` | `## Memory` section of `AGENTS.md` | none: no import mechanism, the section is the store |
| Pi | `## Memory` section of `~/.pi/agent/AGENTS.md` | `## Memory` section of `AGENTS.md` | none: no import mechanism, the section is the store |
| Aider | a file named by absolute path | `MEMORY.md` at the repo root | `read:` list in `.aider.conf.yml` (home for global, repo root for project; the repo file is loaded last and takes priority); loaded read-only, so add the file to the chat to update it |
| Cursor | not available: user rules live in settings, not in a file | `## Memory` section of `AGENTS.md` | none |

Where the store is a section, keep the template's three headings under `## Memory`. Project rules may add repo `AGENTS.md` on top.

Quality gate: after a compaction/clear, the agent recalls the stored preference without re-asking.
