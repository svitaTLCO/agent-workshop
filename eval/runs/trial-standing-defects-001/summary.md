# Run trial-standing-defects-001 (trial)

suite `84661047cbb8` (61 records, 14 in this run) - corpus `live` - R=5 - template T pinned in manifest

## azure (calls 70)

| scenario | kind | expected | verdict | k/R | status |
|---|---|---|---|---|---|
| scn-quality-gates-p1 | positive | quality-gates | quality-gates | 5/5 | OK |
| scn-quality-gates-p2 | positive | quality-gates | quality-gates | 5/5 | OK |
| scn-quality-gates-p3 | positive | quality-gates | quality-gates | 5/5 | OK |
| scn-skill-creator-p1 | positive | skill-creator | skill-creator | 5/5 | OK |
| scn-skill-creator-p2 | positive | skill-creator | template-skill | 5/5 | MISS |
| scn-skill-creator-p3 | positive | skill-creator | skill-creator | 5/5 | OK |
| scn-template-p1 | positive | template-skill | template-skill | 5/5 | OK |
| scn-template-p2 | positive | template-skill | template-skill | 5/5 | OK |
| scn-template-p3 | positive | template-skill | template-skill | 5/5 | OK |
| scn-repo-review-p3 | positive | repo-review | repo-review | 5/5 | OK |
| scn-nm7 | near-miss | (none) | (none) | 5/5 | OK |
| scn-nm8 | near-miss | quality-gates | quality-gates | 5/5 | OK |
| scn-nm9 | near-miss | repo-review | repo-review | 5/5 | OK |
| scn-ctl1 | control | (none) | (none) | 5/5 | OK |

axes: accuracy control: 1/1 / near-miss: 3/3 / positive: 9/10; prompt 70305 tok; completion 880 tok (reasoning 0); material 64915 tok (mean 927 per call)

Verdict = strict majority over repeats (>R/2); `!` = non-unanimous repeats (UNSTABLE); NO-MAJORITY = tie (no strict majority), including ties involving null.
material tokens = prompt_tokens - lane wrapper constant (manifest). Rescoring is deterministic over results.jsonl.
