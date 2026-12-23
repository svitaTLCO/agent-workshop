#!/usr/bin/env python3
"""Time two commands in alternation and say whether a difference is shown.

  ab.py --a "CMD" --b "CMD" --threshold 5            wall time, 10 rounds, order swapped every round
  ab.py --a "CMD" --b "CMD" --metric "fps: ([0-9.]+)" --higher-is-better
  ab.py --data pairs.csv --threshold 5               values measured elsewhere: columns a,b and optionally first (a or b)
  ab.py --wins 8 3                                   right or wrong on the same cases: cases only B got right, only A

Commands run through the system shell, in the current folder, with AB_SIDE=A or B in the environment.
--prepare runs untimed before every measurement (empty or fill a cache, reset a file), with the same AB_SIDE.
The verdict compares A and B inside each round, so a slow drift of the machine weighs on both.
Verdicts: "B is faster/slower" (or better/worse), "no useful difference" (the whole interval is inside the
threshold), "not shown". Exit: 0 one of the first two, 1 not shown, 2 not measured.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import platform
import re
import signal
import statistics
import subprocess
import sys
import time


def die(message):
    print(f"ab: {message}", file=sys.stderr)
    sys.exit(2)


def kill_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def run(command, side, timeout):
    """Seconds and standard output. A failed run stops everything: failing early looks fast."""
    environment = dict(os.environ, AB_SIDE=side)
    start = time.perf_counter()
    process = subprocess.Popen(command, shell=True, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=os.name != "nt")
    try:
        output, errors = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        die(f"{side} went over {timeout:g} s: {command}")
    except KeyboardInterrupt:
        kill_tree(process)
        die("interrupted")
    seconds = time.perf_counter() - start
    if process.returncode:
        tail = errors.decode(errors="replace").strip()[-400:]
        die(f"{side} failed with exit {process.returncode}: {command}\n{tail}")
    return seconds, output


def reference():
    """A fixed piece of work: its spread says how quiet the machine is."""
    start = time.perf_counter()
    total = 0
    for i in range(400_000):
        total += i * i
    return time.perf_counter() - start


def on_battery():
    if os.name == "nt":
        import ctypes
        status = (ctypes.c_ubyte * 12)()
        if ctypes.windll.kernel32.GetSystemPowerStatus(status):
            return {0: True, 1: False}.get(status[0])
        return None
    base = "/sys/class/power_supply"
    states = []
    for name in os.listdir(base) if os.path.isdir(base) else []:
        try:
            with open(f"{base}/{name}/online") as f:
                states.append(f.read().strip() == "1")
        except OSError:
            continue
    return not any(states) if states else None


def conditions():
    commit = subprocess.run("git describe --always --dirty", shell=True, capture_output=True, text=True).stdout.strip()
    load = [round(x, 2) for x in os.getloadavg()] if hasattr(os, "getloadavg") else None
    return {"when": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "system": platform.platform(),
            "processors": os.cpu_count(), "load": load, "on_battery": on_battery(), "folder": os.getcwd(),
            "commit": commit or None}


def interval(ratios):
    """Interval for the median with at least 95% coverage, from ranks only: no assumption on the shape of the data."""
    n = len(ratios)
    tail, k = 0.0, 0
    while tail + math.comb(n, k) / 2 ** n <= 0.025:
        tail += math.comb(n, k) / 2 ** n
        k += 1
    ordered = sorted(ratios)
    return ordered[k - 1], ordered[n - k]


def judge(rounds, threshold, higher_is_better):
    if len(rounds) < 6:
        die("fewer than 6 rounds cannot support a conclusion")
    if any(not (math.isfinite(r[s]) and r[s] > 0) for r in rounds for s in "ab"):
        die("every value must be a number above zero")
    ratios = [r["b"] / r["a"] for r in rounds]
    middle = statistics.median(ratios)
    low, high = interval(ratios)
    limit = 1 + threshold / 100
    by_order = {f: statistics.median(x) for f in "ab" if (x := [q for q, r in zip(ratios, rounds) if r.get("first") == f])}
    up, down = ("better", "worse") if higher_is_better else ("slower", "faster")
    if 1 / limit < low and high < limit:
        verdict, reason = "no useful difference", f"the whole interval is within {threshold:g}%"
    elif low <= 1 <= high:
        verdict, reason = "not shown", "the interval includes no difference at all"
    elif 1 / limit < middle < limit:
        verdict, reason = "not shown", f"there is a difference, but its size is around or below the {threshold:g}% that matters"
    elif len({m > 1 for m in by_order.values()}) > 1:
        verdict, reason = "not shown", "the direction changes with the order"
    else:
        verdict = f"B is {up if middle > 1 else down}"
        reason = "the interval excludes no difference" + (", in both orders" if len(by_order) > 1 else "; order not checked")
        if 1 / limit < (low if middle > 1 else high) < limit:
            reason += f", but the size may be below {threshold:g}%"
    return {"verdict": verdict, "reason": reason, "ratio": middle, "interval": [low, high], "ratio_by_first": by_order}


def judge_wins(b, a):
    """Two-sided sign test on the cases where only one version is right."""
    if a < 0 or b < 0:
        die("--wins needs two counts")
    n = a + b
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(max(a, b), n + 1)) / 2 ** n)
    verdict = "not shown" if p > 0.05 else "B is better" if b > a else "B is worse"
    print(f"only B right {b}, only A right {a}, p = {p:.3g}")
    print("note  valid only on cases that nobody used to build or tune either version")
    print(f"VERDICT  {verdict}")
    sys.exit(1 if verdict == "not shown" else 0)


def spread(values):
    low, middle, high = statistics.quantiles(values, n=4, method="inclusive")
    return {"median": middle, "q1": low, "q3": high, "min": min(values), "max": max(values)}


def percent(ratio):
    return f"{(ratio - 1) * 100:+.1f}%"


def report(result, unit):
    for side in "ab":
        s = result[side]
        print(f"{side.upper()}  median {s['median']:.4g}{unit}  middle half {s['q1']:.4g}-{s['q3']:.4g}  "
              f"all {s['min']:.4g}-{s['max']:.4g}")
    low, high = result["interval"]
    print(f"B against A  {percent(result['ratio'])}, interval {percent(low)} to {percent(high)}, "
          f"{len(result['rounds'])} rounds, threshold {result['threshold']:g}%")
    for first, ratio in result["ratio_by_first"].items():
        print(f"  with {first.upper()} first  {percent(ratio)}")
    for text in result["notes"]:
        print(f"note  {text}")
    print(f"VERDICT  {result['verdict']}: {result['reason']}")


def measure(options):
    pattern = re.compile(options.metric) if options.metric else None
    if pattern and pattern.groups != 1:
        die("--metric needs exactly one group, around the number")
    outputs = {"a": set(), "b": set()}

    def one(side):
        if options.prepare:
            run(options.prepare, side.upper(), options.timeout)
        seconds, output = run(getattr(options, side), side.upper(), options.timeout)
        outputs[side].add(hashlib.sha256(output).hexdigest())
        if not pattern:
            return seconds
        found = pattern.findall(output.decode(errors="replace"))
        if not found:
            die(f"--metric found nothing in the output of {side.upper()}")
        return float(found[-1])

    start = time.perf_counter()
    first_runs = {side: [one(side) for _ in range(options.warmup)] for side in "ab"}
    if options.warmup:
        each = (time.perf_counter() - start) / options.warmup
        print(f"ab: about {each * options.rounds:.0f} s for {options.rounds} rounds", file=sys.stderr)
    rounds, quiet = [], []
    for number in range(options.rounds):
        quiet.append(reference())
        first = "ab"[number % 2]
        row = {"first": first}
        for side in (first, "ba"[number % 2]):
            row[side] = one(side)
        rounds.append(row)

    notes = []
    busy = spread(quiet)
    if busy["q3"] > busy["q1"] * 1.1:
        notes.append(f"machine not quiet: a fixed loop varied by {percent(busy['q3'] / busy['q1'])} between rounds")
    same = outputs["a"] == outputs["b"] and len(outputs["a"]) == 1
    if options.same_output and not same:
        die("A and B do not print the same output: they are not doing the same work")
    if not same:
        notes.append("the outputs differ: check that both do the same work")
    if options.warmup:
        notes.append("left out, first runs: " + ", ".join(f"{s.upper()} {first_runs[s][0]:.4g}" for s in "ab"))
    return rounds, {"first_runs": first_runs, "reference_seconds": quiet, "same_output": same}, notes


def read_pairs(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        rounds = [{"a": float(r["a"]), "b": float(r["b"]), **({"first": r["first"].strip().lower()} if r.get("first") else {})}
                  for r in rows]
    except (OSError, KeyError, TypeError, ValueError) as error:
        die(f"cannot read {path}: {error!r}")
    notes = []
    if len({r.get("first") for r in rounds}) < 2:
        notes.append("the order was not alternated or not recorded: a drift of the machine can look like a difference")
    return rounds, {"data": path}, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--a", metavar="CMD", help="the current version")
    parser.add_argument("--b", metavar="CMD", help="the new version")
    parser.add_argument("--data", metavar="CSV", help="judge values already measured in pairs")
    parser.add_argument("--wins", nargs=2, type=int, metavar=("B", "A"), help="judge counts of cases won, no other option")
    parser.add_argument("--threshold", type=float, metavar="PERCENT", help="smallest difference that matters")
    parser.add_argument("--rounds", type=int, default=10, help="at least 6 (default 10)")
    parser.add_argument("--warmup", type=int, default=1, help="runs per side left out (default 1)")
    parser.add_argument("--metric", metavar="REGEX", help="read the value from the output instead of timing")
    parser.add_argument("--higher-is-better", action="store_true")
    parser.add_argument("--prepare", metavar="CMD", help="run untimed before every measurement")
    parser.add_argument("--same-output", action="store_true", help="stop if A and B print different output; files they write are not compared")
    parser.add_argument("--timeout", type=float, default=600, metavar="SECONDS", help="for one run (default 600)")
    parser.add_argument("--save", metavar="JSON", help="write raw values and conditions; never overwrites")
    options = parser.parse_args()
    if options.wins:
        judge_wins(*options.wins)
    if options.threshold is None:
        parser.error("--threshold is required: decide it before measuring")
    if bool(options.data) == bool(options.a and options.b) or (options.data and (options.a or options.b)):
        parser.error("give --a and --b, or --data")
    if options.threshold <= 0 or options.warmup < 0:
        parser.error("--threshold must be above 0 and --warmup not negative")
    if not options.data and options.rounds < 6:
        parser.error("at least 6 rounds")
    if options.save and os.path.exists(options.save):
        die(f"{options.save} exists: keep it and choose another name")

    before = None if options.data else conditions()
    rounds, extra, notes = read_pairs(options.data) if options.data else measure(options)
    if before and before["on_battery"]:
        notes.append("running on battery: speed may be limited")
    result = {"question": {"a": options.a, "b": options.b, "metric": options.metric or "seconds", "prepare": options.prepare,
                           "higher_is_better": options.higher_is_better},
              "threshold": options.threshold, "conditions": before, **judge(rounds, options.threshold, options.higher_is_better),
              "a": spread([r["a"] for r in rounds]), "b": spread([r["b"] for r in rounds]), "notes": notes,
              "rounds": rounds, **extra}
    if options.save:
        with open(options.save, "x", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
    report(result, "" if options.metric or options.data else " s")
    sys.exit(1 if result["verdict"] == "not shown" else 0)


if __name__ == "__main__":
    main()
