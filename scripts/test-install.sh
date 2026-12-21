#!/usr/bin/env bash
# Quality gate for scripts/install.sh: runs in throwaway HOME/PWD and asserts exact effects.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
I="$ROOT/scripts/install.sh"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
ok(){ echo "ok: $1"; }; fail(){ echo "FAIL: $1" >&2; exit 1; }
H="$T/h1"; mkdir -p "$H"
HOME="$H" bash "$I" --agents opencode --skills context-diet --global --copy >/dev/null
[ -d "$H/.config/opencode/skills/context-diet" ] || fail "narrow agent+skill copy target missing"
if [ -e "$H/.claude" ] || [ -e "$H/.agents" ]; then fail "untouched agents were modified"; fi
ok "selection honored (agent x skill x scope, other targets untouched)"
H="$T/h2"; mkdir -p "$H"
HOME="$H" bash "$I" --agents codex,pi,cursor --skills quality-gates --global >/dev/null
[ -L "$H/.agents/skills/quality-gates" ] || fail "shared .agents dedupe failed"
if [ -e "$H/.claude" ] || [ -e "$H/.config/opencode" ]; then fail "dedupe leaked other paths"; fi
ok "shared .agents path deduped across codex/pi/cursor"
H="$T/h3"; mkdir -p "$H"
if HOME="$H" bash "$I" --agents bogus --global >/dev/null 2>"$T/e3"; then fail "unknown agent accepted"; fi
grep -q "valid:" "$T/e3" || fail "unknown-agent error lacks valid list"
if HOME="$H" bash "$I" --agents opencode --skills nosuch-skill --global >/dev/null 2>&1; then fail "unknown skill accepted"; fi
ok "invalid agent/skill rejected with non-zero exit + valid names"
H="$T/h4"; mkdir -p "$H"
snap(){ (cd "$H" && { find . | sort; find -L .claude/skills 2>/dev/null | wc -l; }); }
HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null
[ -L "$H/.claude/skills/context-diet" ] || fail "alias claude did not resolve to .claude/skills"
if [ -e "$H/.agents" ]; then fail "alias claude leaked into shared .agents"; fi
A=$(snap)
HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null
[ "$A" = "$(snap)" ] || fail "double-run drift"
ok "idempotent double-run (alias claude -> claude-code, zero drift)"
H="$T/h5"; P="$T/p5"; mkdir -p "$H" "$P"
(cd "$P" && HOME="$H" bash "$I" --agents opencode,claude-code --skills context-diet --project >/dev/null)
if [ ! -e "$P/.opencode/skills/context-diet" ] || [ ! -e "$P/.claude/skills/context-diet" ]; then fail "--project dirs missing"; fi
if [ -e "$H/.config/opencode" ] || [ -e "$H/.claude" ]; then fail "--project touched HOME"; fi
ok "--project scope writes cwd, HOME untouched"
H="$T/h6"; mkdir -p "$H"
(cd "$T" && env HOME="$H" PATH="/usr/bin:/bin" bash "$I" --global >/dev/null)
if [ ! -e "$H/.agents/skills" ] || [ ! -e "$H/.config/opencode/skills" ] || [ ! -e "$H/.claude/skills" ]; then fail "full-set fallback incomplete"; fi
ok "no agents detected -> full-set fallback"
H="$T/h7"; mkdir -p "$H/.claude/skills/context-diet"
echo kept > "$H/.claude/skills/context-diet/user.txt"
rc=0; HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >/dev/null 2>"$T/e7" || rc=$?
[ "$rc" = 2 ] || fail "copy mode accepted unmanaged dir (exit $rc, want 2)"
grep -q "refusing to replace unmanaged" "$T/e7" || fail "unmanaged refusal message missing"
[ -f "$H/.claude/skills/context-diet/user.txt" ] || fail "unmanaged dir content deleted"
ok "copy mode refuses unmanaged dirs (exit 2, content preserved)"
H="$T/h8"; mkdir -p "$H"
HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >/dev/null
HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >/dev/null || fail "re-copy of an intact copy refused"
echo edited > "$H/.claude/skills/context-diet/local.txt"
rc=0; HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >"$T/o8" 2>&1 || rc=$?
if [ "$rc" != 2 ] || ! grep -q DRIFTED "$T/o8"; then fail "locally modified copy not reported as DRIFTED with exit 2 (exit $rc)"; fi
[ -f "$H/.claude/skills/context-diet/local.txt" ] || fail "local change overwritten without --force"
rc=0; HOME="$H" bash "$I" doctor --agents claude --skills context-diet --global >/dev/null 2>&1 || rc=$?
[ "$rc" = 1 ] || fail "doctor did not flag the modified copy (exit $rc)"
HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy --force >/dev/null || fail "--force refused"
if [ -e "$H/.claude/skills/context-diet/local.txt" ] || [ ! -f "$H/.claude/skills/context-diet/SKILL.md" ]; then fail "--force did not restore the copy"; fi
ok "copy mode: intact copies are refreshed, modified ones kept (exit 2) until --force"
H="$T/h8b"; mkdir -p "$H/.claude/skills"
cp -r "$ROOT/skills/context-diet" "$H/.claude/skills/context-diet"; touch "$H/.claude/skills/context-diet/.agent-workshop-installed"
cp -r "$ROOT/skills/quality-gates" "$H/.claude/skills/quality-gates"; touch "$H/.claude/skills/quality-gates/.agent-workshop-installed"
echo edited >> "$H/.claude/skills/quality-gates/SKILL.md"
rc=0; HOME="$H" bash "$I" --agents claude --skills context-diet,quality-gates --global --copy >/dev/null 2>&1 || rc=$?
[ "$rc" = 2 ] || fail "upgrade from marker-based copies: exit $rc, want 2 (one modified)"
if [ -e "$H/.claude/skills/context-diet/.agent-workshop-installed" ]; then fail "intact copy of the 0.2 installer not taken over"; fi
grep -q edited "$H/.claude/skills/quality-gates/SKILL.md" || fail "modified copy of the 0.2 installer overwritten"
ok "copies made by the 0.2 installer: taken over when intact, kept when modified"
H="$T/h10"; mkdir -p "$H/.claude/skills/context-diet"
echo kept > "$H/.claude/skills/context-diet/user.txt"
rc=0; HOME="$H" bash "$I" --agents claude --skills quality-gates,context-diet --global >/dev/null 2>"$T/e10" || rc=$?
[ "$rc" = 2 ] || fail "symlink mode accepted unmanaged dir (exit $rc, want 2)"
[ -f "$H/.claude/skills/context-diet/user.txt" ] || fail "symlink mode deleted unmanaged content"
if [ -e "$H/.claude/skills/context-diet/context-diet" ]; then fail "symlink mode nested a link inside an unmanaged dir"; fi
if [ -e "$H/.claude/skills/quality-gates" ]; then fail "refusal left a partial install behind"; fi
ok "symlink mode refuses unmanaged dirs before touching anything (exit 2)"
H="$T/h11"; mkdir -p "$H"
HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >/dev/null
HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null
[ -L "$H/.claude/skills/context-diet" ] || fail "copy -> symlink did not replace the managed copy with a link"
HOME="$H" bash "$I" --agents claude --skills context-diet --global --copy >/dev/null || fail "symlink -> copy refused its own link"
if [ -L "$H/.claude/skills/context-diet" ] || ! grep -q "^context-diet	copy	" "$H/.claude/skills/.agent-workshop-manifest.tsv"; then fail "symlink -> copy did not produce a tracked copy"; fi
ok "mode switches replace our own link or tracked copy, both directions"
H="$T/h12"; mkdir -p "$H/.claude/skills" "$T/foreign/context-diet"
ln -s "$T/foreign/context-diet" "$H/.claude/skills/context-diet"
rc=0; HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null 2>&1 || rc=$?
[ "$rc" = 2 ] || fail "foreign symlink replaced (exit $rc, want 2)"
[ "$(readlink "$H/.claude/skills/context-diet")" = "$T/foreign/context-diet" ] || fail "foreign symlink was modified"
H="$T/h12b"; mkdir -p "$H/.claude/skills" "$T/other/skills/context-diet"
ln -s "$T/other/skills/context-diet" "$H/.claude/skills/context-diet"
rc=0; HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null 2>&1 || rc=$?
[ "$rc" = 2 ] || fail "link into another tool's skills/ dir replaced (exit $rc, want 2)"
ln -s "$T/gone/skills/quality-gates" "$H/.claude/skills/quality-gates"
HOME="$H" bash "$I" --agents claude --skills quality-gates --global >/dev/null 2>&1 || fail "dangling link from a moved clone not repaired"
[ "$(readlink "$H/.claude/skills/quality-gates")" = "$ROOT/skills/quality-gates" ] || fail "dangling link not repointed"
ok "foreign symlinks are refused (exit 2); a dangling link from a moved clone is repaired"
H="$T/h13"; mkdir -p "$H"
for bad in ../docs "a/b" ""; do
  if HOME="$H" bash "$I" --agents claude --skills "$bad" --global >/dev/null 2>&1; then fail "invalid --skills value accepted: '$bad'"; fi
