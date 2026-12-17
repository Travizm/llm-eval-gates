"""design_gate — design-time gates for LLM eval comparisons.

Two checks, both before money is spent:

1. **The exact permutation floor.** Given a planned design (unpaired or paired; n per arm per stratum;
   m declared pairs; correction; sidedness), compute the exact permutation null's best-case attainable
   p_min from the label space and REFUSE the design if p_min >= alpha/m (the smallest Holm threshold)
   or >= alpha when there is no correction. p_min is a best-case lower bound: ties (identical rep
   values, rounded costs) coarsen the null and can only raise it. Re-run whenever a cell or a stratum
   is dropped.

2. **Resolution.** Given a target effect delta and the SD of the paired differences (or p1, p2, rho
   for binary outcomes), report the required paired n* (the correct paired-binary N* from the
   paired-difference variance, NOT the Cohen-h (1-rho) shortcut, which is ~half the true n* at
   rho=0.30), the achieved power at the planned n, the minimum detectable effect (MDE), and the
   resolution ratio q = n / n*.

`red_flags(scores_a, scores_b, ...)` adds refuse-don't-warn checks on a paired comparison:
identical_runs, saturated_arm, constant_shift, id_mismatch, selection_best_of_k_unadjusted.

Verdicts (and CLI exit codes): ALLOW (0) — floor passes and power >= target; REJECT (1) — floor fails
or power < target; INCONCLUSIVE (2) — floor passes but no variance/effect inputs were supplied, so
power is unevaluated: do not fund until a variance estimate is supplied.

Usage:
  python -m evalgate.design --design paired --n 40 --m 1 --p1 0.65 --p2 0.60 --rho 0.30
  python -m evalgate.design --design unpaired --strata 3,3,3 --m 4
  python -m evalgate.design --claim examples/vendor_claim.json
  from evalgate.design import check, required_n_paired_binary, red_flags
"""
import argparse
import json
import math
import sys
from statistics import NormalDist

_ND = NormalDist()

EXIT = {"ALLOW": 0, "REJECT": 1, "INCONCLUSIVE": 2}


def label_space(design, strata=None, n=None):
    """Number of distinct label assignments in the exact permutation null."""
    if design == "unpaired":
        if strata is None:
            raise ValueError("unpaired: strata required")
        n_total = 1
        for ns in strata:
            n_total *= math.comb(2 * ns, ns)
        return n_total
    if design == "paired":
        if n is None:
            raise ValueError("paired: n required")
        return 2 ** n
    raise ValueError(design)


def z_crit(alpha, sidedness="two"):
    return _ND.inv_cdf(1 - alpha / (2 if sidedness == "two" else 1))


def paired_sd_diff(p1, p2, rho=0.0):
    """SD of the paired per-item difference (binary outcomes, correlation rho between the arms)."""
    v = (p1 * (1 - p1) + p2 * (1 - p2)
         - 2.0 * rho * math.sqrt(p1 * (1 - p1) * p2 * (1 - p2)))
    if v <= 0:
        raise ValueError(f"paired variance is not positive (p1={p1}, p2={p2}, rho={rho})")
    return math.sqrt(v)


def required_n_paired(delta, sd_diff, alpha=0.05, power=0.8, sidedness="two"):
    """n* = (z_crit + z_power)^2 * sd_diff^2 / delta^2 (normal approximation, paired design)."""
    if delta <= 0:
        raise ValueError("delta must be > 0")
    return ((z_crit(alpha, sidedness) + _ND.inv_cdf(power)) * sd_diff / delta) ** 2


def required_n_paired_binary(p1, p2, rho=0.0, alpha=0.05, power=0.8, sidedness="two"):
    """The correct paired-binary N*: same delta, with the variance of the paired difference."""
    return required_n_paired(abs(p1 - p2), paired_sd_diff(p1, p2, rho), alpha, power, sidedness)


def achieved_power(n, delta, sd_diff, alpha=0.05, sidedness="two"):
    return _ND.cdf(delta * math.sqrt(n) / sd_diff - z_crit(alpha, sidedness))


def mde_paired(n, sd_diff, alpha=0.05, power=0.8, sidedness="two"):
    """Minimum detectable effect at n (paired, normal approximation)."""
    return (z_crit(alpha, sidedness) + _ND.inv_cdf(power)) * sd_diff / math.sqrt(n)


