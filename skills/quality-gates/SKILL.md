---
name: quality-gates
description: Apply the definition of done and verification ladder to finished or proposed work. Use when asked to verify, gate, or accept a change before it is pushed or merged, or when output quality is in doubt.
license: Apache-2.0
---

# Quality Gates

Token budget: this file only (~40 lines). Load task-specific skills on demand, not upfront; `references/independent-review.md` only when rung 6 asks for it.

## Ladder (in order; skip a rung that doesn't apply)

Work already finished by someone else: rungs 1, 4 and 6 first, then 3-5 for each fix.

1. **Acceptance first.** One sentence of done + observable checks. Ambiguous? Ask one focused question, else state the conservative assumption.
2. **Reproduce / baseline.** Bugs: steps + expected vs observed + evidence. Features: smallest scope that satisfies acceptance.
3. **Edit small.** One coherent change; match repo conventions; no unrelated refactors.
4. **Prove by running:**
   - focused test for the changed path,
   - lint/type/build on the affected path,
   - broader suite only with wider blast radius,
   - a new test or check: see it fail once without the change, or on a case that is wrong on purpose.
5. **Report evidence.** Commands + outcomes; label pre-existing failures; never "should work".
6. **Adversarial pass.** Reread the diff for secrets, error/cleanup paths, compat, accidental files, weak tests. If the change touches data, security or production, spans several components, or goes to a customer, also run one independent review: `references/independent-review.md`.

Quality gate: all applicable rungs green with quoted evidence. Otherwise the task is not done.
