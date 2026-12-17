# llm-eval-gates

Two small, stdlib-only tools that stop you funding an LLM eval comparison that can never tell you
anything — an exact-permutation **design gate** and a **git-stamped pre-registration** — plus the
write-up of a four-round programme that used them and stopped.

## The demo

```
$ python -m evalgate.design --claim examples/vendor_claim.json
{
 "design": "paired",
 "strata": null,
 "n": 3,
 "m": 1,
 "correction": "holm",
 "sidedness": "two",
 "label_space": 8,
 "p_min_best_case": 0.25,
 "threshold": 0.05,
 "decision": "REFUSE",
 "verdict": "REJECT",
 "n_star": 31,
 "mde": 1.075604,
 "resolution": 0.0999,
 "power": 0.1413,
 "target_power": 0.8
}
CLAIM REFUSED — n=3 pairs: floor p_min 0.25; n*=31 for 80% power
$ echo $?
1
```

No install needed for the demo:

```
$ PYTHONPATH=src python3 -m evalgate.design --claim examples/vendor_claim.json
CLAIM REFUSED — n=3 pairs: floor p_min 0.25; n*=31 for 80% power
```

Verdicts are exit codes: **0 ALLOW / 1 REJECT / 2 INCONCLUSIVE** (INCONCLUSIVE = the floor passes
but no variance/effect inputs were supplied, so power is unevaluated — a stop, not a pass).

## Install

```
uv venv && uv pip install -e '.[dev]'
uv run pytest -q
```

Python ≥ 3.11. No runtime dependencies.

## What the gates check

**1. The exact permutation floor** (`check(spec)`). Given a design (unpaired or paired, n per arm per
stratum, m declared pairs, correction, sidedness), the label space is
`N = Π C(2·n_s, n_s)` (unpaired) or `N = 2**n` (paired). The smallest attainable two-sided p is
`p_min = 2/N`. REFUSE if `p_min ≥ α/m` (the smallest Holm threshold). It is a best-case bound: ties
coarsen the null and can only raise it. Re-run whenever a cell or stratum is dropped.

**2. Resolution.** From a target effect and the SD of the paired differences (or `p1`, `p2`, `rho`
for binary outcomes): required paired `n* = (z_crit + z_power)² · sd_diff² / δ²`, achieved power at
the planned n, the minimum detectable effect, and `q = n/n*`. For binary outcomes
`sd_diff² = p1(1−p1) + p2(1−p2) − 2·rho·sqrt(p1(1−p1)·p2(1−p2))`. The popular Cohen-h `(1−rho)`
shortcut understates the paired-binary `n*` by about 2× at rho = 0.30 — do not use it.

**3. Red flags** (`red_flags(scores_a, scores_b, ...)`). Refuse-don't-warn checks on a paired
comparison: `identical_runs`, `saturated_arm`, `constant_shift`, `id_mismatch`,
`selection_best_of_k_unadjusted` (best of K variants without the trial SD).

**4. Pre-registration stamping** (`python -m evalgate.prereg D0.md`, `--verify`). Checks/writes a
sha256 sidecar, commits only the named files (safe in a working tree with other uncommitted work),
re-hashes the committed blob against the sidecar, and appends `file | sha256 | commit | committed_at
| mode` to `PREREG-LEDGER.md`.

```python
from evalgate.design import check, required_n_paired_binary, red_flags

check({"design": "unpaired", "strata": [3], "m": 1})        # decision REFUSE (p_min 0.10)
required_n_paired_binary(0.65, 0.60, rho=0.30)              # 1027.6 -> n* 1028
red_flags([1, 0, 1], [1, 0, 1])                              # flags ['identical_runs']
```

## What the programme found (2026-12-17, prices then)

- Invented tasks saturate: two bug-fix rounds gave 16/16 vs 16/16 and 6/6 vs 6/6.
- A real-repo bug-injection round produced a non-saturated pool (5 successes / 8 failures in 13 of
  16 cells) but per-candidate outcomes were bimodal (all 3 bugs fixed or none): 2 of 10 candidates
  in band → stop.
- A mutation-adequacy gate retired two of three task suites and withdrew a prior "9/9 in every arm"
  claim.
- Cost: a cache-aware 25-step agent cell on a cheap model measured $0.0135–$0.0224; the same cells
  costed at a flat miss price had been reported $0.10+. Cache-hit input is 25–50× cheaper than a miss.
- On a thinking-mode model, omitting `thinking` let reasoning eat the whole `max_tokens` on 3 of 4
  planner calls; with `{"thinking": {"type": "disabled"}}` 3 of 3 parsed.

Full record, including the seat policy and the negative results:
[`docs/gates-and-negative-results.md`](docs/gates-and-negative-results.md).

## Pre-registration ledger — what the timestamps do and do not mean

The ledger was created on 2026-12-17; earlier entries are backfilled. Git timestamps are
author-controlled and are not evidence of priority.

## Licence

MIT. Copyright 2026 Travis Driessen.
