#!/usr/bin/env python3
"""Regression test for skills/controlled-comparison/scripts/ab.py."""
import json
import os
import subprocess
import sys
import tempfile
import time

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "controlled-comparison", "scripts", "ab.py")
PYTHON = f'"{sys.executable}"'
failed = 0


def check(name, code, texts, *arguments):
    global failed
    result = subprocess.run([sys.executable, TOOL, "--threshold", "5", *arguments], capture_output=True, text=True)
    output = result.stdout + result.stderr
    if code not in (None, result.returncode) or any(text not in output for text in texts):
        failed += 1
        print(f"FAIL: {name}: exit {result.returncode} instead of {code}, expected {texts}\n{output}", file=sys.stderr)
    return output


with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)

    def pairs(rows, header="first,a,b"):
        with open("pairs.csv", "w", encoding="utf-8") as f:
            f.write("\n".join([header, *rows]) + "\n")
        return "--data", "pairs.csv"

    def series(factors):
        return pairs([f"{'ab'[i % 2]},{100 + i},{(100 + i) * x}" for i, x in enumerate(factors)])

    slower = [1.2, 1.25, 1.18, 1.22, 1.3, 1.21, 1.19, 1.24, 1.2, 1.23]
    check("slower", 0, ["VERDICT  B is slower", "in both orders"], *series(slower))
    check("shown, size uncertain", 0, ["VERDICT  B is slower", "may be below 5%"], *series(
        [1.02, 1.03, 1.2, 1.15, 1.18, 1.3, 1.12, 1.25, 1.1, 1.2]))
    check("faster", 0, ["VERDICT  B is faster"], *series([1 / x for x in slower]))
    check("higher is better", 0, ["VERDICT  B is better"], *series(slower), "--higher-is-better")
    check("one outlier does not decide", 1, ["VERDICT  not shown"], *series([1, 0.97, 1.02, 9, 0.99, 1.01, 1.08, 0.98, 0.9, 1.03]))
    check("no useful difference", 0, ["VERDICT  no useful difference"], *series([1.01, 1.02, 0.99, 1, 1.01, 1.02, 1, 0.99, 1.01, 1]))
    check("too small to matter", 1, ["VERDICT  not shown", "around or below"], *series([1.03, 1.04, 1.02, 1.03, 1.06, 1.03, 1.02, 1.04, 1.06, 1.03]))
    check("only an order effect", 1, ["VERDICT  not shown"], *series([1.3, 0.8] * 5))
    check("order effect hidden in the median", 1, ["direction changes with the order"], *pairs(
        [f"a,100,{x}" for x in (120, 121, 122, 123, 124, 125, 126, 127, 128)] + ["b,100,98"]))
    check("order unknown", 0, ["order was not alternated or not recorded"], *pairs([f"10,{x}" for x in (12, 13, 12.5, 12.1, 12.2, 12.4)], "a,b"))
    check("too few rounds", 2, ["fewer than 6 rounds"], *series(slower[:5]))
    check("zero is not a time", 2, ["above zero"], *series([1, 1, 1, 1, 1, 0]))
    check("bad file", 2, ["cannot read"], *pairs(["x,y"], "a,b"))

    check("cases won", 0, ["VERDICT  B is better", "p = 0.0312"], "--wins", "6", "0")
    check("cases lost", 0, ["VERDICT  B is worse"], "--wins", "1", "12")
    check("few cases", 1, ["VERDICT  not shown", "p = 0.227"], "--wins", "8", "3")
    check("no different case", 1, ["VERDICT  not shown", "p = 1"], "--wins", "0", "0")

    def python(code):
        return f'{PYTHON} -c "{code}"'

    quick = python("import time; time.sleep(0.05); print('done')")
    slow = python("import time; time.sleep(0.65); print('done')")
    output = check("real delay", 0, ["VERDICT  B is slower"], "--a", quick, "--b", slow, "--rounds", "6", "--same-output",
                   "--save", "run.json")
    if os.path.exists("run.json"):
        with open("run.json", encoding="utf-8") as f:
            saved = json.load(f)
        if len(saved["rounds"]) != 6 or [r["first"] for r in saved["rounds"]] != list("ababab") or not saved["conditions"]["system"]:
            failed += 1
            print(f"FAIL: saved data incomplete: {saved}", file=sys.stderr)
    else:
        failed += 1
        print(f"FAIL: nothing saved\n{output}", file=sys.stderr)
    check("never overwrites", 2, ["run.json exists"], "--a", quick, "--b", quick, "--save", "run.json")
    metric = python("import os; print('fps:', 60 if os.environ['AB_SIDE'] == 'A' else 90)")
    check("metric", 0, ["VERDICT  B is better", "outputs differ"], "--a", metric, "--b", metric, "--rounds", "6",
          "--metric", "fps: ([0-9.]+)", "--higher-is-better")
    check("metric missing", 2, ["found nothing"], "--a", quick, "--b", quick, "--metric", "fps: ([0-9.]+)")
    check("different work", 2, ["do not print the same output"], "--a", metric, "--b", metric, "--rounds", "6", "--same-output")
    check("a failure is not a fast run", 2, ["B failed with exit 3"], "--a", quick, "--b", python("raise SystemExit(3)"))
    count = python("open('count', 'a').write('x')")
    check("prepare", None, ["VERDICT"], "--a", quick, "--b", quick, "--rounds", "6", "--prepare", count, "--threshold", "0.0001")
    if os.path.getsize("count") != 14:
        failed += 1
        print("FAIL: --prepare must run before each of the 14 measurements", file=sys.stderr)
    start = time.time()
    check("timeout", 2, ["B went over 1 s"], "--a", quick, "--b", python("import time; time.sleep(20)"), "--timeout", "1")
    if time.time() - start > 15:
        failed += 1
        print("FAIL: the timeout does not stop the command", file=sys.stderr)
    os.chdir("/")

if failed:
    sys.exit(f"test-ab: {failed} failed")
print("test-ab: all checks passed")
