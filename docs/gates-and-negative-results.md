# Design-time gates for LLM eval comparisons, and what four rounds of testing them found

**Date:** 2026-12-17 · **Companion code:** `src/evalgate/design.py`, `src/evalgate/prereg.py` ·
**Prices:** USD, as of 2026-12-17 (they go stale; re-check before quoting).

This is the closing record of a small private programme (Aug–Dec 2026) that asked two questions:

1. Does paying more for a model seat — planner, reviewer, executor — buy anything on a small
   operator's own software tasks?
2. Do the programme's own benchmark claims hold?

No LLM judge was used anywhere: truth is an executable test, a mechanically derived reference, or an
exact enumeration.

## 1. The gates

| gate | what it decides | status |
|---|---|---|
| **Design gate** (this repo) | Before spending: the exact permutation null's best-case p_min (unpaired `N = Π C(2·n_s, n_s)`; paired `N = 2**n`; `p_min = 2/N` two-sided). REFUSE if `p_min ≥ α/m` (Holm threshold). Re-run on every stratum drop. Also reports resolution: `n*` (required paired n), achieved power, MDE, `q = n/n*`; and `red_flags()`. | validated on fixtures: refuses 3v3, 4v4 m=4, paired 3 pairs, retired strata; passes 4v4 m=1, 3 strata of 3v3 |
| **Pre-registration** (this repo, `prereg`) | D0 hashed before authoring: estimand at a frozen price sheet, failure handling, SESOI, decision rule (Holm p ≤ 0.05 and |Δ| ≥ SESOI), stop rules; amendments hashed; stop record; commit-stamped ledger | used in every round (round 2: 2 files; round 3: 2; round 4: 5) |
| **Mutation-adequacy gate** (study, not shipped) | Are the tests an adequate oracle? Independent mutants (≥4 per task, table hashed before running), kill ratio, equivalence by bounded search, weakened-suite check; one repair allowed | W1 retired 2 of 3 tasks; rounds 2–3 passed after one repair |
| **Plan-as-contract gate** (study, not shipped) | A plan must name real files covering the reference; its verify command must fail on RED and pass on GREEN; triggers and dependencies written | used in rounds 2–3 |
| **Band gate** (study, not shipped) | A task is useful only if the arms do not saturate: not 0 %/100 % in both arms | stopped rounds 2, 3, 4 |
| **Independent oracle enumeration** (study, not shipped) | Exact p by full enumeration of the label space (tolerance 1e-12), authoritative over libraries | exposed a tie-handling defect in a library we evaluated |

The round-4 harness (bug injection into a real repository, 25-step tool-calling executor loop) is
research code and is not included in this release.

## 2. Negative results, in order

| study | result |
|---|---|
| Run 1 (Aug 2026) GLM-5.3-Flash vs DeepSeek V4 Flash | DeepSeek 17/17 vs GLM 16/17; max reasoning effort exhausts the output budget and produces nothing on both |
| Probes (Nov 2026) | 10/10 both arms — saturated; no advantage for one model at 4.6× latency, 5× cost |
| Blind plan transfer (Nov 2026) | 9/9 in every arm — saturated (a headline the mutation-adequacy gate later withdrew) |
| W1 mutation adequacy | 2 of 3 tasks retired (2/4 mutants killed); the third adequate (4/4); 36 of 54 cells dropped → n = 3/arm |
| W2 cost-axis rescore | underpowered at n = 3/arm (exact floor 0.10) — decision rule not applied |
| Round 2 (bug-fix tasks; revised once to two defects) | mutation gate PASS after one repair; pilot A 16/16, B 16/16 → 0/4 in band → stop ($0.15 of $1) |
| Round 3 (implement-from-spec packages from stubs) | gate PASS (20 mutants, 1 equivalent, one repair); A 6/6, B 6/6 with visible tests; tests hidden → A 6/6, B 5/6 → only 1 of 3 in band → stop ($0.28 of $0.80) |
| Round 4 (bug injection into a real repo, k = 3) | falsifier 5 successes / 8 failures in 13 of 16 cells (not saturated); calibration 10 candidates × 2 arm-A cells → 10/20 passes but per-candidate bimodal: 2 kept, 4 at 0/2, 4 at 2/2 → stop; planner arm returned no plan on 3/4 candidates (thinking mode left on: 20k–40k reasoning tokens); cost $0.103/cell at miss pricing (cache-aware comparable cells $0.0135–$0.0224) |
| Reanalysis | 0–3 partial-credit rescore did not de-bimodalise the round-4 task family (15 scored cells 3/3, 3 cells 0/3, 2 step-cap cells 0/3); cache-aware 25-step cell measured $0.0135–$0.0224; planner with thinking disabled parsed 3/3 (~$0.0035 per plan) |

