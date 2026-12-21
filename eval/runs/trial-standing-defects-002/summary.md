# Run trial-standing-defects-002 (trial)

suite `84661047cbb8` (61 records, 6 in this run) - corpus `live` - R=5 - template T pinned in manifest

## azure (calls 30)

| scenario | kind | expected | verdict | k/R | status |
|---|---|---|---|---|---|
| scn-skill-creator-p1 | positive | skill-creator | skill-creator | 5/5 | OK |
| scn-skill-creator-p2 | positive | skill-creator | skill-creator | 5/5 | OK |
| scn-skill-creator-p3 | positive | skill-creator | skill-creator | 5/5 | OK |
| scn-template-p1 | positive | template-skill | template-skill | 5/5 | OK |
| scn-template-p2 | positive | template-skill | template-skill | 5/5 | OK |
| scn-template-p3 | positive | template-skill | template-skill | 5/5 | OK |

axes: accuracy positive: 6/6; prompt 30485 tok; completion 390 tok (reasoning 0); material 28175 tok (mean 939 per call)

Verdict = strict majority over repeats (>R/2); `!` = non-unanimous repeats (UNSTABLE); NO-MAJORITY = tie (no strict majority), including ties involving null.
material tokens = prompt_tokens - lane wrapper constant (manifest). Rescoring is deterministic over results.jsonl.
