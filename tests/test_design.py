"""Tests for evalgate.design — the fixture set that shipped with the original design gate."""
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


# --- the permutation floor (W4a fixtures) ---------------------------------------------------------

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
                          capture_output=True, text=True)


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
