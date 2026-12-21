#!/usr/bin/env bash
# Idempotent per-agent installer: symlink (default) or copy skills into agent discovery paths.
# Usage: install.sh [--project|--global] [--copy] [--uninstall] [--agents a[,b]] [--skills s[,t]|all]
# Agents: opencode, claude-code (alias: claude), codex, pi, cursor, aider. Omit --agents to auto-detect.
# Ownership: a target is ours when it is a symlink ending in skills/<name> or a directory holding the
# marker file. Anything else is refused (exit 2) before any target is touched.
# Adapter table mirrored in skills/agent-onboard/references/compatibility.md.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ALL_AGENTS="opencode claude-code codex pi cursor aider"
SCOPE=global MODE=symlink ACTION=install AGENTS="" SKILLS=all
need(){ if [ $# -lt 2 ] || [ -z "$2" ]; then echo "option $1 needs a value" >&2; exit 1; fi; }
while [ $# -gt 0 ]; do case "$1" in
  --project) SCOPE=project;; --global) SCOPE=global;;
  --copy) MODE=copy;; --uninstall) ACTION=uninstall;;
  --agents) need "$@"; AGENTS=${2//,/ }; shift;;
  --skills) need "$@"; SKILLS=${2//,/ }; shift;;
  *) echo "unknown option: $1" >&2; exit 1;; esac; shift; done
A=""
for a in $AGENTS; do
  if [ "$a" = claude ]; then a=claude-code; fi
  case $a in opencode|claude-code|codex|pi|cursor|aider) A="$A $a";; *) echo "unknown agent: $a (valid: ${ALL_AGENTS// /, })" >&2; exit 1;; esac
done
AGENTS=${A# }
probe(){ if command -v "$1" >/dev/null 2>&1; then return 0; fi; [ -n "${2:-}" ] && [ -e "$HOME/$2" ]; }
if [ -z "$AGENTS" ]; then
  if probe opencode .config/opencode; then AGENTS=opencode; fi
  if probe claude .claude; then AGENTS="$AGENTS claude-code"; fi
  if probe codex .codex; then AGENTS="$AGENTS codex"; fi
  if probe pi .pi; then AGENTS="$AGENTS pi"; fi
  if probe cursor .cursor; then AGENTS="$AGENTS cursor"; fi
  if probe aider .aider.conf.yml; then AGENTS="$AGENTS aider"; fi
  if [ -z "$AGENTS" ]; then AGENTS="$ALL_AGENTS"; fi
fi
KNOWN=$(cd "$ROOT/skills" && for d in */; do if [ -f "${d}SKILL.md" ]; then printf '%s ' "${d%/}"; fi; done)
if [ "$SKILLS" = all ]; then SKILLS=$KNOWN
else
  for s in $SKILLS; do
    case " $KNOWN " in *" $s "*) ;; *) echo "unknown skill: $s (valid: $KNOWN)" >&2; exit 1;; esac
  done
fi
case $SCOPE in global) P=$HOME;; project) P=$PWD;; esac
base_for(){ case "$1/$SCOPE" in
  opencode/global) echo "$HOME/.config/opencode/skills";;
  opencode/project) echo "$PWD/.opencode/skills";;
  claude-code/*) echo "$P/.claude/skills";;
  *) echo "$P/.agents/skills";;
esac; }
M=.agent-workshop-installed
BASES=$(for a in $AGENTS; do base_for "$a"; done | sort -u)
# state <path> <skill> -> absent | ours | foreign
state(){
  if [ -L "$1" ]; then
    case "$(readlink "$1")" in */skills/"$2") echo ours;; *) echo foreign;; esac
  elif [ -d "$1" ] && [ -e "$1/$M" ]; then echo ours
  elif [ -e "$1" ]; then echo foreign
  else echo absent; fi
}
remove_ours(){ if [ -L "$1" ]; then rm -f "$1"; else rm -rf "${1:?}"; fi; }
n=0; c=0
if [ "$ACTION" = uninstall ]; then
  while IFS= read -r b; do
    c=$((c+1))
    for s in $SKILLS; do
      case "$(state "$b/$s" "$s")" in
        ours) remove_ours "$b/$s"; n=$((n+1)); echo "removed $b/$s";;
        foreign) echo "kept unmanaged $b/$s" >&2;;
      esac
    done
  done <<EOF
$BASES
EOF
  echo "uninstalled $n skill(s) from $c path(s) for agents: $AGENTS"
  exit 0
fi
while IFS= read -r b; do
  for s in $SKILLS; do
    if [ "$(state "$b/$s" "$s")" = foreign ]; then
      echo "refusing to replace unmanaged $b/$s; move it aside or remove it explicitly first" >&2
      exit 2
    fi
  done
done <<EOF
$BASES
EOF
while IFS= read -r b; do
  mkdir -p "$b"; c=$((c+1))
  for s in $SKILLS; do
    if [ "$(state "$b/$s" "$s")" = ours ]; then remove_ours "$b/$s"; fi
    if [ "$MODE" = copy ]; then cp -r "$ROOT/skills/$s" "$b/$s"; touch "$b/$s/$M"
    else ln -s "$ROOT/skills/$s" "$b/$s"; fi
    n=$((n+1)); echo "-> [$SCOPE/$MODE] $b/$s"
  done
done <<EOF
$BASES
EOF
echo "installed $n skill(s) into $c path(s) for agents: $AGENTS. In any agent say: init my agent"
