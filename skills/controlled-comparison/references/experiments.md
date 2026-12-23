# Experiments on models, prompts and methods

Load when the result is a score over a set of cases: accuracy, preference, error rate, cost per task.

Steps 4 to 6 of `SKILL.md` and the rounds of `ab.py` are for quantities that vary (time, tokens, a model's answers). For a deterministic program scored on cases, two identical runs are enough: cases won and lost take the place of median and interval.

## Before the first call

1. **Write a one-page protocol** and do not edit it afterwards: hypothesis, versions compared, cases, metric, threshold, number of repetitions, what result would prove the idea wrong, when to stop, spending limit. Reading the code and the development cases first is fine: say that you did. Record a hash of the cases and of the prompts.
2. **Split the cases.** Development cases may be read and used to improve. Final cases are used once, at the end, for the version already chosen. Do not open them for a version that development has already disproved, or when they are too few to decide. If somebody tuned on them, they are development cases now: say so and find new ones.
3. **Look for leaks:** examples, rules or word lists in the new version that come from the cases it is scored on; the same text in both sets. Counting identical texts by program, without reading or scoring them, does not use up the final cases. Remove the duplicates.
   Then test generalization: score again without the cases the new version contains, and on the same cases reworded. An advantage that disappears was memory.
4. **When errors cost differently,** set a rule for the costly one (for example "no more urgent cases missed than today") beside the total.
5. **Expected outcome for every case**, including those that must fail or be refused. Check a sample by hand: wrong labels limit every version.

## Run

6. Same cases, same settings, same day for both. Alternate the calls. Record model version, temperature, tokens, errors and refusals.
7. A failed call is a result: count it. Do not retry only one side.
8. Repeat when the answer varies between runs, and report the variation.

## Judge

9. **Compare case by case.** Count the cases where only A is right and those where only B is right; the others say nothing about the difference. With few of them the result is "not shown": 6 to 0 is about the least that supports a claim (p = 0.03, sign test), 8 to 3 does not (p = 0.23).
   `ab.py --wins <only new right> <only old right>` computes it. On cases used to build a version the number proves nothing, however small.
10. **An automatic judge is part of the experiment.** Try it on cases with a known answer, hide which version wrote what, swap the order, and state its error rate.
11. Look at what the new version breaks, by type of case, even when the total improves.
12. **After a failure**, repeat only if something has changed, and write what. Thresholds stay. Several variants tried: report how many, because the best of ten looks good by chance.
13. Keep null results and discarded runs with the reason.

In the final answer include: protocol fixed before, score on development and final cases kept apart, cases won and lost, cost, and what the result does not cover.
