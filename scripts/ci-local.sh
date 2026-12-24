#!/usr/bin/env bash
# Local release gate: runs every check of this repo on the developer's machine.
# There is no hosted CI; run this before every push. Exits non-zero on the first failure.
# Needs: bash, python3 with PyYAML, node/npx, and docker (or native shellcheck + pwsh).
# Run it from WSL to also exercise Windows PowerShell 5.1 on the host.
set -euo pipefail
cd "$(dirname "$0")/.."
step(){ printf '\n== %s\n' "$1"; }
SH_FILES="$(echo scripts/*.sh skills/*/scripts/*.sh)"
SHELLCHECK_IMAGE=koalaman/shellcheck:v0.10.0
PWSH_IMAGE=mcr.microsoft.com/powershell:lts-alpine-3.20

if [ ! -f tools/installer/install.sh ]; then
  echo "FAIL: installer submodule missing (git submodule update --init)" >&2; exit 1
fi

step "structure and profiles"
python3 scripts/validate-skills.py | tail -1
python3 scripts/check-profiles.py
python3 scripts/gen-catalog.py --check

step "eval rescoring is deterministic"
if python3 -c 'import yaml' 2>/dev/null; then
  for d in eval/runs/*/; do python3 eval/run.py score --id "$(basename "$d")" >/dev/null; done
  git diff --quiet -- eval/runs || { echo "FAIL: rescoring changed committed summaries" >&2; git diff --stat -- eval/runs >&2; exit 1; }
  echo "rescored $(find eval/runs -name summary.md | wc -l) runs: no drift"
else
  echo "FAIL: PyYAML missing (pip install pyyaml)" >&2; exit 1
fi

step "internal identifiers"
bash scripts/check-no-internal.sh

step "package checker regression"
python3 scripts/test-manifest.py

step "server drift checker regression"
bash scripts/test-drift-check.sh

step "worktree inspection regression"
bash scripts/test-inspect-worktree.sh

step "A/B measurement regression"
python3 scripts/test-ab.py

step "MCP package snapshot regression"
python3 scripts/test-mcp-snapshot.py

step "history scan regression"
python3 scripts/test-scan-history.py

step "page capture and comparison regression (Node 22.2+ and an installed Chrome, Edge or Chromium)"
node scripts/test-visual-check.mjs

step "installer regression (bash)"
bash scripts/test-install.sh | tail -1

step "consumer discovery (npx skills)"
sh scripts/test-skill-discovery.sh | tail -1

step "shellcheck"
if command -v shellcheck >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  shellcheck $SH_FILES
elif command -v docker >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  docker run --rm -v "$PWD":/mnt:ro -w /mnt "$SHELLCHECK_IMAGE" $SH_FILES
else
  echo "FAIL: need shellcheck or docker" >&2; exit 1
fi
echo "shellcheck: clean"

step "installer regression (PowerShell)"
if command -v pwsh >/dev/null 2>&1; then
  pwsh -NoProfile -File scripts/test-install.ps1 | tail -1
elif command -v docker >/dev/null 2>&1; then
  docker run --rm -v "$PWD":/mnt:ro -w /mnt "$PWSH_IMAGE" pwsh -NoProfile -File scripts/test-install.ps1 | tail -1
else
  echo "FAIL: need pwsh or docker" >&2; exit 1
fi

step "installer regression (Windows PowerShell 5.1 via WSL interop)"
if command -v powershell.exe >/dev/null 2>&1 && command -v wslpath >/dev/null 2>&1; then
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/scripts/test-install.ps1")" | tr -d '\r' | tail -1
else
  echo "NOT VERIFIED: no Windows host reachable (run this gate from WSL to cover Windows PowerShell 5.1)"
fi

printf '\nci-local: all checks passed\n'
