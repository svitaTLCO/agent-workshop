#!/usr/bin/env bash
# Compare what a server runs with what the repository says. Read-only: never writes, never prints file contents
# or environment values.
set -euo pipefail

usage() {
  cat <<'USAGE'
drift-check.sh snapshot DIR [--skip PATH]...   print one "sha256  path" line per file (links: hash of the target)
drift-check.sh compare REFERENCE LIVE          compare two snapshots
drift-check.sh container NAME...               image in use, compose files and mounts of running containers

On a server, without copying the script there:
  ssh HOST bash -s -- snapshot /opt/app --skip data < drift-check.sh > live.txt
--skip takes a path relative to DIR, file or folder. Skip data and caches, not configuration.
Files that are never deployed (README, deploy script) show as "only reference": expected, or skip them by name.
Right before a release, compare two snapshots of the server: any difference is then a real change.
Exit: 0 no difference, 1 differences found (or an image that would be lost), 2 not checked.
USAGE
}
die() { echo "drift-check: $*" >&2; exit 2; }

hash_stdin() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum; else shasum -a 256; fi
}

snapshot() {
  [ $# -ge 1 ] || die "snapshot needs a folder"
  local dir=$1 path sum count=0
  shift
  local prune=(-path ./.git)
  while [ $# -gt 0 ]; do
    if [ "$1" != --skip ] || [ $# -lt 2 ]; then die "unexpected argument: $1"; fi
    path=${2#./}
    prune+=(-o -path "./${path%/}")
    shift 2
  done
  cd "$dir" 2>/dev/null || die "cannot open $dir"
  local list
  # An unreadable folder must stop the check, not shorten the list.
  list=$(find . \( "${prune[@]}" \) -prune -o \( -type f -o -type l \) -print | LC_ALL=C sort) \
    || die "cannot read every folder in $dir"
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    if [ -L "$path" ]; then
      sum=$(readlink "$path" | hash_stdin)
    else
      [ -r "$path" ] || die "cannot read $path"
      sum=$(hash_stdin < "$path")
    fi
    printf '%s  %s\n' "${sum%% *}" "${path#./}"
    count=$((count + 1))
  done <<< "$list"
  printf '# complete %s\n' "$count"
}

compare() {
  [ $# -eq 2 ] || die "compare needs two snapshots"
  local file last
  for file in "$@"; do
    [ -r "$file" ] || die "cannot read $file"
    last=$(tail -n 1 "$file" | tr -d '\r')
    # An interrupted connection leaves a short list that would look like missing files.
    [ "$last" = "# complete $(grep -c -v '^#' "$file" || true)" ] || die "$file is not a complete snapshot"
    [ "$last" != "# complete 0" ] || die "$file lists no files"
  done
  LC_ALL=C awk '
    { sub(/\r$/, "") }
    /^#/ { next }
    { hash = substr($0, 1, 64); path = substr($0, 67) }
    FILENAME == ARGV[1] { reference[path] = hash; next }
    !(path in reference) { print "only live       " path; n++; next }
    { if (reference[path] != hash) { print "changed         " path; n++ } delete reference[path] }
    END {
      for (path in reference) { print "only reference  " path; n++ }
      print "# differences: " n + 0
      exit n > 0
    }' "$1" "$2"
}

container() {
  [ $# -ge 1 ] || die "container needs at least one name"
  command -v docker >/dev/null 2>&1 || die "docker not found"
  local name ref id now status=0
  for name in "$@"; do
    id=$(docker inspect --type container --format '{{.Image}}' "$name") || die "cannot inspect $name"
    ref=$(docker inspect --type container --format '{{.Config.Image}}' "$name")
    echo "== $name"
    docker inspect --type container --format 'state     {{.State.Status}}, created {{.Created}}
image     {{.Config.Image}}
image id  {{.Image}}
compose   {{index .Config.Labels "com.docker.compose.project.config_files"}}
{{range .Mounts}}mount     {{.Type}} {{if .Name}}{{.Name}}{{else}}{{.Source}}{{end}} -> {{.Destination}}{{if not .RW}} (read-only){{end}}
{{end}}' "$name" | sed '/^$/d'
    now=$(docker image inspect --format '{{.Id}}' "$ref" 2>/dev/null || true)
    if [ "$now" != "$id" ]; then
      echo "WARNING   $ref no longer names the image in use: tag $id before anything else"
      status=1
    fi
  done
  return "$status"
}

case "${1:-}" in
  snapshot|compare|container) "$@" ;;
  -h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
