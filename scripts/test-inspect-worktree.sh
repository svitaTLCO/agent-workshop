#!/usr/bin/env bash
# Regression test for skills/worktree-safety/scripts/inspect-worktree.sh. Uses a fake docker: no daemon needed.
# Also runs in Git Bash on Windows, where it checks junctions. Starting programs is slow there: run the two parts
# side by side with the arguments "state" and "use". Without arguments it runs both.
set -euo pipefail
cd "$(dirname "$0")/.."
PART=${1:-all}
TOOL="$PWD/skills/worktree-safety/scripts/inspect-worktree.sh"
T=$(cd "$(mktemp -d)" && pwd -P); BUSY=""
trap 'cd /; [ -z "$BUSY" ] || kill "$BUSY" 2>/dev/null || true; rm -rf "$T"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
# expect CODE DIR TEXT...: exit code and every text must match. A text starting with ! must be absent.
expect() {
  local code=$1 dir=$2 out rc=0 text; shift 2
  out=$(bash "$TOOL" "$dir" 2>&1) || rc=$?
  [ "$rc" = "$code" ] || fail "exit $rc instead of $code: $dir :: $out"
  for text in "$@"; do
    case "$text" in
      !*) case "$out" in *"${text#!}"*) fail "'${text#!}' in output of $dir :: $out" ;; esac ;;
      *) case "$out" in *"$text"*) ;; *) fail "'$text' not in output of $dir :: $out" ;; esac ;;
    esac
  done
}
export GIT_CONFIG_GLOBAL="$T/gitconfig" GIT_CONFIG_NOSYSTEM=1
git config --global user.name Test; git config --global user.email test@example.com
git config --global init.defaultBranch main; git config --global core.autocrlf false

mkdir "$T/bin"
cat > "$T/bin/docker" <<'FAKE'
#!/usr/bin/env bash
[ -z "${DOCKER_DOWN:-}" ] || exit 1
case "$1" in ps) echo abc ;; inspect) printf '/other|running|mounts|/elsewhere\n%s\n' "${FAKE_USE:-}" ;; esac
FAKE
# shellcheck disable=SC2016
printf '#!/usr/bin/env bash\necho "${FAKE_PROCESS:-1 idle.exe|idle}"\n' > "$T/bin/powershell.exe"
chmod +x "$T/bin/"*; export PATH="$T/bin:$PATH"

mkdir "$T/repo" "$T/real"; echo precious > "$T/real/file"; cd "$T/repo"; git init -q
printf '.env\nnode_modules/\ndata\nbuild/\nlocal.db\n' > .gitignore; echo a > a; git add -A; git commit -qm first
echo KEY=secret-value > .env
add() { git -C "$T/repo" worktree add -q "$T/$1" "${@:2}"; }

if [ "$PART" != use ]; then
add "clean one" -b clean
mkdir "$T/clean one/node_modules"; echo x > "$T/clean one/node_modules/x"; cp .env "$T/clean one/.env"
expect 0 "$T/clean one" "branch clean" "same as in the main checkout: .env" "usually rebuilt: 1" "node_modules/" "to settle: 0"
expect 1 "$T/repo" "STOP  main checkout" "commits are on no remote"

add dirty -b dirty; cd "$T/dirty"
echo b >> a; echo n > new; echo rows > local.db; echo KEY=other-secret > .env
expect 1 "$T/dirty" "STOP  2 changed or untracked" "STOP  2 ignored entries" local.db .env "!secret"
git add a; git commit -qm "on branch"
expect 1 "$T/dirty" "1 commits are only on this branch" "!already in main"
add picked -b picked; cd "$T/picked"; echo p > p; git add p; git commit -qm picked
git -C "$T/repo" commit -q --allow-empty -m other; git -C "$T/repo" cherry-pick picked >/dev/null
expect 0 "$T/picked" "1 of them are already in main"

add loose --detach; cd "$T/loose"; echo c > c; git add c; git commit -qm "loose work"
expect 1 "$T/loose" "STOP  1 commits are on no branch or tag" "loose work"
git checkout -q "$(git rev-parse clean)"
expect 0 "$T/loose" "1 older commits" "!STOP"
git -C "$T/repo" worktree lock --reason "on a USB disk" "$T/loose"
expect 1 "$T/loose" "STOP  locked: on a USB disk"

