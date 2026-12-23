#!/usr/bin/env python3
"""Regression test for skills/guarded-history/scripts/scan-history.py. All the secrets are invented and built here."""
import base64
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "guarded-history", "scripts", "scan-history.py")
AWS = "AKIA" + "Q7ZK2M4X9T3B8W5N"
GITHUB = "ghp_" + "a1B2c3D4e5" * 4
PASSWORD = "Vento" + "-7731-" + "Mare"
KEY = "-----BEGIN " + "PRIVATE KEY-----\n" + "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" * 3 + "\n-----END " + "PRIVATE KEY-----\n"
SECRETS = (AWS, GITHUB, PASSWORD, KEY[40:80], "Rossi" + "Trasporti")
failed = 0
waiting = []


def settle():
    """Run together the checks that see the same repository."""
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda one: run(*one), waiting))
    waiting.clear()


def git(*arguments):
    settle()
    done = subprocess.run(["git", "-c", "core.autocrlf=false", *arguments], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"git {arguments}: {done.stderr}")
    return done.stdout.strip()


def commit(message, **files):
    settle()
    for name, text in files.items():
        name = name.replace("__", "/").replace("_dot_", ".")
        os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
        if text is None:
            os.remove(name)
        else:
            with open(name, "wb") as f:
                f.write(text if isinstance(text, bytes) else text.encode())
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", message)


def check(name, code, texts, *arguments):
    waiting.append((name, code, texts, *arguments))


def run(name, code, texts, *arguments):
    global failed
    done = subprocess.run([sys.executable, TOOL, *arguments], capture_output=True, text=True, encoding="utf-8")
    output = done.stdout + done.stderr
    bad = [t for t in texts if (t[1:] in output if t.startswith("!") else t not in output)]
    bad += ["VALUE PRINTED" for s in SECRETS if s.lower() in output.lower()]
    if done.returncode != code or bad:
        failed += 1
        print(f"FAIL: {name}: exit {done.returncode} instead of {code}, texts {bad}\n{output}", file=sys.stderr)


def start():
    git("init", "-q", "-b", "main", "work")
    settle()
    os.chdir("work")


def settings():
    """Two commits: a file with secrets, then its removal."""
    commit("add settings", _dot_env=f"AWS_KEY={AWS}\nDB_PASSWORD={PASSWORD}\n")
    commit("remove settings", _dot_env=None)