done
if [ -e "$H/.claude/docs" ]; then fail "path traversal escaped the skills dir"; fi
rc=0; HOME="$H" bash "$I" --agents >/dev/null 2>"$T/e13" || rc=$?
if [ "$rc" = 0 ] || ! grep -q "needs a value" "$T/e13"; then fail "--agents without value lacks a clear error"; fi
ok "invalid or missing option values are rejected with a clear error"
H="$T/h14"; mkdir -p "$H/.claude/skills/mine"; echo kept > "$H/.claude/skills/mine/SKILL.md"
HOME="$H" bash "$I" --agents claude --skills context-diet --global >/dev/null
HOME="$H" bash "$I" --agents claude --skills quality-gates --global --copy >/dev/null
mkdir -p "$H/.claude/skills/shell-rtk"; echo kept > "$H/.claude/skills/shell-rtk/SKILL.md"
HOME="$H" bash "$I" --agents claude --global --uninstall >/dev/null 2>&1 || fail "uninstall exited non-zero"
if [ -e "$H/.claude/skills/context-diet" ] || [ -e "$H/.claude/skills/quality-gates" ]; then fail "uninstall left managed skills behind"; fi
if [ ! -f "$H/.claude/skills/mine/SKILL.md" ] || [ ! -f "$H/.claude/skills/shell-rtk/SKILL.md" ]; then fail "uninstall removed unmanaged content"; fi
if [ -e "$H/.claude/skills/.agent-workshop-manifest.tsv" ]; then fail "uninstall left its manifest behind"; fi
ok "uninstall removes only our links and tracked copies"
H="$T/h15"; mkdir -p "$H"
listed(){ find "$H/.claude/skills" -mindepth 1 -maxdepth 1 ! -name '.*' -exec basename {} \; | sort | tr '\n' ' '; }
expect_profile(){ rm -rf "$H/.claude"; HOME="$H" bash "$I" --agents claude --global --profile "$1" >/dev/null || fail "--profile $1 exited non-zero"
  [ "$(listed)" = "$2" ] || fail "--profile $1 installed '$(listed)', want '$2'"; }
