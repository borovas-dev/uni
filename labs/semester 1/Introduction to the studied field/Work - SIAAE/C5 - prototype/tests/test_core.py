"""Hand-checked control cases (C1 §5 'code testing', project brief: 'weryfikacja obliczeń na prostych przypadkach')."""
import math

import pandas as pd
import pytest

from siaae_c5 import analysis, io, mcda, weights
from siaae_c5.cost import machine_rate, unit_cost
from siaae_c5.pareto import pareto_mask


def M(rows):
    return pd.DataFrame(rows, columns=["id", "E", "Rm", "KIc", "d", "price"]).set_index("id")


TOY = M([["A", 100, 500, 50, 4.0, 100],
         ["B", 70, 400, 30, 2.5, 50],
         ["C", 200, 1000, 90, 8.0, 300]])


# ---------------- weights (C2 §3)
def test_swing_weights_match_c2():
    w = weights.swing_weights({"E": 60, "Rm": 60, "KIc": 60, "d": 100, "price": 15})
    assert round(w["E"] * 100, 1) == 20.3
    assert round(w["d"] * 100, 1) == 33.9
    assert round(w["price"] * 100, 1) == 5.1


def test_rank_sum_weights_match_c2():
    w = weights.rank_sum_weights({"E": 3, "Rm": 3, "KIc": 3, "d": 1, "price": 5})
    assert round(w["d"] * 100, 1) == 33.3
    assert round(w["E"] * 100, 1) == 20.0
    assert round(w["price"] * 100, 1) == 6.7
    assert math.isclose(sum(w.values()), 1)


def test_critic_weights_sum_to_one_and_hand_value():
    w = weights.critic_weights(TOY)
    assert math.isclose(sum(w.values()), 1)
    # hand calculation for E: x' = (0.2308, 0, 1); sigma (ddof=1) ...
    x = weights.directed_minmax(TOY)
    sig = x.std(ddof=1)
    r = x.corr()
    C = {k: sig[k] * (1 - r[k]).sum() for k in x.columns}
    assert math.isclose(w["E"], C["E"] / sum(C.values()))


# ---------------- SMARTS (C2 §2.1)
def test_smarts_values_by_hand():
    v = mcda.smarts_values(TOY)
    assert v.loc["C", "E"] == 100 and v.loc["B", "E"] == 0
    assert math.isclose(v.loc["A", "E"], (100 - 70) / (200 - 70) * 100)
    # cost criterion: lower is better
    assert v.loc["B", "d"] == 100 and v.loc["C", "d"] == 0
    assert math.isclose(v.loc["A", "d"], (8 - 4) / (8 - 2.5) * 100)


def test_smarts_score_is_weighted_sum():
    w = {"E": 0.2, "Rm": 0.2, "KIc": 0.2, "d": 0.3, "price": 0.1}
    out = mcda.smarts(TOY, w)
    v = mcda.smarts_values(TOY)
    assert math.isclose(out.loc["A", "score"], sum(w[k] * v.loc["A", k] for k in w))


def test_fixed_bounds_smarts_is_rank_reversal_free():
    bounds = {"E": [40, 220], "Rm": [200, 1500], "KIc": [10, 130], "d": [1.5, 9], "price": [0, 500]}
    w = {"E": 0.2, "Rm": 0.2, "KIc": 0.2, "d": 0.3, "price": 0.1}
    full = mcda.smarts(TOY, w, bounds)["score"]
    sub = mcda.smarts(TOY.drop(index="C"), w, bounds)["score"]
    assert math.isclose(full["A"], sub["A"]) and math.isclose(full["B"], sub["B"])


# ---------------- TOPSIS (C1 §2.2)
def test_topsis_by_hand_two_criteria_case():
    m = M([["X", 1, 1, 1, 1, 1], ["Y", 2, 2, 2, 2, 2]])
    w = {k: 0.2 for k in ["E", "Rm", "KIc", "d", "price"]}
    out = mcda.topsis(m, w, "vector")
    # X is best on cost criteria, Y on benefit ones; 3 benefit vs 2 cost -> Y closer to ideal
    assert out.loc["Y", "score"] > out.loc["X", "score"]
    assert math.isclose(out.loc["X", "score"] + out.loc["Y", "score"], 1.0)


