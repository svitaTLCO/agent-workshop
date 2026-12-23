---
name: controlled-comparison
description: Compare two versions, configurations, models, prompts or methods with a fair, repeatable measurement and a rule fixed in advance. Use when claiming or checking that something became faster, slower, cheaper or better (build, test or CI time, latency, throughput, frame time, accuracy), or before choosing an option on such grounds. Do NOT use to find why something is slow (diagnose first), for pass/fail functional tests, or for a single measurement with nothing to compare.
license: Apache-2.0
---

# Controlled Comparison

Decide what would count as a difference before looking at the numbers. "Not shown" is a valid result, and often the right one.

Token budget: this file only. `scripts/ab.py` runs without being read (`--help`; Python 3.8+). Load `references/experiments.md` for models, prompts, classifiers or any score computed on a set of cases. Fill `templates/ab-report.md` when the result guides a decision or will be quoted later.

## Before measuring

1. **Write down** the question, the metric, the smallest difference that matters to the user (the threshold) and the number of rounds. If the user gave no threshold, propose one and say why. It does not change after the first result.
2. **Choose the situations that matter** and measure each one separately: first run and repeated run, empty and full cache, nothing changed and one file changed, small and real input. An average across them hides the answer; a cache measured only when full always wins.
3. **Same work on both sides.** Compare the actual results (files, rows, answers), not just the exit code or the printed text, also after the input changes. For a cache or an incremental step, read how it decides that nothing has changed (name, size, date, hash) and try a change that rule cannot see, plus the change users make most. A version that skips work or serves an old result is not faster, it is broken: report that first, then measure only the situations where the results match.
4. **Same conditions:** commit, input, window size, power supply, background load, settings. Give each side its own folder and cache, so that one does not warm up the other. If you may not touch the working folder, use copies and note their commits.
5. **Check the instrument:** run A against A. If it reports a difference, fix the measurement. If its interval is wider than your threshold, small differences cannot be decided here: quieter machine or more rounds, chosen now. When a trusted number exists, reproduce it first.

## Measure

6. **Alternate A and B in one session**, swapping who goes first. Never measure all of A and then all of B, and never compare with a number from another day: measure the "before" again.
   `ab.py --a "<current>" --b "<new>" --threshold <percent> [--prepare "<reset>"] [--same-output] --save <file>.json`
   `--prepare` restores the situation before every run, with `AB_SIDE` set to A or B. To empty a cache: `--prepare 'rm -rf "${AB_SIDE:?}/.cache"'`, in single quotes, or your own shell empties the variable first. On Windows the commands run in `cmd`: use `%AB_SIDE%`, or a small Python script. `--same-output` compares only what is printed.
   Values from another tool (frame time, tokens per second): `--metric`, or a file of pairs with `--data`.
7. **Run it once with the planned rounds.** Do not add rounds until the answer turns out right. If the spread is too large, find its cause or plan a larger number, start again from zero, and mention both attempts.
8. **Leave the machine to the test:** no other heavy work of yours in the meantime. If others are using it, wait; if you cannot, the note "machine not quiet" means that only differences much larger than that spread are safe, so say so; do not correct numbers by hand and do not drop "bad" rounds.

## Conclude

9. **Read the interval, not only the median.** Say "faster" only for the verdict that says it, for the situation measured, with the size and the interval. "Not shown" does not mean "equal"; only "no useful difference" does.
10. **Relate it to the use:** seconds saved per day, and what the new version costs (complexity, memory, a slower first run). A clear 30% of 40 ms may not matter.
11. **Keep** raw data, commands and conditions, including the attempts that showed nothing. Close programs and remove copies you made.

## Traps

| Where | Watch for |
|---|---|
| Graphics, browser | Hidden or resized windows pause or change the work; vertical sync hides differences; compare frame times, not frames per second |
| Local models | Prompt cache, layers on the GPU, output length, a laptop heating up: compare tokens per second at equal output |
| Database, network | The first query fills caches; other users change the load; agree on a limit for live systems |
| Builds, CI | Shared caches, parallel jobs, downloads; compare the whole job as well as the step |
| Very short commands | Start-up time covers the difference: repeat the work inside one process |

## When it goes wrong

- *The result is far from what you expected:* check that each side really loads its version (print version or commit) before believing it.
- *Conditions changed halfway:* discard both sides and repeat, "before" included.
- *A repeated run disagrees:* the difference is not established. Report both.

Example: "is the new parser faster?" → threshold 10%, 10 rounds, two situations → 40 small files: +2%, interval -6% to +9%, not shown; one 80 MB file: -34%, interval -37% to -31%, same rows → "faster on large files; no difference shown on small ones".

Quality gate: quote (1) question, threshold and rounds or cases as fixed before, (2) the check that both do the same work, (3) median, interval and verdict for each situation, or cases won and lost and the costly errors, (4) conditions and anything that disturbed the measurement. Without them write "not measured", not "seems faster".
