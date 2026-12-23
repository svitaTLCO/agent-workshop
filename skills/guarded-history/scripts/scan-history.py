#!/usr/bin/env python3
"""Look for secrets and private data in what git keeps or is about to publish. Never prints a value it finds.

  scan-history.py --push                       commits of this branch that no remote has yet
  scan-history.py --refs                       everything reachable from branches, tags and other references
  scan-history.py --folder                     changed and untracked files, not in git yet and not ignored
  scan-history.py --everything                 every object on disk, also stashes, reflog and leftovers
  scan-history.py --refs --values-from .env    is a value of this file in the history?
  scan-history.py --refs --terms private.txt   private words (customers, people, hosts), one per line
  scan-history.py --refs --data-from list.csv  is a cell of this table anywhere else? Also COMMIT:PATH, for a deleted file

It reads file contents, file names, commit and tag messages; --identities also reads author names and addresses.
Terms and values are also searched in UTF-16, base64 and URL form. Keep the terms file outside the repository.
--context N shows the lines around each find, with every value and every long code hidden: use it instead of opening
the file. --write-replacements FILE saves what was found, in the format of git filter-repo --replace-text; pass the same FILE to
--terms after a rewrite to prove that nothing is left. The file holds the real values: outside the repository, delete
it at the end.
STOP: a recognizable secret, a private value or a private term. check: look at it, it may be harmless.
Exit: 0 nothing to settle, 1 something found, 2 not checked.
"""
import argparse
import base64
import csv
import fnmatch
import functools
import io
import os
import re
import subprocess
import sys
import urllib.parse

STRONG = [(name, re.compile(rule)) for name, rule in (
    ("private key", rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----[A-Za-z0-9+/=\s\\]{40,}"),
    ("AWS key", rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("GitHub token", rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})"),
    ("GitLab token", rb"\bglpat-[A-Za-z0-9_-]{20,}"),
    ("Slack token", rb"\bxox[abeoprs]-[A-Za-z0-9-]{20,}"),
    ("Google key", rb"\bAIza[A-Za-z0-9_-]{35}"),
    ("Stripe key", rb"\b[rs]k_live_[A-Za-z0-9]{20,}"),
    ("API key", rb"\bsk-(?:[a-z]+-)*[A-Za-z0-9_-]{24,}"),
    ("npm token", rb"\bnpm_[A-Za-z0-9]{36}"),
    ("authorization header", rb"(?i)\b(?:bearer|basic)\s+([A-Za-z0-9._~+/-]{16,}=*)"),
    ("Azure storage key", rb"AccountKey=([A-Za-z0-9+/]{60,}={0,2})"),
    ("signed token (JWT)", rb"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{16,}"),
)]
ADDRESS = re.compile(rb"\b[a-z][a-z0-9+.-]{1,20}://([^\s:/@'\"<>]{1,80}):([^\s@/'\"<>]{3,120})@([A-Za-z0-9._-]+)")
ASSIGNED = re.compile(rb"""(?i)[a-z0-9_.-]*(?:passw(?:or)?d|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)[a-z0-9_-]*
    ["']?\s*(?:=>|[:=])\s*(?:"([^"\s]{8,200})"|'([^'\s]{8,200})'|([A-Za-z0-9+/_=!@#%^&*.-]{12,200})(?=\s|$))""", re.X)
PLACEHOLDER = re.compile(rb"(?i)^(?:.*(?:example|your[_-]|changeme|change[_-]me|placeholder|redacted|removed|dummy|sample|insert|todo|xxxx|\*\*\*|\.\.\.).*"
                         rb"|[<{$%\[(].*|.*(?:\$\{|\{\{|\$\(|process\.env|os\.environ|getenv|secrets\.).*|(.)\1+)$")
NAMES = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx", "*.ppk", "id_rsa", "id_ed25519", "id_ecdsa",
         "*credentials*.json", "*service*account*.json", ".npmrc", ".pypirc", ".netrc", ".pgpass", ".htpasswd", "*dump*.sql*", "*backup*.sql*", "*.dump", "*.bak", "*.sqlite", "*.har"]
