#!/usr/bin/env bash
# Show what would be lost or left behind by removing a Git worktree or a project copy. Read-only: never deletes,
# never prints file contents.
set -euo pipefail

usage() {
  cat <<'USAGE'
inspect-worktree.sh [DIR]        inspect one worktree, clone or plain folder (default: current folder)
inspect-worktree.sh --all [DIR]  inspect every linked worktree of the repository

STOP lines need an answer before removal; note lines are for information.
Windows: run it with Git Bash. From PowerShell, "bash" may be WSL: use "C:\Program Files\Git\bin\bash.exe".
Exit: 0 nothing to settle, 1 STOP lines found, 2 not checked.
USAGE
}
die() { echo "inspect-worktree: $*" >&2; exit 2; }
g() { git --no-optional-locks "$@"; }

STOPS=0
stop() { echo "STOP  $*"; STOPS=$((STOPS + 1)); }
note() { echo "note  $*"; }
# Print the first lines of a list, indented, and say how many are left out.
show() { awk -v max="${1:-10}" 'NF { n++; if (n <= max) print "        " $0 } END { if (n > max) print "        ... and " n - max " more" }'; }
# The same for paths, with size and date of the last change.
dated() {
  local path paths=()
  while IFS= read -r path; do [ -z "$path" ] || paths+=("$path"); done
  # shellcheck disable=SC2012
  ls -ldhn -- "${paths[@]}" 2>/dev/null | sed -E 's/^([^ ]+ +){4}//' | show "$1"
}
count() { awk 'NF { n++ } END { print n + 0 }'; }

ON_WINDOWS=0
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ON_WINDOWS=1 ;; esac

# One spelling for a path in REPLY, so that C:\x, C:/x, /c/x and /mnt/c/x can be compared. No subprocess: it runs
# once per link, process and container, and starting programs is slow on Windows.
plain() {
  REPLY=${1//\\//}
  case "$REPLY" in
    /run/desktop/mnt/host/[A-Za-z]/*) REPLY=${REPLY#/run/desktop/mnt/host} ;;
    /host_mnt/[A-Za-z]/*|/mnt/[A-Za-z]/*) REPLY=/${REPLY#/*/} ;;
    [A-Za-z]:*) REPLY=/${REPLY%%:*}${REPLY#*:} ;;
  esac
  REPLY=${REPLY%/}
  if [ "$DRIVE" = 1 ]; then REPLY=${REPLY,,}; fi
}

