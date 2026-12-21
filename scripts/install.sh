#!/usr/bin/env bash
# Idempotent per-agent installer: symlink (default) or copy skills into agent discovery paths.
# Usage: install.sh [--project|--global] [--copy] [--uninstall] [--agents a[,b]] [--skills s[,t]|all | --profile P]
# Profile: [airgapped+]<level>[+<platform>], e.g. daily+linux; sets come from scripts/profiles.tsv,
# generated from skills/agent-onboard/references/profiles.md.
# Agents: opencode, claude-code (alias: claude), codex, pi, cursor, aider. Omit --agents to auto-detect.
# Ownership: a target is ours when it is a symlink to this clone's skills/<name> (or a dangling link
# ending in skills/<name>, left by a moved clone) or a directory holding the marker file. Anything else is refused (exit 2) before any target is touched.
# Adapter table mirrored in skills/agent-onboard/references/compatibility.md.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ALL_AGENTS="opencode claude-code codex pi cursor aider"
SCOPE=global MODE=symlink ACTION=install AGENTS="" SKILLS=all PROFILE="" SKILLS_SET=0
need(){ if [ $# -lt 2 ] || [ -z "$2" ]; then echo "option $1 needs a value" >&2; exit 1; fi; }
while [ $# -gt 0 ]; do case "$1" in
  --project) SCOPE=project;; --global) SCOPE=global;;
  --copy) MODE=copy;; --uninstall) ACTION=uninstall;;
  --agents) need "$@"; AGENTS=${2//,/ }; shift;;
  --skills) need "$@"; SKILLS=${2//,/ }; SKILLS_SET=1; shift;;
  --profile) need "$@"; PROFILE=$2; shift;;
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
if [ -n "$PROFILE" ]; then
  if [ "$SKILLS_SET" = 1 ]; then echo "--profile and --skills are mutually exclusive" >&2; exit 1; fi
  DATA="$ROOT/scripts/profiles.tsv"
  profile_row(){ awk -F'\t' -v k="$1" -v n="$2" '$1==k && $2==n {print $3; f=1} END {exit !f}' "$DATA"; }
  profile_names(){ awk -F'\t' -v k="$1" '$1==k {printf "%s ", $2}' "$DATA"; }
  LEVEL_SET="" PLATFORM_SET="" AIRGAPPED=0 NLEVEL=0 NPLATFORM=0
  for tok in ${PROFILE//+/ }; do
    if [ "$tok" = airgapped ]; then AIRGAPPED=1
    elif row=$(profile_row level "$tok"); then LEVEL_SET=$row; NLEVEL=$((NLEVEL+1))
    elif row=$(profile_row platform "$tok"); then PLATFORM_SET=$row; NPLATFORM=$((NPLATFORM+1))
    else echo "unknown profile part: $tok (levels: $(profile_names level); platforms: $(profile_names platform); modifier: airgapped)" >&2; exit 1; fi
  done
  if [ "$NLEVEL" != 1 ] || [ "$NPLATFORM" -gt 1 ]; then
    echo "profile needs exactly one level and at most one platform: [airgapped+]<level>[+<platform>]" >&2; exit 1
  fi
  SKILLS="$LEVEL_SET $PLATFORM_SET"
  if [ "$AIRGAPPED" = 1 ]; then
    # profiles.md: drop mcp-essentials; force local-models where offered, i.e. when a platform is named.
    S=""; for s in $SKILLS; do if [ "$s" != mcp-essentials ]; then S="$S $s"; fi; done
    SKILLS=$S
    case " $SKILLS " in *" local-models "*) ;; *) if [ "$NPLATFORM" = 1 ]; then SKILLS="$SKILLS local-models"; fi;; esac
  fi
fi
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
    # Ours: a link to this clone, or a dangling link left by a clone that has moved.
    case "$(readlink "$1")" in
      "$ROOT/skills/$2") echo ours;;
      */skills/"$2") if [ -e "$1" ]; then echo foreign; else echo ours; fi;;
      *) echo foreign;;
    esac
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