CODE = re.compile(rb"(?=[A-Za-z0-9+/_=.~-]*[0-9])(?=[A-Za-z0-9+/_=.~-]*[A-Za-z])[A-Za-z0-9+/_=.~-]{12,}")
HARMLESS = ("*.example", "*.sample", "*.template", "*.dist", "*.pub")
ARCHIVES = ("*.zip", "*.gz", "*.tgz", "*.7z", "*.rar", "*.jar", "*.apk", "*.aab", "*.docx", "*.xlsx", "*.pdf")
LARGE = 20_000_000


class NotChecked(Exception):
    pass


def git(*arguments, data=None, check=True):
    done = subprocess.run(["git", *arguments], input=data, capture_output=True)
    if check and done.returncode:
        raise NotChecked(f"git {arguments[0]}: {done.stderr.decode(errors='replace').strip()[:300]}")
    return done.stdout


def objects(options):
    """List of (hash, path) and a text that says what was read."""
    if options.everything:
        names = {}
        for line in git("rev-list", "--objects", "--all", "--reflog").decode(errors="replace").splitlines():
            name, _, path = line.partition(" ")
            names.setdefault(name, path)
        every = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)").decode().split()
        return [(n, names.get(n, "")) for n in every], "every object on disk"
    if options.refs:
        chosen, text = ["--all"], "all references"
    else:
        remotes = git("remote").decode().split()
        chosen = [options.branch, "--not", "--remotes"] if remotes else [options.branch]
        text = f"commits of {options.branch} " + ("that no remote had at the last git fetch" if remotes else "(no remote: the whole history)")
    found = [line.partition(" ")[::2] for line in git("rev-list", "--objects", *chosen).decode(errors="replace").splitlines()]
    if options.refs:
        tags = [x.split() for x in git("for-each-ref", "--format=%(objectname) %(objecttype)", "refs/tags").decode().splitlines()]
        found += [(name, "") for name, kind in tags if kind == "tag"]
    return found, text


def contents(names):
    """Yield (hash, type, bytes or None when too large)."""
    if not names:
        return
    with subprocess.Popen(["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        out, _ = process.communicate("\n".join(names).encode() + b"\n")
    wanted = []
    for line in out.decode().splitlines():
        name, kind, size = line.split()
        if kind == "missing":
            raise NotChecked(f"object {name} is missing (partial clone?)")
        if kind != "tree":
            if int(size) > LARGE:
                yield name, kind, None
            else:
                wanted.append(name)
    for start in range(0, len(wanted), 500):
        out, at = git("cat-file", "--batch", data="\n".join(wanted[start:start + 500]).encode() + b"\n"), 0
        while at < len(out):
            end = out.index(b"\n", at)
            name, kind, size = out[at:end].decode().split()
            yield name, kind, out[end + 1:end + 1 + int(size)]
            at = end + 2 + int(size)


def read_terms(options):
    """Pairs (label without the value, bytes) of private terms and of values in local files."""
    terms = []
    for path in options.terms:
        for number, line in enumerate(open(path, encoding="utf-8-sig"), 1):
            word = line.rstrip("\r\n").split("==>")[0]
            word = word[8:] if word.startswith("literal:") else word
            if word.strip() and not word.startswith("#"):
                if len(word.strip()) < 4:
                    raise NotChecked(f"{path} line {number}: terms need at least 4 characters")
                terms.append((f"term of line {number}", word.strip().replace("\\n", "\n").encode()))
    for path in options.values_from:
        for line in open(path, encoding="utf-8-sig", errors="replace"):
            found = re.match(r"\s*(?:export\s+)?([A-Za-z_][\w.-]*)\s*[=:]\s*(.*?)\s*$", line)
            if found:
                value = found.group(2).strip("\"'").encode()
                if len(value) >= 8 and not PLACEHOLDER.match(value) and (re.search(rb"\d", value) or len(value) > 15):
                    terms.append((f"value of {found.group(1)}", value))
    for path in options.data_from:
        data = open(path, "rb").read() if os.path.isfile(path) else git("show", path)
        text = data.decode("utf-8-sig", errors="replace")
        separator = max(",;\t|", key=text.splitlines()[0].count) if text.strip() else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=separator))
        for row in rows[1:501]:
            for column, cell in zip(rows[0], row):
                cell = cell.strip()
                if len(cell) >= 5 and (re.search(r"[^\W\d_]{3}", cell) or len(re.sub(r"\D", "", cell)) >= 7):
                    terms.append((f"column {column.strip()} of {path.rsplit('/', 1)[-1]}", cell.encode()))
        if len(rows) > 501:
            print(f"note  {path}: only the first 500 of {len(rows) - 1} rows are searched")
    if (options.terms or options.values_from or options.data_from) and not terms:
        raise NotChecked("no usable term or value in the given files")
    return list(dict.fromkeys(terms))