## 3. Claims that do not stand

- "9/9 in every arm" (Nov transfer study) — withdrawn by the mutation-adequacy gate; those tasks'
  suites could not detect a wrong implementation.
- "The cost axis differs between planners" (Nov) — underpowered; no conclusion drawn.
- "Partial credit improves the binary pass rate" — tested on the round-4 task family; the outcomes
  stayed 3-of-3 or 0-of-3. Other task families remain open.

## 4. What would reopen the programme

1. A candidate pool — about 20 candidates — of which ≥ 5 of 10 sit in the band (reduce k, or a
   repository with a smoother difficulty distribution); or
2. A task family in which the partial-credit outcome de-bimodalises (measured, not assumed); or
3. A concrete decision where a one-sided pre-registered paired test can reach power: 10 band tasks ×
   K = 6 runs × 2 arms ≈ 120 cells ≈ **$2.40** at $0.02/cell (2026-12-17 prices).

## 5. Spend (as recorded, USD, 2026-12-17)

| item | amount |
|---|---|
| Claude — operating-point sweep (3 runs) | 2.50 |
| Claude — action slots L1 + R1–R4 | 1.12 |
| Claude — reviews, ideation, write-up review | 0.79 |
| Claude — headless coding slot | 0.04 |
| **Claude total** | **≈ 4.45** |
| cheap-model rounds 2, 3 | 0.15 + 0.28 = 0.43 |
| round 4 | $3.81 quoted at miss pricing — cache-aware estimate $0.6–0.8 (actuals unrecoverable) |
| probes (cache, planner, thinking-mode tests) | ≈ 0.03 |
| **programme total** | **≈ US$5.6** cache-aware (≈ $8.7 if the miss-priced $3.81 were the true bill) |

Wall-clock: 16–17 Dec 2026 for the rounds above (≈ 2.5 days of agent sessions); the wider programme
ran Aug–Dec 2026.

## 6. Seat policy (what the evidence supports paying for)

Each rule is tagged by the kind of evidence behind it. **No rule was confirmed by an A/B test in this
programme** — every round stopped at the band gate.

1. **Executor seat — pick by measured cost per solved task, not sticker price [external-only].**
   On SWE-bench Verified with the same harness, two models both cost $0.07 per attempt and resolve
   75.8 % vs 9.0 % ($0.092 vs $0.778 per solved task; 1.6 vs 24.4 attempts for 90 % confidence of one
   solve). Default executor was kept cheap; its cost per solved task on our own tasks is unmeasured.
2. **Planner seat — the first candidate if a powered test becomes feasible [external-only].**
   The only external result points at the planner (an orchestrator–executor split on Terminal-Bench
   2.0, 89 tasks: 69.7 vs 58.4, single vendor blog, single run — a direction, not an effect size).
   No seat upgrade was justified on current evidence.
3. **Reviewer seat — do not pay for one for correctness [external-only].** Review beat the stronger
   model alone in 9 of 96 directions (12 open-weight models, 3B–72B) and cost 2.6–2.8× as much.
   Correctness is the oracle's job.
4. **Long-document seat — Claude for prose extraction, code for counting [measured].**
   A 474k-token document probe: counting lookups were 1/7, 5/7, 6/7 by model tier (small n — counts,
   not a ranking); quoted excerpts were right whenever answered. One long-document pass produced
   105/107 verbatim quotes at $0.017.
5. **Cost accounting — price cache hits [external-only + measured].** DeepSeek caches prefixes
   automatically: cache-hit input is $0.003/M off-peak or $0.006/M peak vs $0.15/M miss (50×/25×).
   Our probe: a 15,069-token prompt hit 14,848/15,069 on the second call; a grown conversation kept
   the hit. Charge from recorded usage with the hit/miss split, never from a flat miss price.
6. **Thinking mode — always set it explicitly [measured].** On DeepSeek's Chat Completions API,
   omitting `thinking` leaves thinking enabled; a capped `max_tokens` can be spent entirely on
   reasoning, returning content `""` with `finish_reason: length`. Three of four planner calls failed
   this way; with `{"thinking": {"type": "disabled"}}` three of three parsed at ~$0.0035.

## 7. Pre-registration ledger — what the timestamps do and do not mean

The ledger in this project's history was created on 2026-12-17; earlier entries are backfilled.
Git timestamps are author-controlled and are not evidence of priority. The `prereg` tool commits a
pre-registration before the run it governs and records the file's sha256 next to the commit —
useful as an author's own record and for catching later edits, not as third-party proof.
