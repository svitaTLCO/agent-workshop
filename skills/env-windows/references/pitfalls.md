# Windows pitfalls reference — load when output looks wrong, files misbehave, ports collide, or disk fills up, and before patching files through a shell or deleting a folder that may hold junctions

## Encoding & shell I/O
- First lines of every agent pwsh session:
  ```powershell
  [Console]::OutputEncoding = [Text.Encoding]::UTF8
  $ProgressPreference = 'SilentlyContinue'    # removes the Invoke-RestMethod progress-bar stall
  ```
- cmd children inherit codepage: start generated `.bat`/`cmd /c` chains with `chcp 65001 >$null`.
- PowerShell `>` redirection can rewrite LF→CRLF depending on version/encoding; for byte-exact files use `Out-File -Encoding utf8NoBOM` (PS 7.2+) or `[IO.File]::WriteAllBytes`.
- Never emit UTF-8 **with BOM** into sources, `.gitignore`, lockfiles, or anything git/node parses.
- Windows PowerShell 5.1 (`powershell.exe`, all you have when `pwsh` is missing) reads BOM-less UTF-8 as ANSI and `Set-Content -Encoding UTF8` adds a BOM: read with `-Encoding UTF8`, write with `[IO.File]::WriteAllText($fullPath, $text)`.
- `ConvertTo-Json` keeps 2 levels by default; deeper objects become type-name strings. Always pass `-Depth 20`, back up the config, and re-read it after writing.
- Python opens text files in the ANSI codepage: set `PYTHONUTF8=1` (or pass `encoding='utf-8'`), and `newline=''` to keep line endings.

## Patching files through a shell
- Regexes and backslashes: write the patch script with the file-writing tool, not a heredoc or `-c` string. In a non-raw Python string `\b` becomes byte 0x08; the source still compiles and the regex silently stops matching. Afterwards check: `grep -rl $'\x08' src` must print nothing.
- Git Bash `sed -i` strips every CR from a CRLF file: use `sed -b -i`. Count CRs with `tr -cd '\r' < f | wc -c`; `grep -c $'\r'` reports 0.
- With `pipefail`, `producer | grep -q x` can exit 141 on a match, because `grep` closes the pipe early: use `grep x >/dev/null`.
- Multi-line or quoted commands for WSL: see "Calling WSL from Windows" in `../env-wsl/references/wsl-runbook.md`.

## Filesystem traps
- Case-insensitive FS: `Rename-Item foo Foo` fails — two-hop via a temp name.
- Long paths: admin registry `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem` → `LongPathsEnabled=1` (+ reboot), then `git config --global core.longpaths true`; without both, deep `node_modules` installs throw ENOENT.
- Reserved names (`CON`, `NUL`, `AUX`, `PRN`, `COM1-9`, `LPT1-9`) cannot be created normally — avoid them at creation time rather than fighting the trailing-dot workaround.
- Junctions are the admin-free link primitive (symlinks need Developer Mode/admin): `New-Item -ItemType Junction -Path C:\dev -Target D:\projects`.
- **Data loss:** `git worktree remove` follows a junction inside the worktree and deletes the files in its target, even without `--force` when the link is git-ignored (reproduced on Git for Windows 2.53). Point the worktree at real data with a config path or env var instead. If a junction is there, unlink it first, then check the target:
  ```powershell
  Get-ChildItem -LiteralPath <worktree> -Recurse -Force -Attributes ReparsePoint | Select-Object FullName, LinkType, Target
  cmd /c rmdir "<worktree>\<link>"        # no /s: removes the link only
  Get-ChildItem <target>                   # still populated?
  git worktree remove <worktree>
  ```
- An agent hosted by a packaged (MSIX) desktop app may have its writes under `%LOCALAPPDATA%`/`%APPDATA%` redirected to a private copy: check installs and shortcuts from a terminal outside that app.
- OneDrive known-folder move: check `[Environment]::GetFolderPath('MyDocuments')` — if it starts under `$env:OneDrive`, treat literal `C:\Users\<u>\Documents` as phantom; hardcoding it breaks tools.

## Ports & processes
- Owner of a localhost port:
  ```powershell
  Get-NetTCPConnection -LocalPort 11434 -State Listen | Select-Object OwningProcess
  Get-Process -Id <pid> | Select-Object Name, Path
  ```
- Ollama expects 11434; a foreign PID there means another server silently took the port. Kill deliberately after confirming the owner — never broad `taskkill /F /IM`.

## Disk & daemons
- Docker Desktop stores images in a hidden ext4 VHD under `%LOCALAPPDATA%\Docker`; inspect size of its `.vhdx`, relocate to a second disk via Settings → Resources before C: exhausts.
- Free-space guard before pulling models/images: `(Get-PSDrive C).Free / 1GB` ≥ 20 GB, else defer.

## Secrets
- Prefer a gitignored `.env` dot-sourced from bootstrap over User-scope env vars (process-wide env is visible to every spawned child); print presence only: `[Environment]::GetEnvironmentVariable('K','User') -ne $null`.

## SSH private keys
- Trap: `WARNING: UNPROTECTED PRIVATE KEY FILE` / `bad permissions` after keys arrive via backup restore or OneDrive sync — profile-level inherited ACEs make them world-readable to OpenSSH's eye.
- Fix: strip inheritance, grant owner read only:
  ```powershell
  icacls "$env:USERPROFILE\.ssh\id_ed25519" /inheritance:r /grant:r "${env:USERNAME}:R"
  icacls "$env:USERPROFILE\.ssh\config"     /inheritance:r /grant:r "${env:USERNAME}:C,R"
  ```
- Windows OpenSSH ships `ssh-agent` as a service (auto-start); `ssh-add` once in an interactive console and the key persists for that agent instance.
