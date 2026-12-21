# Run trial-repo-review-desc-002 (trial)

suite `84661047cbb8` (61 records, 7 in this run) - corpus `live` - R=5 - template T pinned in manifest

## azure (calls 35)

| scenario | kind | expected | verdict | k/R | status |
|---|---|---|---|---|---|
| scn-repo-review-p1 | positive | repo-review | repo-review | 5/5 | OK |
| scn-repo-review-p2 | positive | repo-review | repo-review | 5/5 | OK |
| scn-repo-review-p3 | positive | repo-review | repo-review | 5/5 | OK |
| scn-nm9 | near-miss | repo-review | repo-review | 5/5 | OK |
| scn-ctl4 | control | (none) | (none) | 5/5 | OK |
| scn-ctl5 | control | (none) | (none) | 5/5 | OK |
| scn-ctl7 | control | (none) | (none) | 5/5 | OK |

axes: accuracy control: 3/3 / near-miss: 1/1 / positive: 3/3; prompt 33665 tok; completion 405 tok (reasoning 0); material 30970 tok (mean 885 per call)

Verdict = strict majority over repeats (>R/2); `!` = non-unanimous repeats (UNSTABLE); NO-MAJORITY = tie (no strict majority), including ties involving null.
material tokens = prompt_tokens - lane wrapper constant (manifest). Rescoring is deterministic over results.jsonl.
