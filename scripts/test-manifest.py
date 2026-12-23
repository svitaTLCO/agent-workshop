#!/usr/bin/env python3
"""Regression test for skills/verify-delivered-artifact/scripts/manifest.py. Stdlib only."""
import io
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/verify-delivered-artifact/scripts/manifest.py"
PDF = b"%PDF-1.4\n\xff\xfe\n"
KEY = b"-----BEGIN " + b"PRIVATE KEY-----\n" + b"A" * 64
failed = 0


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def expect(name, args, code, *needles):
    global failed
    got, out = run(*args)
    if got != code or any(n not in out for n in needles):
        failed += 1
        print(f"FAIL: {name}: exit {got} (want {code}), want {needles}\n{out}")


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return path


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    src = d / "src"
    src.mkdir()
    (src / "a.pdf").write_bytes(PDF)
    (src / "main.py").write_bytes(b"print(1)\n")
    need = d / "need.txt"
    need.write_text("# run time\nmain.py\n*.pdf\n", encoding="utf-8")
    good = {"app-1/main.py": b"print(1)\n", "app-1/a.pdf": PDF}

    ok = make_zip(d / "ok.zip", good)
    expect("good zip", [ok, "--require", need, "--source", src], 0, "2 files", "0 failures", "sha256 ")
    expect("no list is reported", [ok], 0, "not checked: missing files")
    expect("missing", [make_zip(d / "m.zip", {"app-1/a.pdf": PDF}), "--require", need], 1, "FAIL  missing: main.py")
    expect("altered binary", [make_zip(d / "b.zip", {**good, "app-1/a.pdf": PDF.replace(b"\n", b"\r\n")}), "--source", src],
           1, "FAIL  differs from source: app-1/a.pdf")
    expect("altered text is a note", [make_zip(d / "t.zip", {**good, "app-1/main.py": b"print(2)\n"}), "--source", src],
           0, "note  differs from source: app-1/main.py")
    expect("line endings", [make_zip(d / "r.zip", {**good, "app-1/main.py": b"print(1)\r\n"}), "--source", src],
           0, "note  only line endings differ: app-1/main.py", "1 notes")
    env = make_zip(d / "e.zip", {**good, "app-1/.env": b"A=1", "app-1/.env.example": b"A="})
    expect("env file", [env], 1, "FAIL  forbidden: app-1/.env\n", "1 failures")
    expect("allowed by name", [env, "--allow", "app-1/.env"], 0, "0 failures")
    expect("private key, contents not printed", [make_zip(d / "k.zip", {"x/k.txt": KEY})], 1, "FAIL  private key: x/k.txt")
    expect("local path", [make_zip(d / "l.zip", {"x.map": b"/home/" + b"someone/app/x.ts"})], 0, "note  local path inside: x.map")
    expect("unsafe path", [make_zip(d / "u.zip", {"../x": b"1", "y": b"1"})], 1, "FAIL  unsafe path: ../x")
    expect("empty package", [make_zip(d / "0.zip", {})], 1, "FAIL  empty package")
    expect("folder", [src, "--require", need, "--list"], 0, "main.py", "2 files")

    with tarfile.open(d / "ok.tgz", "w:gz") as t:
        for name, data in good.items():
            info = tarfile.TarInfo("./" + name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
        link = tarfile.TarInfo("app-1/link")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        t.addfile(link)
    expect("tar", [d / "ok.tgz", "--require", need, "--source", src], 0, "note  link, not checked: app-1/link")

    broken = bytearray(ok.read_bytes())
    broken[broken.index(b"print(1)")] ^= 1
    (d / "c.zip").write_bytes(broken)
    expect("corrupt entry", [d / "c.zip"], 2, "ERROR")
    (d / "n.exe").write_bytes(b"MZ not an archive")
    expect("not an archive", [d / "n.exe"], 2, "ERROR")
    expect("missing package", [d / "none.zip"], 2, "ERROR")
    expect("missing source folder", [ok, "--source", d / "none"], 2, "ERROR")

if failed:
    sys.exit(f"test-manifest: {failed} failed")
print("test-manifest: all checks passed")
