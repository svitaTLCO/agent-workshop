# Run verify-run-20261221 (smoke)

suite `8c261a1d0b4e` (56 records, 1 in this run) - corpus `live` - R=1 - template T pinned in manifest

## azure (calls 1)

| scenario | kind | expected | verdict | k/R | status |
|---|---|---|---|---|---|
| scn-agent-onboard-p1 | positive | agent-onboard | agent-onboard | 1/1 | OK |

axes: accuracy positive: 1/1; prompt 931 tok; completion 13 tok (reasoning 0); material 854 tok (mean 854 per call)

Verdict = strict majority over repeats (>R/2); `!` = non-unanimous repeats (UNSTABLE); NO-MAJORITY = tie (no strict majority), including ties involving null.
material tokens = prompt_tokens - lane wrapper constant (manifest). Rescoring is deterministic over results.jsonl.