expect_profile micro "context-diet env-detect "
expect_profile lean "agent-onboard context-diet env-detect "
expect_profile daily+linux "agent-onboard context-diet env-detect env-linux memory-system shell-rtk "
expect_profile power+windows-wsl "agent-onboard context-diet env-detect env-windows env-wsl mcp-essentials memory-system shell-rtk "
expect_profile station+mac "agent-onboard context-diet env-detect env-macos local-models mcp-essentials memory-system shell-rtk "
expect_profile airgapped+power+linux "agent-onboard context-diet env-detect env-linux local-models memory-system shell-rtk "
expect_profile airgapped+power "agent-onboard context-diet env-detect memory-system shell-rtk "
expect_profile airgapped+micro+mac "context-diet env-detect env-macos local-models "
expect_profile airgapped+station "agent-onboard context-diet env-detect local-models memory-system shell-rtk "
for bad in bogus linux daily+bogus micro+lean ""; do
  if HOME="$H" bash "$I" --agents claude --global --profile "$bad" >/dev/null 2>&1; then fail "invalid --profile accepted: '$bad'"; fi
done
if HOME="$H" bash "$I" --agents claude --global --profile micro --skills context-diet >/dev/null 2>&1; then fail "--profile together with --skills accepted"; fi
ok "--profile installs exactly the documented set for each level, platform and airgapped"
H="$T/h9"; mkdir -p "$H"
HOME="$H" bash "$I" --agents claude --skills agent-onboard,env-detect --global --copy >/dev/null
S="$H/.claude/skills/agent-onboard"
for f in references/compatibility.md references/profiles.md references/catalog.md templates/AGENTS.md; do
  [ -f "$S/$f" ] || fail "installed agent-onboard lacks $f"
done
(cd "$S" && bash ../env-detect/scripts/detect-env.sh | grep -q '^OS=') || fail "probe not runnable from installed agent-onboard"
ok "installed agent-onboard is self-contained (references, templates, sibling probe)"
W="$T/nosub"; mkdir -p "$W/scripts" "$T/h16"; cp "$ROOT/scripts/install.sh" "$W/scripts/"; cp "$ROOT/installer.conf" "$W/"
rc=0; HOME="$T/h16" bash "$W/scripts/install.sh" --global >/dev/null 2>"$T/e16" || rc=$?
if [ "$rc" != 1 ] || ! grep -q "git submodule update --init" "$T/e16"; then fail "missing installer submodule not reported (exit $rc)"; fi
ok "a checkout without the installer submodule says how to fetch it"
OUT=$(bash "$ROOT/scripts/detect-env.sh")
for f in HAS_OPENCODE HAS_CLAUDE_CODE HAS_CODEX HAS_PI HAS_CURSOR HAS_AIDER; do
  echo "$OUT" | grep -q "^$f=[01]" || fail "detect-env missing $f"
done
ok "detect-env emits all six HAS_* agent flags"
echo "test-install: all checks passed"
