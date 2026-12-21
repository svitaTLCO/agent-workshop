#Requires -Version 5.1
# Per-agent installer, copy mode only (symlinks need dev mode/admin). Idempotent; refuses unmanaged targets (exit 2).
# Usage: powershell -ExecutionPolicy Bypass -File scripts/install.ps1 [-Agents a[,b]] [-Skills s[,t] | -Profile P] [-Project] [-Uninstall]
# Profile: [airgapped+]<level>[+<platform>], e.g. daily+windows-native; sets come from scripts/profiles.tsv.
# A target is ours when it holds the marker file; anything else is refused (exit 2) before any target is touched.
# Agents: opencode, claude-code (alias: claude), codex, pi, cursor, aider. Omit -Agents to auto-detect.
# Adapter table mirrored in skills/agent-onboard/references/compatibility.md. Quality gate: scripts/test-install.ps1 (run by scripts/ci-local.sh).
param([string[]]$Agents = @(), [string[]]$Skills = @(), [string]$Profile = '', [switch]$Project, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
# With -File a list like a,b arrives as one string: split it here.
$Agents = @($Agents | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Skills = @($Skills | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$root = Split-Path $PSScriptRoot -Parent
$skillroot = Join-Path $root 'skills'
$all = @('opencode','claude-code','codex','pi','cursor','aider')
function Test-AgentPresent($bin, $dir) {
  [bool](Get-Command $bin -ErrorAction SilentlyContinue) -or ($dir -ne '' -and (Test-Path (Join-Path $HOME $dir)))
}
$agents = foreach ($a in $Agents) {
  if ($a -eq 'claude') { $a = 'claude-code' }
  if ($all -notcontains $a) { throw "unknown agent: $a (valid: $($all -join ', '))" }
  $a
}
if (-not $agents) {
  $pairs = @(
    @('opencode', '.config/opencode'), @('claude-code', '.claude'), @('codex', '.codex'),
    @('pi', '.pi'), @('cursor', '.cursor'), @('aider', '.aider.conf.yml'))
  $agents = foreach ($p in $pairs) { if (Test-AgentPresent $p[0] $p[1]) { $p[0] } }
}
if (-not $agents) { $agents = $all }
$known = Get-ChildItem $skillroot -Directory | Select-Object -ExpandProperty Name
if ($Profile) {
  if ($Skills) { throw '-Profile and -Skills are mutually exclusive' }
  $rows = Get-Content (Join-Path $PSScriptRoot 'profiles.tsv') | Where-Object { $_ -and -not $_.StartsWith('#') } | ForEach-Object { ,($_ -split "`t") }
  $levelSet = $null; $platformSet = @(); $airgapped = $false; $nLevel = 0; $nPlatform = 0
  foreach ($tok in ($Profile -split '\+')) {
    $lv = $rows | Where-Object { $_[0] -eq 'level' -and $_[1] -ceq $tok }
    $pf = $rows | Where-Object { $_[0] -eq 'platform' -and $_[1] -ceq $tok }
    if ($tok -ceq 'airgapped') { $airgapped = $true }
    elseif ($lv) { $levelSet = $lv[2] -split ' '; $nLevel++ }
    elseif ($pf) { $platformSet = $pf[2] -split ' '; $nPlatform++ }
    else { throw "unknown profile part: $tok (use [airgapped+]<level>[+<platform>]; see scripts/profiles.tsv)" }
  }
  if ($nLevel -ne 1 -or $nPlatform -gt 1) { throw 'profile needs exactly one level and at most one platform: [airgapped+]<level>[+<platform>]' }
  $skills = @($levelSet) + @($platformSet)
  if ($airgapped) {
    # profiles.md: drop mcp-essentials; force local-models where offered, i.e. when a platform is named.
    $skills = @($skills | Where-Object { $_ -ne 'mcp-essentials' })
    if ($nPlatform -eq 1 -and $skills -notcontains 'local-models') { $skills += 'local-models' }
  }
} elseif (-not $Skills) {
  $skills = $known
} else {
  $skills = foreach ($s in $Skills) {
    if ($known -notcontains $s) { throw "unknown skill: $s (valid: $($known -join ', '))" }
    $s
  }
}
$scope = if ($Project) { 'project' } else { 'global' }
$p = if ($Project) { (Get-Location).Path } else { $HOME }
function Get-SkillBase($agent) {
  switch ($agent) {
    'opencode'    { if ($Project) { Join-Path $p '.opencode/skills' } else { Join-Path $HOME '.config/opencode/skills' } }
    'claude-code' { if ($Project) { Join-Path $p '.claude/skills' } else { Join-Path $HOME '.claude/skills' } }
    default       { if ($Project) { Join-Path $p '.agents/skills' } else { Join-Path $HOME '.agents/skills' } }
  }
}
$found = @(foreach ($a in $agents) { Get-SkillBase $a }) | Sort-Object -Unique
$bases = @($found)
$marker = '.agent-workshop-installed'
$n = 0
function Test-Ours($dst) { Test-Path -LiteralPath (Join-Path $dst $marker) -PathType Leaf }
if ($Uninstall) {
  foreach ($base in $bases) {
    foreach ($s in $skills) {
      $dst = Join-Path $base $s
      if (-not (Test-Path -LiteralPath $dst)) { continue }
      if (Test-Ours $dst) { Remove-Item -LiteralPath $dst -Recurse -Force; $n++; Write-Output "removed $dst" }
      else { Write-Output "kept unmanaged $dst" }
    }
  }
  Write-Output "uninstalled $n skill(s) from $($bases.Count) path(s) for agents: $($agents -join ', ')"
  exit 0
}
foreach ($base in $bases) {
  foreach ($s in $skills) {
    $dst = Join-Path $base $s
    if ((Test-Path -LiteralPath $dst) -and -not (Test-Ours $dst)) {
      & { $ErrorActionPreference = 'Continue'; Write-Error "refusing to replace unmanaged $dst; move it aside or remove it explicitly first" }
      exit 2
    }
  }
}
foreach ($base in $bases) {
  New-Item -ItemType Directory -Force -Path $base | Out-Null
  foreach ($s in $skills) {
    $dst = Join-Path $base $s
    if (Test-Path -LiteralPath $dst) {
      Remove-Item -LiteralPath $dst -Recurse -Force
    }

    Copy-Item -LiteralPath (Join-Path $skillroot $s) -Destination $dst -Recurse
    Set-Content -LiteralPath (Join-Path $dst $marker) -Value 'agent-workshop'
    $n++
    Write-Output "-> [$scope/copy] $dst"
  }
}
Write-Output "installed $n copy(s) into $($bases.Count) path(s) for agents: $($agents -join ', '). In any agent say: init my agent"
