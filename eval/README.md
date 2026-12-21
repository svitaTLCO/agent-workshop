# eval/ — skill-trigger evaluation harness (v1)

Locked protocol: `.scratch/skill-prompt-research/issues/04-harness-design.md` (Answer). Suite:
`scenarios.yaml` (amended-and-frozen; any edit invalidates comparability and needs a fresh Baseline).

One protocol, two rulers: identical canonical request (`temperature=0`, `response_format=json_object`,
`max_completion_tokens=256`) sent to the pinned Azure deployment `gpt-5.4` (lane `azure`) and the local
galene lane `Galene/LLM` via `127.0.0.1:8787/v1` (lane `galene`). Catalog = frontmatter
`name`+`description` bullets, live corpus (`skills/`) or post-rewrite corpus (`.scratch/skill-prompt-research/drafts/`),
every `skills/*/SKILL.md` plus `template-skill` (13 skills + template when the committed runs were
recorded; `repo-review` was added later). Selection domain: corpus names ∪ null; anything else is a
run-error row. Verdict = strict majority over repeats; UNSTABLE when not unanimous. Cost axes: raw
`usage` plus **material tokens** = prompt − lane wrapper constant (`C0`: azure 77 / galene 123,
empty-catalog measurements under the exact template, pinned in every manifest).

## Contract

Token budget: raw API payloads (`runs/*/raw/`) and per-repeat trace detail stay out of agent context by
default — agents read `summary.md` and manifest values only. Context cost of one trial ≈ catalog tokens
(~810 live / ~1,220 draft by measured anchor) + scenario prompt; anchors re-pinned per run in manifests.

Quality gate (all must pass before any Baseline/trial numbers are cited):
1. Planted-label smoke: `python3 eval/run.py run --id smoke-N --lane both --kind smoke
   --scenarios scn-context-diet-p1,scn-nm7` → zero error rows; `scn-context-diet-p1` verdict
   `context-diet` (STABLE) on each available lane; `scn-nm7` verdict `quality-gates` (STABLE, MISS vs
   expected none — the documented pre-rewrite false-positive the drafts exist to remove).
2. Recompute idempotency: `python3 eval/run.py score --id <run-id>` twice → byte-identical `summary.md`.
3. Cap visibility: `python3 eval/run.py cap` — hard campaign abort at **2,500 azure / 100 galene calls** (azure raised from 1,500 on 2026-12-21);
   every call (smoke included) appends to the committed `spend.log` ledger; the runner refuses further
   calls at the cap.

## Suite history

The suite was amended on 2026-12-21: five records for `repo-review` (three positives, one near-miss against
`quality-gates`, one control), with labels fixed before any run. `baseline-002` is the reference for the
61-record suite; `baseline-001` and every earlier run use the 56-record suite and are not comparable with it.

`baseline-002` result: positives 42/45, near-misses 8/9, controls 5/7, all verdicts unanimous (5/5). The five
misses of `baseline-001` are unchanged. One miss is new: `scn-ctl4` ("what does scripts/validate-skills.py check
for?") now selects `repo-review` 5/5 — with `repo-review` in the catalog, a plain question about one file is read
as a review request.

Fixed after the baseline by rewording the `repo-review` description, measured with two targeted trials:
`trial-repo-review-desc-001` (an added exclusion clause alone: no effect, `scn-ctl4` still 5/5 `repo-review`) and
`trial-repo-review-desc-002` ("Use only when the user asks for a review, audit, or assessment": `scn-ctl4` 5/5 none,
the four `repo-review` records still 5/5). 
The standing defects of `baseline-001` were then addressed by rewording three more descriptions (`quality-gates`,
`skill-creator`, `template-skill`), measured by `trial-standing-defects-001` and `-002`.

`baseline-003` (same 61-record suite, final descriptions) is the current reference: positives 45/45, near-misses
9/9, controls 7/7. One verdict is non-unanimous (`scn-nm2`, 4/5, still correct). Cost rose from 860 to 941 material
tokens per call (+9%) against `baseline-002`.

Read 61/61 as a fit to this suite, not as held-out evidence: the four descriptions were reworded while looking at
the same frozen prompts that score them, and some now sit close to the scenario wording. A claim about unseen
requests needs new scenarios written after the wording is frozen, or a second model.

## Usage

    python3 eval/run.py run --id baseline-001 --lane azure --kind baseline        # full suite x R=5
    python3 eval/run.py run --id trial-001   --lane azure --kind trial --corpus draft
    python3 eval/run.py run --id probe-xyz   --lane galene --kind smoke --r 1 --scenarios scn-ctl2
    python3 eval/run.py score --id baseline-001      # rescore (deterministic)
    python3 eval/run.py cap                         # cumulative spend vs caps

R defaults to 5 for baseline/trial, 3 for smoke. Rerunning a run-id overwrites its directory cleanly
(spend still counts). Exit codes: 0 ok, 1 setup error, 2 degraded stop (consecutive errors / cap hit).

## Storage

`runs/<id>/{manifest.yaml, results.jsonl, summary.md}` — committed (reproducible, auditable).
`runs/<id>/raw/` — gitignored API payloads. `spend.log` — committed call ledger (no secrets). Run ids are
plain names (`[A-Za-z0-9_-]`); `scripts/ci-local.sh` rescoring must leave `runs/` unchanged.
Manifests pin model/deployment pins, date, template T verbatim, suite SHA, catalog SHA, R, caps, C0s.
Secrets never live here: Azure creds in `~/.config/agent-workshop/eval-azure.env` (optional
`AZURE_EVAL_PIN_LABEL` names the resource in manifests; default `azure-resource`), galene key in
`~/.local/share/opencode/auth.json`.