def check(spec):
    """spec: design ('unpaired'|'paired'), strata (list of n per stratum, unpaired) or n (pairs, paired),
    m (declared pairs), correction ('holm'|'bonferroni'|'none'), sidedness ('two'|'one'), alpha.
    Optional resolution inputs (paired only): p1, p2, rho  OR  delta, sd_diff. Optional power (target, 0.8).
    The resolution arithmetic uses the corrected level alpha/m (the smallest Holm step) when a
    correction is declared; `alpha_used` in the result records the level actually used."""
    design = spec["design"]
    alpha = spec.get("alpha", 0.05)
    m = spec.get("m", 1)
    corr = spec.get("correction", "holm")
    sided = spec.get("sidedness", "two")
    target = spec.get("power", 0.8)
    if int(m) < 1:
        raise ValueError("m must be >= 1")
    if design == "unpaired":
        strata = spec.get("strata")
        if not strata or any(int(ns) < 1 for ns in strata):
            raise ValueError("unpaired: strata must be a non-empty list of n >= 1")
        N = label_space("unpaired", strata=strata)
        n_obs = sum(strata)
    elif design == "paired":
        if int(spec.get("n", 0)) < 1:
            raise ValueError("paired: n must be >= 1")
        N = label_space("paired", n=spec["n"])
        n_obs = spec["n"]
    else:
        raise ValueError(design)
    # the extreme arrangement and its complement are always attainable -> min p = 2/N two-sided
    k = 2 if sided == "two" else 1
    p_min = k / N
    if corr == "none":
        threshold = alpha
    elif corr in ("holm", "bonferroni"):
        threshold = alpha / m          # smallest Holm step (bonferroni equal)
    else:
        raise ValueError(corr)
    floor_ok = p_min < threshold
    decision = "PASS" if floor_ok else "REFUSE"

    out = {"design": design, "strata": spec.get("strata"), "n": spec.get("n"), "m": m,
           "correction": corr, "sidedness": sided, "label_space": N,
           "p_min_best_case": round(p_min, 6), "threshold": round(threshold, 6),
           "alpha_used": round(threshold, 6),
           "decision": decision,
           "verdict": None, "n_star": None, "mde": None, "resolution": None,
           "power": None, "target_power": target}

    delta = sd_diff = None
    if "p1" in spec and "p2" in spec:
        if design != "paired":
            raise ValueError("p1/p2 resolution inputs are for a paired design")
        if spec["p1"] == spec["p2"]:
            raise ValueError("p1 == p2: delta is zero")
        delta = abs(spec["p1"] - spec["p2"])
        sd_diff = paired_sd_diff(spec["p1"], spec["p2"], spec.get("rho", 0.0))
    elif "delta" in spec and "sd_diff" in spec:
        if design != "paired":
            raise ValueError("delta/sd_diff resolution inputs are for a paired design")
        delta, sd_diff = spec["delta"], spec["sd_diff"]

    if delta is None or sd_diff is None:
        out["verdict"] = "INCONCLUSIVE" if floor_ok else "REJECT"
        return out

    n_star = required_n_paired(delta, sd_diff, threshold, target, sided)
    pw = achieved_power(n_obs, delta, sd_diff, threshold, sided)
    out.update(n_star=math.ceil(n_star),
               # exact permutation power is 0 when the floor cannot reach the threshold at all
               power=0.0 if not floor_ok else round(pw, 4),
               mde=round(mde_paired(n_obs, sd_diff, threshold, target, sided), 6),
               resolution=round(n_obs / n_star, 4))
    out["verdict"] = "REJECT" if (not floor_ok or pw < target) else "ALLOW"
    return out