def forms(word):
    yield "", word
    yield " in UTF-16", word.decode().encode("utf-16-le")
    if len(word) >= 8:
        yield " in base64", base64.b64encode(word).rstrip(b"=")[:-1]
    quoted = urllib.parse.quote(word.decode(), safe="").encode()
    if quoted != word:
        yield " in URL form", quoted


def secrets(data):
    """Yield (level, kind, value)."""
    taken = []
    for kind, rule in STRONG:
        for found in rule.finditer(data):
            value = found.group(found.lastindex or 0)
            if not PLACEHOLDER.match(value):
                taken.append(found.span())
                yield "STOP", kind, value
    for found in ADDRESS.finditer(data):
        user, password, host = found.groups()
        if not PLACEHOLDER.match(password):
            local = user == password or host in (b"localhost", b"127.0.0.1", b"db", b"postgres", b"redis")
            taken.append(found.span())
            yield "check" if local else "STOP", "password in an address", password
    for found in ASSIGNED.finditer(data):
        value = next(g for g in found.groups() if g)
        if any(a < found.end() and found.start() < b for a, b in taken) or PLACEHOLDER.match(value):
            continue
        if re.search(rb"\d", value) and re.search(rb"[A-Za-z]", value) or len(set(value)) > 15 and found.group(3) is None:
            yield "check", "value assigned to a secret name", value


def folder_files():
    """Files a git add would take: changed or untracked, not ignored."""
    listed = git("ls-files", "-z", "--modified", "--others", "--exclude-standard") + git("diff", "--cached", "--name-only", "-z", check=False)
    return sorted({n.decode(errors="replace") for n in listed.split(b"\0") if n and os.path.isfile(n)})


def read_folder(names):
    for name in names:
        if os.path.getsize(name) > LARGE:
            yield name, "file", None
        else:
            with open(name, "rb") as f:
                yield name, "file", f.read()


def hidden(line, values):
    for number, value in values:
        line = re.sub(re.escape(value), b"[value %d]" % number, line, flags=re.I)
    return CODE.sub(b"[hidden]", line).decode(errors="replace")[:160]


