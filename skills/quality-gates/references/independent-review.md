# Independent review

Load when rung 6 of the ladder asks for it. One pass by a reviewer who did not write it; the evidence decides, not the reviewer.

## Ask

1. Start when the work is complete and its own checks are green. Fix first the defects you already see against the requirements.
2. Use a fresh agent or a person. Give the requirements and the finished product (diff, package, how to run it). Leave out your conclusions, doubts and explanations: they steer the review. The reviewer changes nothing in the project and runs experiments on a copy. Without a reviewer, reread it yourself later from the requirements, and say it was not independent.
3. Ask for findings in this form, dropping any that has no condition, plus a separate list of what the requirements leave undefined and what could not be checked:

   ```markdown
   - **Where:** <file:line or screen>
   - **When:** <input or state that triggers it>
   - **Effect:** <what goes wrong, for whom>
   - **Reproduce:** <command or steps, expected and actual result>
   ```

## Judge

4. Merge findings with the same cause before touching anything: ten failures can have three causes.
5. **Try to disprove each one** by running its case. Reviewers are wrong too. For a severe finding, or one whose fix is risky, get a second confirmation by another route: for duplicates, reproduce the case and also look for the missing constraint.
6. Before trusting a check that says "fine", see it reject a case that is wrong on purpose.
7. Give every finding one final state, with the proof: `disproved`, or confirmed and then `fixed`, `accepted` (by whom) or `open`.

## Close

8. Fix what is confirmed and in scope. List the rest without widening the work; an open finding stays written where the project tracks work; with no such place, put it in the answer and say it is recorded nowhere else.
9. Rerun the affected checks and reread the fixes as new code: fixes made after a review are a common source of defects. If they rewrote a large part, ask the user whether to review that part again, or state that it had no independent check.
10. If files changed meanwhile through another session, reread them before editing.

*Reviewer and author disagree:* a test decides. If none is possible, show both positions to the user.

Report: findings received, then disproved, fixed, accepted, open; undefined requirements; what was not checked.
