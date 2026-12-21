#Requires -Version 5.1
# agent-workshop installer for Windows: a thin wrapper around the shared skills-installer
# (tools/installer, a git submodule), configured by installer.conf at the repository root.
# Usage: powershell -ExecutionPolicy Bypass -File scripts/install.ps1 [install|uninstall|doctor]
#          [-Agents a[,b]] [-Skills s[,t] | -Profile P] [-Project] [-Force] [-DryRun] [-Uninstall]
# Full option list, exit codes and ownership rules: tools/installer/README.md
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$installer = Join-Path $root 'tools/installer/install.ps1'
if (-not (Test-Path -LiteralPath $installer)) {
  # Cloned without --recurse-submodules: fetch the installer once.
  & git -C $root submodule update --init tools/installer
  if (-not (Test-Path -LiteralPath $installer)) {
    Write-Host "installer missing: run 'git submodule update --init' in $root (needs network access)"
    exit 1
  }
}
& $installer -Repo $root @args
exit $LASTEXITCODE