def scan(options):
    top = git("rev-parse", "--show-toplevel", check=False).decode().strip()
    os.chdir(top or git("rev-parse", "--absolute-git-dir").decode().strip())
    if git("rev-parse", "--is-shallow-repository").strip() == b"true":
        raise NotChecked("shallow clone: most of the history is missing, run git fetch --unshallow")
    waiting = folder_files() if top else []
    if options.folder:
        paths, text = {n: n for n in waiting}, "changed and untracked files"
    else:
        listed, text = objects(options)
        paths = dict(listed)
    print(f"read      {text}")
    terms = [(label, way, value.lower(), word) for label, word in options.words for way, value in forms(word)]
    value_forms = {(word, way): value for _, word in options.words for way, value in forms(word)}
    finds, names, kept, types, closed, skipped, allowed, count = {}, [], {}, {}, set(), [], set(), 0

    def add(level, kind, value, name, way=""):
        find = finds.setdefault(value, {"level": "check", "kinds": [], "places": {}, "seen": set()})
        if level == "STOP":
            find["level"] = level
        if kind not in find["kinds"]:
            find["kinds"].append(kind)
        find["places"].setdefault(name, set()).add(way)

    for name, kind, data in read_folder(waiting) if options.folder else contents(list(paths)):
        path, types[name] = paths[name], kind
        count += 1
        base = path.rsplit("/", 1)[-1].lower()
        if path and any(fnmatch.fnmatch(path, x) for x in options.allow):
            allowed.add(path)
            continue
        if any(fnmatch.fnmatch(base, x) for x in NAMES) and not any(fnmatch.fnmatch(base, x) for x in HARMLESS):
            names.append(name)
        if any(fnmatch.fnmatch(base, x) for x in ARCHIVES):
            closed.add(path)
        if data is None:
            skipped.append(path or name[:10])
            continue
        if kind in ("commit", "tag") and not options.identities:
            data = re.sub(rb"(?m)^(?:author|committer|tagger) .*\n", b"", data, count=2)
        whole = data + b"\n" + path.encode() if path else data
        lower, before = whole.lower(), sum(len(f["places"]) for f in finds.values())
        for label, way, value, word in terms:
            if value in lower:
                exact = {whole[m.start():m.end()] for m in re.finditer(re.escape(value), lower)} if len(lower) == len(whole) else set()
                if way != " in base64" or value_forms[word, way] in exact:
                    add("STOP", label, word, name, way)
                    finds[word]["seen"] |= exact
        for level, what, value in secrets(data):
            add(level, what, value, name)
        if sum(len(f["places"]) for f in finds.values()) != before:
            kept[name] = data if options.context is not None else data[:8000]

    commits = f", {len(git('rev-list', '--all').splitlines())} commits" if options.refs else ""
    print(f"objects   {count} " + ("files" if options.folder else "files, commits and tags") + commits)

    tips = {}
    if (finds or names) and not options.folder:
        refs = git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags", "refs/remotes").decode().split()
        if len(refs) > 60:
            print(f"note  {len(refs)} branches and tags: \"now in\" looks only at HEAD")
        tops = {}
        for line in git("for-each-ref", "--format=%(objectname) %(*objectname) %(refname)", "refs/heads", "refs/tags", "refs/remotes").decode().splitlines():
            tops.setdefault(line.split()[-2], line.split()[-1])
        for ref in ["HEAD"] if len(refs) > 60 or not refs else tops.values():
            for line in git("ls-tree", "-r", ref, check=False).decode(errors="replace").splitlines():
                tips.setdefault(line.split()[2], []).append(re.sub("^refs/(heads|tags|remotes)/", "", ref))

    @functools.lru_cache(maxsize=None)
    def place(name, ways=("",)):
        kind = types[name]
        if kind == "file":
            return f"{name}, not in git yet"
        if kind in ("commit", "tag"):
            return f"message of the {kind} {name[:10]}"
        used, since = [], ""
        for line in git("-c", "core.quotePath=false", "log", "--all", "--reverse", "-m", "--no-renames", "--raw", "--no-abbrev", "--format=%h %as",
                        f"--find-object={name}").decode(errors="replace").splitlines():
            if line.startswith(":"):
                before, _, path = line.partition("\t")
                if before.split()[3] == name and path not in used:
                    used.append(path)
            else:
                since = since or re.sub(r"^(\w{7})\w*", r"\1", line)
        text = ", ".join(used) or paths[name] or "file no longer in any commit"
        text += f"  since {since}" if since else ""
        where = tips.get(name, [])
        text += f", now in {', '.join(where[:4])}{' ...' if len(where) > 4 else ''}" if where else ", only in the history"
        text += "".join("," + way for way in sorted(ways) if way)
        return text + (", binary: replacing text will not change it" if b"\0" in kept.get(name, b"")[:8000] else "")

    order = sorted(finds.items(), key=lambda x: x[1]["level"] != "STOP")
    numbers = {value: n for n, (value, _) in enumerate(order, 1)}
    masks = sorted(((n, v) for v, n in numbers.items()), key=lambda x: -len(x[1]))
    groups = {}
    for value, find in order:
        key = find["level"], tuple(find["kinds"]), tuple((n, tuple(sorted(w))) for n, w in find["places"].items())
        groups.setdefault(key, []).append(value)
    for (level, kinds, places), values in groups.items():
        size = f"{len(values[0])} characters" if len(values) == 1 else f"{len(values)} values"
        print(f"{level:<5} value {', '.join(str(numbers[v]) for v in values[:12])}{' ...' if len(values) > 12 else ''}: "
              f"{', '.join(kinds)}, {size}, in {len(places)} place(s)")
        for name, ways in places[:options.places]:
            print(f"        {place(name, ways)}")
            if options.context is not None and b"\0" not in kept[name][:8000]:
                text = hidden_lines(kept[name], values[0], masks, options.context)
                print("".join(f"          | {line}\n" for line in text), end="")
        if len(places) > options.places:
            print(f"        ... {len(places) - options.places} more")
    for name in names:
        print(f"check file name that often holds secrets or data\n        {place(name)}")
    if waiting and not options.folder:
        print(f"note  {len(waiting)} changed or untracked files not read, do not open them before --folder: {', '.join(waiting[:5])}")
    if closed:
        print(f"note  {len(closed)} archives or documents not opened: {', '.join(sorted(closed)[:5])}")
    if allowed:
        print(f"note  accepted by --allow, not read: {', '.join(sorted(allowed)[:8])}")
    if skipped:
        print(f"note  larger than {LARGE // 1_000_000} MB, not read: {', '.join(skipped[:5])}")
    if not options.terms and not options.data_from:
        print("note  no private words given (--terms, --data-from): personal data, customers and hosts were NOT searched")
    if options.write_replacements:
        write(options.write_replacements, numbers, finds, top)
    print(f"# to settle: {len(groups) + len(names)}")
    return bool(finds or names)