# Resolve . and .. in a path by its text only, in REPLY.
tidy() {
  local part out="" IFS=/
  set -f
  for part in $1; do
    case "$part" in ''|.) ;; ..) out=${out%/*} ;; *) out+="/$part" ;; esac
  done
  set +f
  REPLY=${out:-/}
}

git_state() {
  local gitdir common op n list head branch base
  gitdir=$(cd "$(g rev-parse --git-dir)" && pwd -P)
  common=$(cd "$(g rev-parse --git-common-dir)" && pwd -P)
  if [ "$gitdir" = "$common" ]; then
    stop "main checkout or separate clone: its .git holds every branch and stash"
    list=$(g log --branches --not --remotes --oneline 2>/dev/null || true)
    [ -z "$list" ] || note "$(count <<<"$list") commits are on no remote"
    n=$(g stash list | count)
    [ "$n" = 0 ] || note "$n stashes"
  fi
  if [ -f "$gitdir/locked" ]; then stop "locked: $(cat "$gitdir/locked")"; fi
  for op in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
    if [ -e "$gitdir/$op" ]; then stop "unfinished operation: $op"; fi
  done

  if head=$(g rev-parse --verify -q HEAD); then
    if branch=$(g symbolic-ref -q --short HEAD); then
      note "branch $branch: $(g log -1 --format='%h %cs %s')"
      base=$(g rev-list --count HEAD --not --exclude="$branch" --branches --remotes --tags)
      if [ "$base" != 0 ]; then
        note "$base commits are only on this branch: they survive the folder, not a branch deletion"
        base=$(g --git-dir="$common" symbolic-ref -q --short HEAD 2>/dev/null || true)
        if [ -n "$base" ] && [ "$base" != "$branch" ]; then
          n=$(g cherry "$base" HEAD 2>/dev/null | grep -c '^-' || true)
          [ "$n" = 0 ] || note "$n of them are already in $base with the same changes"
        fi
      fi
    else
      note "detached: $(g log -1 --format='%h %cs %s')"
      list=$(g log --oneline HEAD --not --branches --remotes --tags)
      if [ -n "$list" ]; then
        stop "$(count <<<"$list") commits are on no branch or tag, and are lost with the folder"
        show 5 <<<"$list"
      fi
    fi
    # The history of HEAD is deleted with the worktree: it may be the only trace of commits left behind.
    n=$({ g log -g --format=%H HEAD; g for-each-ref --format='^%(objectname)'; echo "^$head"; } 2>/dev/null \
      | g rev-list --count --ignore-missing --stdin 2>/dev/null) || n=0
    [ "$n" = 0 ] || note "$n older commits (amended, rebased or abandoned) are only in this folder's reflog"
  else
    note "no commit yet"
  fi

  list=$(g -c core.quotePath=false status --porcelain --untracked-files=normal)
  if [ -n "$list" ]; then
    stop "$(count <<<"$list") changed or untracked entries"
    show 10 <<<"$list"
  fi
  ignored_files "$common"
}

# git worktree remove deletes ignored files without a word: a local .env or database can be the only copy.
ignored_files() {
  local main=${1%/.git} entry known="" unknown="" same=""
  while IFS= read -r entry; do
    case "$entry" in '!! '*) entry=${entry#'!! '} ;; *) continue ;; esac
    entry=${entry#\"}; entry=${entry%\"}
    [ ! -L "${entry%/}" ] || continue
    case "/${entry%/}" in
      */node_modules|*/__pycache__|*/.venv|*/venv|*/dist|*/build|*/target|*/out|*/.next|*/.nuxt|*/.turbo|*/.gradle\
      |*/.pytest_cache|*/.mypy_cache|*/.ruff_cache|*/coverage|*/.cache|*.pyc|*.egg-info|*/.DS_Store) known+="$entry"$'\n' ;;
      *) if [ "$main" != "$PWD" ] && [ -f "$entry" ] && cmp -s "$entry" "$main/$entry"; then same+="$entry"$'\n'
         else unknown+="$entry"$'\n'; fi ;;
    esac
  done < <(g -c core.quotePath=false status --porcelain --ignored --untracked-files=normal)
  if [ -n "$unknown" ]; then
    stop "$(count <<<"$unknown") ignored entries that git removes without asking"
    dated 15 <<<"$unknown"
  fi
  [ -z "$same" ] || note "ignored, same as in the main checkout: $(tr '\n' ' ' <<<"$same")"
  [ -z "$known" ] || { note "ignored, usually rebuilt: $(count <<<"$known") entries"; show 8 <<<"$known"; }
}

# The commits of a submodule live in the worktree's own Git folder and go away with it.
clean_submodule() {
  case "$(g ls-files -s -- "$1" 2>/dev/null)" in 160000*) ;; *) return 1 ;; esac
  [ -z "$(g -C "$1" status --porcelain --ignored 2>/dev/null || echo unreadable)" ] \
    && [ -z "$(g -C "$1" rev-list -n 1 HEAD --branches --not --remotes --tags 2>/dev/null || echo unreadable)" ]
}

