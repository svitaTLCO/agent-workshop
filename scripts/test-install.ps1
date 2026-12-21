#Requires -Version 5.1
# Quality gate for scripts/install.ps1: throwaway project dirs asserting the same ownership
# contract as scripts/test-install.sh — refuse unmanaged targets (exit 2), replace marked ones.
$ErrorActionPreference = 'Stop'
$script:installer = Join-Path $PSScriptRoot 'install.ps1'
$cand = Get-Command powershell.exe -ErrorAction SilentlyContinue
if (-not $cand) { $cand = Get-Command pwsh }
$script:exe = $cand.Source
$script:tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('test-install-ps1-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $script:tempRoot | Out-Null
function Fail([string]$m) { Write-Host "FAIL: $m"; exit 1 }
function New-Scratch([string]$name) {
  $d = Join-Path $script:tempRoot $name
  New-Item -ItemType Directory -Path $d | Out-Null
  return $d
}
function Invoke-Installer([string[]]$arglist, [string]$cwd) {
  $run = Start-Process -FilePath $script:exe -WorkingDirectory $cwd -Wait -PassThru -NoNewWindow `
    -RedirectStandardOutput (Join-Path $script:tempRoot 'stdout.log') `
    -RedirectStandardError (Join-Path $script:tempRoot 'stderr.log') `
    -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $script:installer) + $arglist)
  return $run.ExitCode
}
function TreeCount([string]$d) {
  (Get-ChildItem -LiteralPath $d -Force -Recurse -ErrorAction SilentlyContinue | Measure-Object).Count
}
try {
  $p1 = New-Scratch 'c1-unmanaged'
  $t1 = Join-Path $p1 '.opencode/skills/context-diet'
  New-Item -ItemType Directory -Path $t1 | Out-Null
  Set-Content -LiteralPath (Join-Path $t1 'user.txt') -Value 'keep'
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet','-Project') $p1
  if ($rc -ne 2) { Fail "case1: expected refusal exit 2, got $rc" }
  if (-not (Test-Path -LiteralPath (Join-Path $t1 'user.txt'))) { Fail 'case1: user.txt deleted' }
  if (-not (Select-String -LiteralPath (Join-Path $script:tempRoot 'stderr.log') -Pattern 'refusing to replace unmanaged' -Quiet)) { Fail 'case1: refusal message missing' }
  Write-Output 'ok: refuses unmanaged target (exit 2, content preserved)'

  $p2 = New-Scratch 'c2-managed'
  $t2 = Join-Path $p2 '.opencode/skills/context-diet'
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet','-Project') $p2
  if ($rc -ne 0) { Fail "case2: install exit $rc" }
  if (-not (Test-Path -LiteralPath (Join-Path $p2 '.opencode/skills/.agent-workshop-manifest.tsv'))) { Fail 'case2: manifest missing' }
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet','-Project') $p2
  if ($rc -ne 0) { Fail "case2: re-copy of an intact copy exit $rc" }
  Set-Content -LiteralPath (Join-Path $t2 'local.txt') -Value 'edited'
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet','-Project') $p2
  if ($rc -ne 2) { Fail "case2: modified copy: exit $rc, want 2" }
  if (-not (Test-Path -LiteralPath (Join-Path $t2 'local.txt'))) { Fail 'case2: local change overwritten without -Force' }
  $rc = Invoke-Installer @('doctor','-Agents','opencode','-Skills','context-diet','-Project') $p2
  if ($rc -ne 1) { Fail "case2: doctor did not flag the modified copy (exit $rc)" }
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet','-Project','-Force') $p2
  if ($rc -ne 0) { Fail "case2: -Force exit $rc" }
  if (Test-Path -LiteralPath (Join-Path $t2 'local.txt')) { Fail 'case2: -Force did not restore the copy' }
  if (-not (Test-Path -LiteralPath (Join-Path $t2 'SKILL.md'))) { Fail 'case2: SKILL.md missing after -Force' }
  Write-Output 'ok: intact copies are refreshed, modified ones kept (exit 2) until -Force'

  $p2b = New-Scratch 'c2b-legacy'
  $b2 = Join-Path $p2b '.opencode/skills'
  New-Item -ItemType Directory -Path $b2 | Out-Null
  $skillsSrc = Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
  foreach ($s in 'context-diet','quality-gates') {
    Copy-Item -LiteralPath (Join-Path $skillsSrc $s) -Destination (Join-Path $b2 $s) -Recurse
    Set-Content -LiteralPath (Join-Path $b2 "$s/.agent-workshop-installed") -Value 'agent-workshop'
  }
  Add-Content -LiteralPath (Join-Path $b2 'quality-gates/SKILL.md') -Value 'edited'
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet,quality-gates','-Project') $p2b
  if ($rc -ne 2) { Fail "case2b: upgrade from marker-based copies: exit $rc, want 2" }
  if (Test-Path -LiteralPath (Join-Path $b2 'context-diet/.agent-workshop-installed')) { Fail 'case2b: intact 0.2 copy not taken over' }
  if (-not (Select-String -LiteralPath (Join-Path $b2 'quality-gates/SKILL.md') -Pattern 'edited' -Quiet)) { Fail 'case2b: modified 0.2 copy overwritten' }
  Write-Output 'ok: copies made by the 0.2 installer: taken over when intact, kept when modified'

  $p3 = New-Scratch 'c3-invalid'
  $before = TreeCount $p3
  $rcA = Invoke-Installer @('-Agents','bogus','-Skills','context-diet','-Project') $p3
  if ($rcA -eq 0) { Fail 'case3: invalid agent accepted' }
  if ((TreeCount $p3) -ne $before) { Fail 'case3: invalid agent created output' }
  $rcB = Invoke-Installer @('-Agents','opencode','-Skills','nosuch-skill','-Project') $p3
  if ($rcB -eq 0) { Fail 'case3: invalid skill accepted' }
  if ((TreeCount $p3) -ne $before) { Fail 'case3: invalid skill created output' }
  Write-Output 'ok: invalid agent/skill rejected (non-zero, no output)'

  $p4 = New-Scratch 'c4-lists'
  $rc = Invoke-Installer @('-Agents','opencode,codex','-Skills','context-diet,quality-gates','-Project') $p4
  if ($rc -ne 0) { Fail "case4: comma-separated lists rejected (exit $rc)" }
  foreach ($d in '.opencode/skills/context-diet','.opencode/skills/quality-gates','.agents/skills/context-diet','.agents/skills/quality-gates') {
    if (-not (Test-Path -LiteralPath (Join-Path $p4 (Join-Path $d 'SKILL.md')))) { Fail "case4: $d not installed" }
  }
  Write-Output 'ok: comma-separated -Agents/-Skills work through -File'

  $p5 = New-Scratch 'c5-preflight'
  $t5 = Join-Path $p5 '.opencode/skills/quality-gates'
  New-Item -ItemType Directory -Path $t5 | Out-Null
  Set-Content -LiteralPath (Join-Path $t5 'user.txt') -Value 'keep'
  $rc = Invoke-Installer @('-Agents','opencode','-Skills','context-diet,quality-gates','-Project') $p5
  if ($rc -ne 2) { Fail "case5: expected refusal exit 2, got $rc" }
  if (Test-Path -LiteralPath (Join-Path $p5 '.opencode/skills/context-diet')) { Fail 'case5: refusal left a partial install behind' }
  Write-Output 'ok: refusal happens before any target is touched'

  $p7 = New-Scratch 'c7-profile'
  $rc = Invoke-Installer @('-Agents','opencode','-Profile','airgapped+power+windows-wsl','-Project') $p7
  if ($rc -ne 0) { Fail "case7: -Profile exit $rc" }
  $got = (Get-ChildItem (Join-Path $p7 '.opencode/skills') -Directory | Select-Object -ExpandProperty Name | Sort-Object) -join ' '
  $want = 'agent-onboard context-diet env-detect env-windows env-wsl local-models memory-system shell-rtk'
  if ($got -ne $want) { Fail "case7: -Profile installed '$got', want '$want'" }
  foreach ($bad in 'bogus','linux','micro+lean') {
    if ((Invoke-Installer @('-Agents','opencode','-Profile',$bad,'-Project') $p7) -eq 0) { Fail "case7: invalid profile accepted: $bad" }
  }
  Write-Output 'ok: -Profile installs exactly the documented set'

  $rc = Invoke-Installer @('-Agents','opencode,codex','-Project','-Uninstall') $p4
  if ($rc -ne 0) { Fail "case6: uninstall exit $rc" }
  if (Test-Path -LiteralPath (Join-Path $p4 '.opencode/skills/context-diet')) { Fail 'case6: managed skill survived uninstall' }
  $rc = Invoke-Installer @('-Agents','opencode','-Project','-Uninstall') $p5
  if (-not (Test-Path -LiteralPath (Join-Path $t5 'user.txt'))) { Fail 'case6: uninstall removed unmanaged content' }
  Write-Output 'ok: uninstall removes only tracked copies'
}
finally {
  Remove-Item -LiteralPath $script:tempRoot -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Output 'test-install-ps1: all checks passed'