def hidden_lines(data, value, masks, around):
    start = data.lower().find(value.lower())
    if start < 0:
        return ["(encoded: not shown)"]
    # Hide first, on the whole text, so that a value on several lines never shows in part.
    before = data[:start].count(b"\n")
    last = before + value.count(b"\n")
    lines = data.split(b"\n")
    lines[before:last + 1] = [b"\n".join(lines[before:last + 1]).replace(b"\r", b"")]
    return [hidden(line, [(n, v.replace(b"\r", b"")) for n, v in masks]).replace("\n", " ") for line in lines[max(0, before - around):before + around + 1]]


def write(path, numbers, finds, top):
    folder = os.path.dirname(path)
    if top and os.path.commonpath([os.path.realpath(top), os.path.realpath(folder)]) == os.path.realpath(top):
        raise NotChecked("--write-replacements must be outside the repository")
    lines, left = [], 0
    for value, number in numbers.items():
        good = [v for v in sorted({value, *finds[value]["seen"]}) if not re.search(rb"[\n\0]|==>", v)]
        lines += [b"literal:" + v + b"==>REMOVED-" + str(number).encode() + b"\n" for v in good]
        left += not good
    lines.sort(key=len, reverse=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.writelines(lines)
    print(f"written   {len(lines)} lines in {path}: real values, delete it at the end")
    if left:
        print(f"note  {left} values on several lines (keys) not written: remove those files by path")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    for name in ("push", "refs", "folder", "everything"):
        what.add_argument("--" + name, action="store_true")
    parser.add_argument("--branch", default="HEAD", help="with --push: the branch to publish")
    parser.add_argument("--terms", action="append", default=[], metavar="FILE")
    parser.add_argument("--values-from", action="append", default=[], metavar="FILE")
    parser.add_argument("--data-from", action="append", default=[], metavar="CSV")
    parser.add_argument("--identities", action="store_true", help="also read author and committer")
    parser.add_argument("--allow", action="append", default=[], metavar="GLOB", help="path accepted as harmless, reported")
    parser.add_argument("--context", type=int, metavar="N", help="show N lines around each find, values hidden")
    parser.add_argument("--write-replacements", metavar="FILE")
    parser.add_argument("--places", type=int, default=5, metavar="N", help="places shown for each value")
    options = parser.parse_args()
    if options.write_replacements:
        options.write_replacements = os.path.abspath(options.write_replacements)
    try:
        options.words = read_terms(options)
        sys.exit(1 if scan(options) else 0)
    except (NotChecked, OSError, ValueError) as error:
        print(f"scan-history: not checked: {error}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
