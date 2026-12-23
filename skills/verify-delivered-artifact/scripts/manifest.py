#!/usr/bin/env python3
"""List and check the contents of a package (folder, tar, or any ZIP-based format).

Exit 0: no failure. Exit 1: at least one FAIL line. Exit 2: cannot read the input.
Reads archives without extracting them and never prints file contents. Stdlib only.
"""
import argparse
import fnmatch
import hashlib
import re
import stat
import sys
import tarfile
import zipfile
import zlib
from pathlib import Path

FORBIDDEN = [".env", ".env.*", ".git", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519", "id_ecdsa",
             "*.pfx", "*.p12", "*.jks", "*.keystore", "*.log"]
HARMLESS = [".env.example", ".env.sample", ".env.template", ".env.dist"]
PRIVATE_KEY = re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----\s+[A-Za-z0-9+/]{16}")
LOCAL_PATH = re.compile(rb"(?:/home/|/Users/|[A-Za-z]:\\{1,2}Users\\{1,2})[A-Za-z0-9._-]+[/\\]")


def entries(target):
    """Yield (path, content); content is None for a link."""
    if target.is_dir():
        for p in sorted(target.rglob("*")):
            if p.is_symlink():
                yield p.relative_to(target).as_posix(), None
            elif p.is_file():
                yield p.relative_to(target).as_posix(), p.read_bytes()
    elif zipfile.is_zipfile(target):
        with zipfile.ZipFile(target) as z:
            for i in z.infolist():
                if stat.S_ISLNK(i.external_attr >> 16):
                    yield i.filename, None
                elif not i.is_dir():
                    yield i.filename, z.read(i)
    else:
        with tarfile.open(target) as t:
            for m in t:
                if m.isfile():
                    yield m.name[2:] if m.name.startswith("./") else m.name, t.extractfile(m).read()
                elif m.issym() or m.islnk():
                    yield m.name, None


def is_text(data):
    try:
        data.decode("utf-8")
        return b"\0" not in data
    except UnicodeDecodeError:
        return False


def matches(path, patterns):
    return any(fnmatch.fnmatchcase(path, p) for p in patterns)


def check(files, required, source, allow):
    """Return (failures, notes) as lists of (label, path)."""
    fail, note = [], []
    tops = {p.split("/")[0] for p in files}
    # Many archives wrap everything in one folder: accept paths with or without it.
    root = tops.pop() + "/" if len(tops) == 1 and all("/" in p for p in files) else ""
    inner = {p[len(root):]: p for p in files}
    for pattern in required:
        if not any(matches(p, [pattern]) for p in (*files, *inner)):
            fail.append(("missing", pattern))
    for rel, path in inner.items():
        data, parts = files[path], path.split("/")
        if path.startswith("/") or "\\" in path or ".." in parts or re.match(r"[A-Za-z]:", path):
            fail.append(("unsafe path", path))
        if any(matches(x, FORBIDDEN) and not matches(x, HARMLESS) for x in parts):
            fail.append(("forbidden", path))
        if data is None:
            note.append(("link, not checked", path))
            continue
        if PRIVATE_KEY.search(data):
            fail.append(("private key", path))
        if LOCAL_PATH.search(data):
            note.append(("local path inside", path))
        original = source / rel if source else None
        if original and ".." not in parts and original.is_file():
            before = original.read_bytes()
            if before != data and not is_text(before):
                fail.append(("differs from source", path))
            elif before.replace(b"\r\n", b"\n") != data.replace(b"\r\n", b"\n"):
                note.append(("differs from source", path))
            elif before != data:
                note.append(("only line endings differ", path))
    return [x for x in fail if not matches(x[1], allow)], note


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("package", type=Path)
    ap.add_argument("--require", type=Path, metavar="FILE", help="paths or globs that must be present, one per line, # for comments")
    ap.add_argument("--source", type=Path, metavar="DIR", help="clean copy of the sources to compare files with the same path")
    ap.add_argument("--allow", action="append", default=[], metavar="GLOB", help="accept failures on this path; repeatable")
    ap.add_argument("--list", action="store_true", help="print SHA-256, size and path of every file")
    a = ap.parse_args()
    try:
        required = []
        if a.require:
            lines = (x.strip() for x in a.require.read_text(encoding="utf-8-sig").splitlines())
            required = [x for x in lines if x and not x.startswith("#")]
        if a.source and not a.source.is_dir():
            raise OSError(f"not a folder: {a.source}")
        files, repeated = {}, []
        for path, data in entries(a.package):
            if path in files:
                repeated.append(("duplicate entry", path))
            files[path] = data
        digest = None if a.package.is_dir() else hashlib.sha256(a.package.read_bytes()).hexdigest()
    except (OSError, EOFError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, zlib.error) as e:
        print(f"ERROR: {a.package}: {e}", file=sys.stderr)
        return 2
    if a.list:
        for path, data in files.items():
            print(f"{hashlib.sha256(data).hexdigest()} {len(data):>10} {path}" if data is not None else f"{'link':<64} {'-':>10} {path}")
    fail, note = check(files, required, a.source, a.allow)
    fail += repeated
    if not files:
        fail.append(("empty package", str(a.package)))
    for label, path in note:
        print(f"note  {label}: {path}")
    for label, path in fail:
        print(f"FAIL  {label}: {path}")
    print(f"{len(files)} files, {sum(len(d or b'') for d in files.values())} bytes, {len(fail)} failures, {len(note)} notes")
    if not required:
        print("not checked: missing files (no --require list)")
    if digest:
        print(f"sha256 {digest}  {a.package.name}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
