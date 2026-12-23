#!/usr/bin/env bash
# Regression test for skills/guarded-release/scripts/drift-check.sh. Uses a fake docker: no daemon needed.
set -euo pipefail
cd "$(dirname "$0")/.."
TOOL="$PWD/skills/guarded-release/scripts/drift-check.sh"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
# expect CODE TEXT COMMAND...: exit code and a line of output (stdout and stderr) must both match.
expect() {
  local code=$1 text=$2 out rc=0; shift 2
  out=$("$@" 2>&1) || rc=$?
  [ "$rc" = "$code" ] || fail "exit $rc instead of $code: $* :: $out"
  case "$out" in *"$text"*) ;; *) fail "'$text' not in output of: $* :: $out" ;; esac
}

mkdir -p "$T/repo/conf" "$T/repo/data" "$T/repo/.git"
echo one > "$T/repo/app.py"; echo limit=1 > "$T/repo/conf/my limits.ini"; echo row > "$T/repo/data/db"
echo x > "$T/repo/.git/HEAD"; ln -s app.py "$T/repo/current"
cp -a "$T/repo" "$T/live"
snap() { bash "$TOOL" snapshot "$T/$1" --skip data/ > "$T/$1.txt"; }
snap repo; snap live
grep -q -E '(data/|\.git)' "$T/repo.txt" && fail "skipped folders are listed"
expect 0 "differences: 0" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"

echo newer >> "$T/live/data/db"; snap live
expect 0 "differences: 0" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"

echo limit=2 > "$T/live/conf/my limits.ini"; echo k=secret-value > "$T/live/.env"
rm "$T/live/app.py"; ln -sfn other "$T/live/current"; snap live
expect 1 "changed         conf/my limits.ini" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"
expect 1 "changed         current" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"
expect 1 "only live       .env" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"
expect 1 "only reference  app.py" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"
expect 1 "differences: 4" bash "$TOOL" compare "$T/repo.txt" "$T/live.txt"
grep -q secret-value "$T/live.txt" && fail "file contents are printed"

head -n 2 "$T/live.txt" > "$T/cut.txt"; : > "$T/empty.txt"; echo '# complete 0' > "$T/none.txt"
expect 2 "not a complete snapshot" bash "$TOOL" compare "$T/repo.txt" "$T/cut.txt"
expect 2 "not a complete snapshot" bash "$TOOL" compare "$T/repo.txt" "$T/empty.txt"
expect 2 "lists no files" bash "$TOOL" compare "$T/none.txt" "$T/repo.txt"
expect 2 "cannot open" bash "$TOOL" snapshot "$T/missing"
if [ "$(id -u)" != 0 ]; then
  chmod 000 "$T/live/.env"; expect 2 "cannot read ./.env" bash "$TOOL" snapshot "$T/live"
  mkdir "$T/live/closed"; chmod 000 "$T/live/closed"
  rm -f "$T/live/.env"; expect 2 "cannot read every folder" bash "$TOOL" snapshot "$T/live"
  chmod 700 "$T/live/closed"
fi
# The documented remote form: script on stdin.
expect 0 "# complete" bash -c "bash -s -- snapshot '$T/repo' < '$TOOL'"

mkdir "$T/bin"
cat > "$T/bin/docker" <<'FAKE'
#!/usr/bin/env bash
case "$*" in
  "image inspect"*) [ -n "${TAG_ID:-}" ] && echo "$TAG_ID" ;;
  *gone*) echo "no such container" >&2; exit 1 ;;
  *'{{.Image}}'*'{{range'*) echo "mount     volume app_data -> /data" ;;
  *'{{.Image}}'*) echo sha256:aaa ;;
  *'{{.Config.Image}}'*) echo app:latest ;;
esac
FAKE
chmod +x "$T/bin/docker"; export PATH="$T/bin:$PATH"
TAG_ID=sha256:aaa expect 0 "volume app_data -> /data" bash "$TOOL" container web
TAG_ID=sha256:bbb expect 1 "tag sha256:aaa" bash "$TOOL" container web
TAG_ID='' expect 1 "no longer names" bash "$TOOL" container web
expect 2 "cannot inspect gone" bash "$TOOL" container gone
expect 2 "snapshot DIR" bash "$TOOL"
echo "test-drift-check: all checks passed"
