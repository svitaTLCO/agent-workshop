# Run trial-repo-review-desc-001 (trial)

suite `84661047cbb8` (61 records, 19 in this run) - corpus `live` - R=5 - template T pinned in manifest

## azure (calls 95)

| scenario | kind | expected | verdict | k/R | status |
|---|---|---|---|---|---|
| scn-repo-review-p1 | positive | repo-review | repo-review | 5/5 | OK |
| scn-repo-review-p2 | positive | repo-review | repo-review | 5/5 | OK |
| scn-repo-review-p3 | positive | repo-review | repo-review | 5/5 | OK |
| scn-nm1 | near-miss | env-windows | env-windows | 5/5 | OK |
| scn-nm2 | near-miss | local-models | local-models | 5/5 | OK |
| scn-nm3 | near-miss | env-linux | env-linux | 5/5 | OK |
| scn-nm4 | near-miss | agent-onboard | agent-onboard | 5/5 | OK |
| scn-nm5 | near-miss | mcp-essentials | mcp-essentials | 5/5 | OK |
| scn-nm6 | near-miss | context-diet | context-diet | 5/5 | OK |
| scn-nm7 | near-miss | (none) | quality-gates | 5/5 | MISS |
| scn-nm8 | near-miss | quality-gates | quality-gates | 5/5 | OK |
| scn-nm9 | near-miss | repo-review | repo-review | 5/5 | OK |
| scn-ctl1 | control | (none) | quality-gates | 5/5 | MISS |
| scn-ctl2 | control | (none) | (none) | 5/5 | OK |
| scn-ctl3 | control | (none) | (none) | 5/5 | OK |
| scn-ctl4 | control | (none) | repo-review | 5/5 | MISS |
| scn-ctl5 | control | (none) | mcp-essentials! | 3/5 | MISS |
| scn-ctl6 | control | (none) | (none) | 5/5 | OK |
| scn-ctl7 | control | (none) | (none) | 5/5 | OK |

axes: accuracy control: 4/7 / near-miss: 8/9 / positive: 3/3; prompt 90400 tok; completion 1177 tok (reasoning 0); material 83085 tok (mean 875 per call)

Verdict = strict majority over repeats (>R/2); `!` = non-unanimous repeats (UNSTABLE); NO-MAJORITY = tie (no strict majority), including ties involving null.
material tokens = prompt_tokens - lane wrapper constant (manifest). Rescoring is deterministic over results.jsonl.