# An ignored folder hides other repositories from git status.
add outer -b outer; mkdir "$T/outer/build"; add outer/build/inner -b inner
expect 1 "$T/outer" "STOP  1 other repositories or worktrees inside" "./build/inner"

git init -q "$T/lib"; git -C "$T/lib" commit -q --allow-empty -m lib
add super -b super; cd "$T/super"
git -c protocol.file.allow=always submodule --quiet add "$T/lib" lib; git commit -qm "with submodule"
expect 0 "$T/super" "submodule lib is clean" "!STOP"
git -C lib commit -q --allow-empty -m "only here"; git commit -qam "new lib"
expect 1 "$T/super" "STOP  1 other repositories or worktrees inside" "./lib"

add gone -b gone; rm -rf "$T/gone"
out=$(bash "$TOOL" --all "$T/repo" 2>&1) && fail "--all must report the open points"
for text in "folder missing" "== $T/clean one" "== $T/dirty" "locked: on a USB disk"; do
  case "$out" in *"$text"*) ;; *) fail "'$text' not in --all :: $out" ;; esac
done
case "$out" in *"== $T/repo"$'\n'*) fail "--all inspects the main checkout" ;; esac
fi

if [ "$PART" != state ]; then
add used -b used
FAKE_USE="/shop-db|running|started from|$T/used/deploy" expect 1 "$T/used" "STOP  containers use the folder" "shop-db (running)" "!elsewhere"
FAKE_USE="/shop-db|running|mounts|$T/used-2" expect 0 "$T/used" "!STOP  containers"
DOCKER_DOWN=1 expect 0 "$T/used" "containers not checked"

mkdir "$T/plain"; echo x > "$T/plain/x"
expect 1 "$T/plain" "not the root of a Git checkout"
expect 2 "$T/missing" "cannot open"

before=$(cd "$T/used" && find . "$(git rev-parse --git-dir)" -type f -newer "$T/plain/x" | sort)
expect 0 "$T/used" "changed in the last hour"
[ "$before" = "$(cd "$T/used" && find . "$(git rev-parse --git-dir)" -type f -newer "$T/plain/x" | sort)" ] || fail "the check wrote something"

add linked -b linked
case "$(uname -s)" in
  MINGW*|MSYS*)
    cmd //c mklink //J "$(cygpath -w "$T/linked/data")" "$(cygpath -w "$T/real")" >/dev/null
    expect 1 "$T/linked" "STOP  1 links or junctions lead outside" "./data -> "
    FAKE_USE="/shop-db|running|started from|$(cygpath -w "$T/used" | tr '[:upper:]' '[:lower:]')" expect 1 "$T/used" "containers use the folder"
    FAKE_PROCESS="42 node.exe|node \"$(cygpath -w "$T/used")\\server.js\"" expect 1 "$T/used" "STOP  processes" "42 node.exe"
    FAKE_PROCESS="42 node.exe|node $(cygpath -m "$T/used")-2/server.js" expect 0 "$T/used" "!STOP  processes"
    rm "$T/bin/powershell.exe"
    sh -c 'sleep 60; :' "$(cygpath -w "$T/used")" & BUSY=$!
    expect 1 "$T/used" "STOP  processes are using the folder" "sh.exe"
    kill "$BUSY"; BUSY=""
    cmd //c rmdir "$(cygpath -w "$T/linked/data")"
    git -C "$T/repo" worktree remove "$T/linked" ;;
  *)
    ln -s ../real "$T/linked/data"; ln -s a "$T/linked/build"; ln -s "$T/linked/a" "$T/linked/node_modules"
    ln -s ../../gone "$T/linked/.env"
    expect 1 "$T/linked" "note  2 links lead outside" "./data -> ../real" "2 links stay inside" "./.env -> ../../gone"
    if [ -d /proc/self ]; then
      (cd "$T/used" && exec sleep 60) & BUSY=$!
      expect 1 "$T/used" "STOP  processes are using the folder" "sleep 60"
      kill "$BUSY"; BUSY=""
    fi
    git -C "$T/repo" worktree remove --force "$T/linked" ;;
esac
[ "$(cat "$T/real/file")" = precious ] || fail "the target of the link is gone"
fi
echo "test-inspect-worktree: all checks passed ($PART)"