def write_file(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def expect(name, good):
    global failed
    if not good:
        failed += 1
        print(f"FAIL: {name}", file=sys.stderr)


def part_push():
    check("no repository", 2, ["not checked"], "--refs")
    git("init", "-q", "--bare", "server.git")
    start()
    commit("start", README_dot_md="hello\n", _dot_env_dot_example="API_KEY=your_api_key_here\nDB_PASSWORD=changeme-please-1\n",
           app_dot_js='const token = process.env.API_TOKEN;\nconst password = "${DB_PASSWORD}";\nurl = "postgres://user:<password>@host/db"\n')
    check("clean", 0, ["(no remote: the whole history)", "to settle: 0"], "--push")
    git("remote", "add", "origin", "../server.git")
    git("push", "-q", "origin", "main")
    check("nothing to push", 0, ["objects   0", "to settle: 0"], "--push")
    settings()
    check("removed file still published", 1, ["STOP  value 1: AWS key, 20 characters", ".env  since", "only in the history", "file name that often holds",
          ": value assigned to a secret name, 15 characters", "to settle: 3"], "--push")
    git("push", "-q", "origin", "main")
    check("already on the server", 0, ["to settle: 0"], "--push")
    check("whole history", 1, [": AWS key", "3 commits"], "--refs")


def part_finds():
    write_file("local.env", f"export DB_PASSWORD='{PASSWORD}'\nMODE=production\nEMPTY=\n")
    write_file("terms.txt", "# customers\n" + "Rossi" + "Trasporti\n")
    write_file("people.txt", "test@example.com\n")
    write_file("short.txt", "ab\n")
    start()
    settings()
    commit("keys", server_dot_pem=KEY, ci_dot_yml=f"run: login {GITHUB}\n", db_dot_py='A = "postgres://postgres:postgres@localhost/x"\n')
    commit("notes for " + "rossi" + "trasporti", unicode_dot_txt=("x " + PASSWORD).encode("utf-16"),
           secret_dot_yaml="v: " + base64.b64encode(PASSWORD.encode()).decode() + "\n", image_dot_bin=b"\0\1" + PASSWORD.encode(), old_dot_zip=b"PK\3\4")
    check("strong kinds", 1, [": private key", ": GitHub token", ": password in an address", "now in main", "!test@"], "--refs")
    check("allowed path", 1, ["accepted by --allow, not read: ci.yml", "!GitHub token"], "--refs", "--allow", "ci.yml")
    check("local values", 1, ["value of DB_PASSWORD, value assigned to a secret name, 15 characters, in 4 place(s)", ", in UTF-16", ", in base64",
          "binary: replacing text will not change it", "archives or documents not opened: old.zip", "!MODE"], "--refs", "--values-from", "../local.env")
    check("private word in a message", 1, [": term of line 2", "message of the commit"], "--refs", "--terms", "../terms.txt")
    check("identities on", 1, [": term of line 1", "message of the commit"], "--refs", "--identities", "--terms", "../people.txt")
    check("short term", 2, ["at least 4"], "--refs", "--terms", "../short.txt")
    git("clone", "-q", "--depth", "1", "file://" + os.path.realpath(".").replace(os.sep, "/"), "../shallow")
    os.chdir("../shallow")
    check("shallow clone", 2, ["--unshallow"], "--refs")


def part_rewrite():
    write_file("local.env", f"DB_PASSWORD={PASSWORD}\n")
    start()
    settings()
    commit("key", server_dot_pem=KEY)
    check("file inside the repository", 2, ["outside the repository"], "--refs", "--write-replacements", "targets.txt")
    check("replacements", 1, ["real values, delete it at the end", "keys) not written"], "--refs", "--write-replacements", "../targets.txt",
          "--values-from", "../local.env")
    settle()
    check("never overwrites", 2, ["not checked"], "--refs", "--write-replacements", "../targets.txt")
    check("replacements as terms", 1, [": term of line"], "--refs", "--terms", "../targets.txt")
    with open("../targets.txt", encoding="utf-8") as f:
        text = f.read()
    expect("replacement file", f"literal:{AWS}==>REMOVED-" in text and f"literal:{PASSWORD}==>" in text)
    git("checkout", "-q", "--orphan", "clean")
    git("rm", "-rqf", ".")
    commit("new start", README_dot_md="hello\n")
    git("branch", "-D", "main")
    check("references clean", 0, ["1 commits", "to settle: 0"], "--refs", "--terms", "../targets.txt")
    check("objects left on disk", 1, [": term of line"], "--everything", "--terms", "../targets.txt")
    git("reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    git("gc", "-q", "--prune=now")
    check("proof of zero", 0, ["to settle: 0"], "--everything", "--terms", "../targets.txt")


def part_folder():
    start()
    commit("start", README_dot_md="hello\n")
    git("tag", "-a", "v1", "-m", f"key {AWS}")
    write_file("notes.txt", f"one\ncurl -H 'Authorization: Bearer {GITHUB[4:]}' host\nother code {PASSWORD.lower()}{AWS.lower()}\nfour\n")
    write_file("server.pem", "before\n" + KEY + "after\n")
    check("untracked file is announced", 0, ["note  2 changed or untracked files not read", "notes.txt", "personal data, customers and hosts were NOT searched"], "--push")
    check("untracked file, context hidden", 1, ["authorization header", "notes.txt, not in git yet", "Bearer [value ", "other code [hidden]", "| one", "!| four",
          "| before", "| after", "file name that often holds"], "--folder", "--context", "1")
    check("tag message", 1, ["message of the tag"], "--refs")


def part_table():
    start()
    people = "name;mail;phone\n" + "".join(f"{n};{n[:4].lower()}@example.org;0555 01010{i}\n" for i, n in enumerate(("Officina Lunardi", "Vetreria Ombrone")))
    commit("table", data__list_dot_csv=people)
    git("mv", "data/list.csv", "data/people.csv")
    git("commit", "-q", "-m", "renamed")
    commit("discount for " + "OFFICINA LUNARDI", data__people_dot_csv=None, note_dot_txt="call Officina " + "Lunardi\n")
    check("table not searched by default", 0, ["NOT searched", "!list.csv"], "--refs")
    check("cells of a deleted table", 1, ["column name of list.csv", "data/list.csv, data/people.csv  since", "note.txt  since", "now in main", "message of the commit",
          " values, in 1 place(s)", "!Lunardi", "!Ombrone"], "--refs", "--data-from", "main~2:data/list.csv", "--write-replacements", "../targets.txt")
    settle()
    with open("../targets.txt", encoding="utf-8") as f:
        text = f.read()
    expect("spellings in the replacement file", "literal:OFFICINA " + "LUNARDI==>" in text and "literal:Officina " + "Lunardi==>" in text)


PARTS = {n[5:]: f for n, f in list(globals().items()) if n.startswith("part_")}
if len(sys.argv) == 1:
    # Each part has its own repository, so they run together.
    running = [subprocess.Popen([sys.executable, os.path.abspath(__file__), part]) for part in PARTS]
    if any([p.wait() for p in running]):
        sys.exit("test-scan-history: failed")
    print("test-scan-history: all checks passed")
    sys.exit()

# No background maintenance: on Windows it would keep the temporary folder open.
settings_off = {"gc.auto": "0", "maintenance.auto": "false", "core.fsmonitor": "false"}
for number, (key, value) in enumerate(settings_off.items()):
    os.environ[f"GIT_CONFIG_KEY_{number}"], os.environ[f"GIT_CONFIG_VALUE_{number}"] = key, value
os.environ.update(GIT_CONFIG_COUNT=str(len(settings_off)), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME="Test",
                  GIT_AUTHOR_EMAIL="test@example.com", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com")
with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)
    PARTS[sys.argv[1]]()
    settle()
    os.chdir("/")
sys.exit(1 if failed else 0)
