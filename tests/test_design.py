"""Tests for evalgate.design — floor, resolution and red-flag fixtures."""
import json
import subprocess
import sys

import pytest

from evalgate.design import (
    achieved_power,
    check,
    mde_paired,
    paired_sd_diff,
    red_flags,
    required_n_paired_binary,
)

# --- the permutation floor -------------------------------------------------------------------------

def test_floor_refuses_3v3():
    r = check({"design": "unpaired", "strata": [3], "m": 1})
    assert r["decision"] == "REFUSE"
    assert r["verdict"] == "REJECT"
    assert r["p_min_best_case"] == pytest.approx(0.10)


def test_floor_passes_4v4_and_is_inconclusive_without_power():
    r = check({"design": "unpaired", "strata": [4], "m": 1})
    assert r["decision"] == "PASS"
    assert r["verdict"] == "INCONCLUSIVE"
    assert r["p_min_best_case"] == pytest.approx(0.028571, abs=1e-6)


def test_floor_refuses_4v4_m4():
    assert check({"design": "unpaired", "strata": [4], "m": 4})["decision"] == "REFUSE"


def test_strata_3x3_passes_m4():
    r = check({"design": "unpaired", "strata": [3, 3, 3], "m": 4})
    assert r["decision"] == "PASS"
    assert r["verdict"] == "INCONCLUSIVE"


def test_paired_3_pairs_refuses():
    assert check({"design": "paired", "n": 3, "m": 1})["decision"] == "REFUSE"


def test_retirement_transition():
    before = check({"design": "unpaired", "strata": [3, 3, 3], "m": 4})
    after = check({"design": "unpaired", "strata": [3], "m": 4})
    assert before["decision"] == "PASS" and after["decision"] == "REFUSE"


def test_refuse_3v3_m4():
    assert check({"design": "unpaired", "strata": [3], "m": 4})["decision"] == "REFUSE"


# --- resolution -----------------------------------------------------------------------------------

def test_n_star_paired_binary():
    assert abs(required_n_paired_binary(0.65, 0.60, 0.30) - 1027.6) < 1.0


def test_achieved_power_at_n_star():
    sd = paired_sd_diff(0.65, 0.60, 0.30)
    assert abs(achieved_power(1028, 0.05, sd) - 0.80) < 0.005


def test_mde_at_n_star():
    sd = paired_sd_diff(0.65, 0.60, 0.30)
    assert abs(mde_paired(1028, sd) - 0.05) < 0.002


def test_verdict_allow_at_n_1200():
    r = check({"design": "paired", "n": 1200, "m": 1, "p1": 0.65, "p2": 0.60, "rho": 0.30})
    assert r["verdict"] == "ALLOW"
    assert r["n_star"] == 1028
    assert r["resolution"] == pytest.approx(1.1678, abs=1e-4)


def test_verdict_reject_on_power_n_6():
    r = check({"design": "paired", "n": 6, "m": 1, "p1": 0.65, "p2": 0.60, "rho": 0.30})
    assert r["decision"] == "PASS"
    assert r["verdict"] == "REJECT"
    assert r["power"] < 0.8


# --- red flags ------------------------------------------------------------------------------------

def test_red_flags_clean():
    got = red_flags(scores_a=[1, 0, 1, 0, 1], scores_b=[0, 0, 1, 0, 0])
    assert got["flags"] == [] and got["refuse"] is False


def test_red_flags_identical():
    assert red_flags(scores_a=[1, 0, 1], scores_b=[1, 0, 1])["flags"] == ["identical_runs"]


def test_red_flags_saturated_arm():
    assert red_flags(scores_a=[1, 1, 1], scores_b=[1, 0, 1])["flags"] == ["saturated_arm"]


def test_red_flags_constant_shift():
    assert red_flags(scores_a=[3, 4, 5], scores_b=[1, 2, 3])["flags"] == ["constant_shift"]


def test_red_flags_id_mismatch():
    got = red_flags(scores_a=[1, 0], scores_b=[0, 1], ids_a=[1, 2], ids_b=[2, 1])
    assert got["flags"] == ["id_mismatch"]


def test_red_flags_best_of_k_unadjusted():
    got = red_flags(scores_a=[1, 1, 0, 0], scores_b=[1, 0, 0, 0], k_trials=12)
    assert got["flags"] == ["selection_best_of_k_unadjusted"]


# --- CLI exit codes (measured 2026-12-17: 1 / 2 / 0 / 1) -----------------------------------------

def _run(*args):
    return subprocess.run([sys.executable, "-m", "evalgate.design", *args],
                          capture_output=True, text=True, check=False)


def test_cli_exit_codes():
    assert _run("--design", "unpaired", "--strata", "3", "--m", "1").returncode == 1
    assert _run("--design", "unpaired", "--strata", "4", "--m", "1").returncode == 2
    assert _run("--design", "paired", "--n", "1200", "--m", "1",
                "--p1", "0.65", "--p2", "0.60", "--rho", "0.30").returncode == 0
    assert _run("--design", "paired", "--n", "6", "--m", "1",
                "--p1", "0.65", "--p2", "0.60", "--rho", "0.30").returncode == 1


def test_cli_claim(tmp_path):
    claim = {"illustrative": True, "claim": "x", "design": "paired", "n": 3, "m": 1,
             "p1": 0.67, "p2": 0.33, "rho": 0.0}
    p = tmp_path / "claim.json"
    p.write_text(json.dumps(claim))
    r = _run("--claim", str(p))
    assert r.returncode == 1
    assert "CLAIM REFUSED" in r.stdout


# --- v0.1.1: exact power, multiplicity, validation ------------------------------------------------

def test_exact_power_zero_when_floor_fails():
    r = check({"design": "paired", "n": 3, "m": 1, "p1": 0.67, "p2": 0.33, "rho": 0.0})
    assert r["decision"] == "REFUSE"
    assert r["power"] == 0.0


def test_multiplicity_uses_alpha_over_m():
    base = {"design": "paired", "n": 1200, "m": 1, "p1": 0.65, "p2": 0.60, "rho": 0.30}
    r1 = check(base)
    r10 = check(dict(base, m=10))
    assert r1["alpha_used"] == pytest.approx(0.05)
    assert r1["verdict"] == "ALLOW"
    assert r10["alpha_used"] == pytest.approx(0.005)
    assert r10["verdict"] == "REJECT"


def test_unpaired_resolution_inputs_raise():
    with pytest.raises(ValueError):
        check({"design": "unpaired", "strata": [4], "m": 1, "delta": 0.2, "sd_diff": 0.5})


def test_invalid_n_and_m_raise():
    with pytest.raises(ValueError):
        check({"design": "paired", "n": 0, "m": 1})
    with pytest.raises(ValueError):
        check({"design": "unpaired", "strata": [4], "m": 0})


def test_cli_claim_unpaired_line(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"design": "unpaired", "strata": [3], "m": 1}))
    r = _run("--claim", str(p))
    assert r.returncode == 1
    assert "strata=[3]" in r.stdout and "n=None" not in r.stdout


def test_cli_claim_rejects_other_flags(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"design": "paired", "n": 3, "m": 1}))
    r = _run("--claim", str(p), "--n", "3")
    assert r.returncode == 2