def test_topsis_dominant_alternative_scores_one():
    m = M([["best", 200, 1000, 90, 2.0, 10], ["worst", 50, 300, 20, 8.0, 900]])
    w = weights.swing_weights({"E": 1, "Rm": 1, "KIc": 1, "d": 1, "price": 1})
    for norm in ("vector", "minmax"):
        out = mcda.topsis(m, w, norm)
        assert math.isclose(out.loc["best", "score"], 1.0)
        assert math.isclose(out.loc["worst", "score"], 0.0)


# ---------------- cost model (C3)
ROW = {"vM": 35, "BTF": 8, "sL": 45, "nL": 1, "tL": 1.5, "tI": 4, "P_kW": 15, "eI": 0.25, "gc": 0, "gp": 0,
       "pI": 400000, "aI": 10, "mI": 20000, "uI": 0.6, "oI": 15, "tS": 3, "rP": 10, "hP": 0, "sP": 20,
       "cQ": 50, "W": 0.03}


def test_machine_rate_by_hand():
    assert math.isclose(machine_rate(ROW), (400000 / 10 + 20000) / (8760 * 0.6) + 15)


def test_unit_cost_by_hand():
    r = unit_cost(ROW, N=5, mass_kg=0.5)
    rI = (400000 / 10 + 20000) / (8760 * 0.6) + 15
    cL, cM, cE, cI = 45 * 1 * 1.5, 0.5 * 35 * 8, 4 * (0.25 * 15), 4 * rI
    cS, cP, cQ = 3 * (45 + rI), 30, 50
    base = cL + cM + cE + cI + cS / 5 + cP + cQ
    assert math.isclose(r["c(N)"], base * 1.03)
    assert math.isclose(r["cF"], 0.03 * base)


def test_setup_cost_amortised_over_batch():
    assert unit_cost(ROW, 1, 0.5)["c(N)"] > unit_cost(ROW, 10, 0.5)["c(N)"]


def test_scenario_factors():
    base = unit_cost(ROW, 5, 0.5)
    sc = unit_cost(ROW, 5, 0.5, vm_factor=0.3, cost_factor=0.3)
    assert math.isclose(sc["cM"], base["cM"] * 1.3)
    assert math.isclose(sc["cL"], base["cL"] * 1.3)
    assert math.isclose(sc["c(N)"], base["c(N)"] * 1.3)


# ---------------- Pareto
def test_pareto_toy():
    df = pd.DataFrame({"m": [1, 2, 3, 2], "c": [3, 2, 1, 3]}, index=list("abcd"))
    assert list(pareto_mask(df, ["m", "c"])) == [True, True, True, False]


# ---------------- end to end on the shipped sample
@pytest.fixture
def sample():
    return io.load_sample()


def test_sample_runs_end_to_end(sample):
    r = analysis.evaluate(sample)
    assert r.screening["pass"].sum() == 6  # IN718 and 316L fail on density
    assert not r.ranking.empty
    runs, summary = analysis.stability(sample)
    assert math.isclose(summary["rank-1 share"].sum(), 1.0)


def test_rank_reversal_fixed_bounds_zero(sample):
    rr = analysis.rank_reversal_test(sample)
    assert rr[rr["method"] == "smarts_fixed"]["pairs reversed"].sum() == 0


def test_new_variant_gets_cost_row(sample):
    v = pd.concat([sample.variants, pd.DataFrame([{"id": "NEW", "process_type": "AM", "E": 100, "Rm": 800,
                                                   "d": 4.0, "KIc": 50}])], ignore_index=True)
    ds = io.clean(v, sample.costs, sample.config)
    assert "NEW" in set(ds.costs["id"])
    assert any("NEW" in m for m in ds.messages)


def test_save_load_roundtrip(tmp_path, sample):
    io.save(sample, tmp_path)
    again = io.load(tmp_path)
    pd.testing.assert_frame_equal(sample.variants, again.variants)
    assert again.config == sample.config


def test_every_chart_builds(sample):
    """Smoke test: every figure used by the GUI and the report can be built from the sample data."""
    from siaae_c5 import report
    import tempfile, pathlib
    with tempfile.TemporaryDirectory() as d:
        out = report.write_report(sample, pathlib.Path(d))
        assert (out / "report.html").stat().st_size > 10_000
