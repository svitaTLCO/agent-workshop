#!/usr/bin/env bash
# agent-workshop installer: a thin wrapper around the shared skills-installer (tools/installer, a git
# submodule), configured by installer.conf at the repository root. No Node or network needed once cloned.
# Usage: install.sh [install|uninstall|doctor] [--project|--global] [--copy|--symlink] [--force] [--dry-run]
#                   [--agents a[,b]] [--skills s[,t]|all | --profile [airgapped+]<level>[+<platform>]]
# Full option list, exit codes and ownership rules: tools/installer/README.md
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
I="$ROOT/tools/installer/install.sh"
if [ ! -f "$I" ]; then
  # Cloned without --recurse-submodules: fetch the installer once.
  if ! git -C "$ROOT" submodule update --init tools/installer >&2 || [ ! -f "$I" ]; then
    echo "installer missing: run 'git submodule update --init' in $ROOT (needs network access)" >&2
    exit 1
  fi
fi
exec bash "$I" --repo "$ROOT" "$@"