def red_flags(scores_a, scores_b, ids_a=None, ids_b=None, k_trials=1, k_trial_sd=None):
    """Refuse-don't-warn checks on a paired comparison. Any flag refuses the comparison.

    flags: id_mismatch, length_mismatch, identical_runs, saturated_arm, constant_shift,
    selection_best_of_k_unadjusted. k_trials > 1 (this pair was the best of K screened variants)
    requires k_trial_sd (the SD of the deltas across those trials) — a deflation must not be guessed.
    """
    a, b = list(scores_a), list(scores_b)
    flags = []
    if ids_a is not None and ids_b is not None and list(ids_a) != list(ids_b):
        flags.append("id_mismatch")
    if len(a) != len(b):
        flags.append("length_mismatch")
        return {"flags": flags, "refuse": True}
    if not a:
        return {"flags": ["empty"], "refuse": True}
    diffs = [x - y for x, y in zip(a, b)]
    if all(d == 0 for d in diffs):
        flags.append("identical_runs")
    binary = all(x in (0, 1) for x in a) and all(x in (0, 1) for x in b)
    if binary and (all(x == a[0] for x in a) or all(x == b[0] for x in b)):
        flags.append("saturated_arm")
    if len(set(diffs)) == 1 and diffs[0] != 0 and not binary:
        flags.append("constant_shift")
    if k_trials > 1 and k_trial_sd is None:
        flags.append("selection_best_of_k_unadjusted")
    return {"flags": flags, "refuse": bool(flags), "n": len(a), "mean_delta": round(sum(diffs) / len(diffs), 6)}


def _spec_from_claim(claim):
    """A claim JSON holds the fields of `check()` plus prose (claim, source, ...). Keep the numeric ones."""
    keep = ("design", "strata", "n", "m", "correction", "sidedness", "alpha", "power",
            "p1", "p2", "rho", "delta", "sd_diff")
    return {k: claim[k] for k in keep if k in claim}


def _build_parser():
    ap = argparse.ArgumentParser(
        prog="python -m evalgate.design",
        description="design gate + resolution (exit 0 ALLOW / 1 REJECT / 2 INCONCLUSIVE)")
    ap.add_argument("--claim", help="a JSON file describing a claim (fields of check() plus prose)")
    ap.add_argument("--design", choices=["unpaired", "paired"])
    ap.add_argument("--strata", help="comma list of n per stratum (unpaired), e.g. 3,3,3")
    ap.add_argument("--n", type=int, help="number of pairs (paired)")
    ap.add_argument("--m", type=int, default=1)
    ap.add_argument("--correction", default="holm", choices=["holm", "bonferroni", "none"])
    ap.add_argument("--sidedness", default="two", choices=["two", "one"])
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--p1", type=float)
    ap.add_argument("--p2", type=float)
    ap.add_argument("--rho", type=float, default=0.0)
    ap.add_argument("--delta", type=float)
    ap.add_argument("--sd-diff", type=float)
    ap.add_argument("--power", type=float, default=0.8)
    return ap


def main(argv=None):
    ap = _build_parser()
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if a.claim:
        if any(v is not None for v in (a.design, a.strata, a.n, a.p1, a.p2, a.delta, a.sd_diff)):
            ap.error("--claim reads its inputs from the JSON file; drop --design/--n/--p1/--strata")
        with open(a.claim, encoding="utf-8") as fh:
            claim = json.load(fh)
        spec = _spec_from_claim(claim)
        r = check(spec)
        print(json.dumps(r, indent=1))
        label = "CLAIM REFUSED" if r["verdict"] == "REJECT" else (
            "CLAIM ALLOWED" if r["verdict"] == "ALLOW" else "CLAIM INCONCLUSIVE")
        if spec.get("design") == "paired":
            design_desc = f"n={spec.get('n')} pairs"
        else:
            design_desc = f"strata={spec.get('strata')}"
        extra = (f"n*={r['n_star']} for {int(r['target_power'] * 100)}% power"
                 if r.get("n_star") else "power not evaluated")
        print(f"{label} — {design_desc}: floor p_min {r['p_min_best_case']}; {extra}")
        return EXIT[r["verdict"]]
    if not a.design:
        ap.error("--design is required (or use --claim)")
    spec = {"design": a.design, "m": a.m, "correction": a.correction, "sidedness": a.sidedness,
            "alpha": a.alpha, "power": a.power}
    if a.strata is not None:
        spec["strata"] = [int(x) for x in a.strata.split(",")]
    if a.n is not None:
        spec["n"] = a.n
    if a.p1 is not None and a.p2 is not None:
        spec.update(p1=a.p1, p2=a.p2, rho=a.rho)
    if a.delta is not None and a.sd_diff is not None:
        spec.update(delta=a.delta, sd_diff=a.sd_diff)
    r = check(spec)
    print(json.dumps(r, indent=1))
    print(f"VERDICT: {r['verdict']} (exit {EXIT[r['verdict']]})")
    return EXIT[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