links_and_repos() {
  local found path target inside=0 outside="" repos="" here
  plain "$PWD"; here=$REPLY
  found=$(find . -name .git ! -path ./.git -print 2>/dev/null) || note "some folders cannot be read: list incomplete"
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    path=${path%/.git}
    if clean_submodule "$path"; then note "submodule ${path#./} is clean; because of it git worktree remove asks for --force"
    else repos+="$path"$'\n'; fi
  done <<<"$found"

  found=$(find . -type l -exec ls -ld {} + 2>/dev/null) || true
  while IFS= read -r path; do
    case "$path" in *' -> '*) ;; *) continue ;; esac
    target=${path#* -> }; path=${path%% -> *}; path=./${path#* ./}
    case "$target" in
      [A-Za-z]:*|/*|\\*) plain "$target" ;;
      *) tidy "$PWD/${path%/*}/$target"; plain "$REPLY" ;;
    esac
    case "$REPLY/" in "$here"/*) inside=$((inside + 1)) ;; *) outside+="$path -> $target"$'\n' ;; esac
  done <<<"$found"
  if [ -n "$repos" ]; then
    stop "$(count <<<"$repos") other repositories or worktrees inside: git may delete them unasked, inspect each one"
    show 10 <<<"$repos"
  fi
  if [ -n "$outside" ]; then
    if [ "$DRIVE" = 1 ]; then
      stop "$(count <<<"$outside") links or junctions lead outside: git worktree remove can empty their targets"
    else
      note "$(count <<<"$outside") links lead outside (removal deletes the link, not the target)"
    fi
    show 15 <<<"$outside"
  fi
  [ "$inside" = 0 ] || note "$inside links stay inside the folder"
}

in_use() {
  local here list id name state kind rest recent
  plain "$PWD"; here=$REPLY
  if [ -r /proc/self/mountinfo ] && [ "$ON_WINDOWS" = 0 ]; then
    list=$(awk -v dir="$PWD/" 'index($5 "/", dir) == 1 { print $5 }' /proc/self/mountinfo)
    [ -z "$list" ] || { stop "mounted inside: deletion would enter the mounted data"; show 10 <<<"$list"; }
  fi

  list=""
  if [ "$ON_WINDOWS" = 1 ]; then
    # The working folder of a process is not visible here, only its command line.
    if [ "$PROCESSES" = unknown ]; then note "processes not checked"
    else note "processes checked by command line only: a shell or editor opened in the folder does not show"; fi
    while IFS='|' read -r id rest; do
      rest=${rest//\\//}; rest="${rest,,} "; name=${here#/}; name=${name%%/*}:/${name#*/}
      case "$rest" in
        *inspect-worktree*) ;;
        *"$name"[!a-z0-9_.-]*|*"$here"[!a-z0-9_.-]*) list+="$id"$'\n' ;;
      esac
    done <<<"$PROCESSES"
  elif [ -d /proc/self ]; then
    while IFS= read -r rest; do
      case "${rest#* -> }/" in "$PWD"/*) ;; *) continue ;; esac
      id=${rest%%/cwd -> *}; id=${id##*/proc/}
      # Not this script nor the shells that started it.
      case " $ANCESTORS " in *" $id "*) continue ;; esac
      name=$(tr '\0' ' ' 2>/dev/null <"/proc/$id/cmdline" | cut -c1-80) || continue
      case "$name" in *inspect-worktree.sh*) ;; *) list+="$id $name"$'\n' ;; esac
    done < <(ls -ld /proc/[0-9]*/cwd 2>/dev/null)
  elif command -v lsof >/dev/null 2>&1; then
    list=$(lsof -a -d cwd -Fpn 2>/dev/null | awk -v dir="$PWD/" -v skip=" $ANCESTORS " '
      /^p/ { pid = substr($0, 2) } /^n/ { if (index(substr($0, 2) "/", dir) == 1 && !index(skip, " " pid " ")) print pid }') || true
  else
    note "processes not checked"
  fi
  [ -z "$list" ] || { stop "processes are using the folder"; show 10 <<<"$list"; }

  if [ "$CONTAINERS" = unknown ]; then note "Docker missing or not answering: containers not checked"
  elif [ -n "$CONTAINERS" ]; then
    list=$(while IFS='|' read -r name state kind rest; do
        [ -n "$rest" ] || continue
        plain "$rest"
        case "$REPLY/" in "$here"/*) echo "${name#/} ($state) $kind $rest" ;; esac
      done <<<"$CONTAINERS" | sort -u)
    if [ -n "$list" ]; then
      stop "containers use the folder: stop them from here first, their volumes stay"
      show 10 <<<"$list"
    fi
  fi

  recent=$(find . -name .git -prune -o -name node_modules -prune -o -type f -mmin -60 -print 2>/dev/null | head -n 1 || true)
  [ -z "$recent" ] || note "changed in the last hour, for example $recent: a copy just created, or another session at work"
}

# One line per Windows process with its command line, read once.
processes() {
  [ "$ON_WINDOWS" = 1 ] || return 0
  # shellcheck disable=SC2016
  powershell.exe -NoProfile -Command 'Get-CimInstance Win32_Process | Where-Object CommandLine |
    ForEach-Object { "$($_.ProcessId) $($_.Name)|" + ($_.CommandLine -replace "\s+", " ") }' 2>/dev/null | tr -d '\r' || echo unknown
}

# One line per folder used by a container, read once.
containers() {
  local ids
  command -v docker >/dev/null 2>&1 || { echo unknown; return 0; }
  ids=$(docker ps -aq 2>/dev/null) || { echo unknown; return 0; }
  [ -n "$ids" ] || return 0
  # shellcheck disable=SC2086
  docker inspect --type container --format '{{$n := .Name}}{{$s := .State.Status}}{{range .Mounts}}{{if eq .Type "bind"}}{{$n}}|{{$s}}|mounts|{{.Source}}
{{end}}{{end}}{{with index .Config.Labels "com.docker.compose.project.working_dir"}}{{$n}}|{{$s}}|started from|{{.}}
{{end}}' $ids 2>/dev/null || true
}

inspect() {
  local top
  cd "$1" 2>/dev/null || die "cannot open $1"
  cd "$(pwd -P)"
  DRIVE=$ON_WINDOWS
  case "$PWD" in /mnt/[a-z]/*) DRIVE=1 ;; esac
  echo "== $PWD"
  top=$(g rev-parse --show-toplevel 2>/dev/null) && top=$(cd "$top" && pwd -P) || top=""
  if [ "$top" = "$PWD" ]; then git_state
  else stop "not the root of a Git checkout: nothing here can be recovered from Git, compare it by hand"; fi
  links_and_repos
  in_use
  echo "# to settle: $STOPS"
  [ "$STOPS" = 0 ]
}

ANCESTORS="$$"
if [ -r /proc/self/stat ] && [ "$ON_WINDOWS" = 0 ]; then
  pid=$$
  while [ "${pid:-0}" -gt 1 ]; do
    pid=$(sed 's/.*) . //; s/ .*//' "/proc/$pid/stat" 2>/dev/null) || break
    ANCESTORS+=" $pid"
  done
else
  ANCESTORS+=" $PPID"
fi

case "${1:-}" in -h|--help) usage; exit 0 ;; esac
CONTAINERS=$(containers)
PROCESSES=$(processes)

case "${1:-}" in
  --all)
    cd "${2:-.}" 2>/dev/null || die "cannot open $2"
    list=$(g worktree list --porcelain 2>/dev/null) || die "not a Git repository"
    status=0 first=1
    while IFS= read -r line; do
      case "$line" in 'worktree '*) ;; *) continue ;; esac
      if [ "$first" = 1 ]; then first=0; continue; fi
      if [ -d "${line#worktree }" ]; then
        rc=0; ( inspect "${line#worktree }" ) || rc=$?
        [ "$rc" -le "$status" ] || status=$rc
      else
        echo "== ${line#worktree }"
        echo "note  folder missing: moved, deleted, or on a disk that is not connected. Check before git worktree prune"
      fi
    done <<<"$list"
    exit "$status" ;;
  -*) usage >&2; exit 2 ;;
  *) inspect "${1:-.}" ;;
esac
