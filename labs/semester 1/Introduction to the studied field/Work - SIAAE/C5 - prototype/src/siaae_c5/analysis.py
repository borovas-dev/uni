"""Scenario analysis and robustness checks (C4 §2, §5)."""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import mcda, weights
from .cost import cost_table
from .criteria import CRIT_KEYS, METHODS
from .io import Dataset
from .screening import screen

ROBUST_WEIGHT_SETS = ["swing", "rank_sum", "critic", "strict_budget"]


def scenario_names(cfg: dict) -> list[str]:
    return list(cfg.get("scenarios", {}).keys()) or ["baseline"]


def baseline_name(cfg: dict) -> str:
    names = scenario_names(cfg)
    return "baseline" if "baseline" in names else names[0]


def _scenario(cfg: dict, name: str) -> dict:
    s = dict(cfg.get("scenarios", {}).get(name, {}))
    s.setdefault("cost_factor", 0.0)
    s.setdefault("vM_factor", 0.0)
    s.setdefault("N", cfg.get("part", {}).get("N_baseline", 5))
    s.setdefault("mech", "nominal")
    return s


def build_matrix(ds: Dataset, scenario: str, N: float | None = None):
    """Decision matrix (all variants, before screening) for a scenario.
    Returns (matrix, cost breakdown, N used)."""
    sc = _scenario(ds.config, scenario)
    N_used = float(N if N is not None else sc["N"])
    costs = cost_table(ds.variants, ds.costs, ds.config, N_used,
                       vm_factor=float(sc["vM_factor"] or 0), cost_factor=float(sc["cost_factor"] or 0))
    v = ds.variants.set_index("id")
    mech = sc["mech"]
    if mech == "upper":
        Rm, K = v["Rm_hi"], v["KIc_hi"]
    elif mech in ("lower", "lower_am"):
        Rm, K = v["Rm_lo"].astype(float).copy(), v["KIc_lo"].astype(float).copy()
        if mech == "lower_am":
            kd = float(ds.config.get("am_knockdown", 0.9))
            am = v["process_type"] == "AM"
            Rm[am] *= kd
            K[am] *= kd
    else:
        Rm, K = v["Rm"], v["KIc"]
    m = pd.DataFrame({"E": v["E"], "Rm": Rm, "KIc": K, "d": v["d"]})
    m["price"] = costs["c(N)"].reindex(m.index)
    return m[CRIT_KEYS].astype(float), costs, N_used


@dataclass
class EvalResult:
    scenario: str
    method: str
    weight_set: str
    N: float
    matrix_all: pd.DataFrame
    costs: pd.DataFrame
    screening: pd.DataFrame
    matrix: pd.DataFrame
    weights: dict
    ranking: pd.DataFrame

    @property
    def leader(self) -> str | None:
        return None if self.ranking.empty else self.ranking.index[0]


def evaluate(ds: Dataset, scenario: str | None = None, weight_set: str = "default",
             method: str = "smarts_minmax", N: float | None = None,
             custom: dict | None = None, fixed_weights: dict | None = None) -> EvalResult:
    scenario = scenario or baseline_name(ds.config)
    m_all, costs, N_used = build_matrix(ds, scenario, N)
    scr = screen(m_all, ds.variants, ds.config.get("screening", {}))
    m = m_all[scr["pass"]]
    if fixed_weights is not None:
        ws, w = "fixed", fixed_weights
    else:
        ws, w = weights.resolve(weight_set, method, ds.config, m, custom)
    rank = mcda.run(method, m, w, ds.config)
    return EvalResult(scenario, method, ws, N_used, m_all, costs, scr, m, w, rank)


def compare_methods(ds: Dataset, scenario=None, weight_set="default", N=None, custom=None) -> pd.DataFrame:
    """Wide table: score and rank of every passed variant for every method."""
    cols = {}
    for meth in METHODS:
        r = evaluate(ds, scenario, weight_set, meth, N, custom).ranking
        cols[(meth, "score")] = r["score"]
        cols[(meth, "rank")] = r["rank"]
    df = pd.DataFrame(cols)
    if df.empty:
        return df
    df.columns = pd.MultiIndex.from_tuples(df.columns)
    return df.sort_values((list(METHODS)[0], "rank"))


def budget_check(ds: Dataset) -> pd.DataFrame:
    """C4 §2b/2c: scenario cost must not exceed growth_limit × baseline estimate (AACE Class 3: 130%)."""
    b = ds.config.get("budget", {})
    limit = float(b.get("growth_limit") or 1.3)
    absolute = b.get("absolute_eur")
    bname = baseline_name(ds.config)
    base_m, _, base_N = build_matrix(ds, bname)
    base_cost = base_m["price"]
    rows = []
    for sc in scenario_names(ds.config):
        # price-fluctuation effect only (same batch size as the baseline) → the 130 % rule
        price_same_N = build_matrix(ds, sc, N=base_N)[0]["price"]
        # full scenario cost (incl. the scenario's own batch size N)
        price_full, _, n_sc = build_matrix(ds, sc)
        price_full = price_full["price"]
        for vid in base_cost.index:
            ratio = price_same_N[vid] / base_cost[vid] if base_cost[vid] else np.nan
            flags = []
            if ratio > limit + 1e-9:
                flags.append(f"price growth > {limit:.0%}")
            if absolute is not None and price_full[vid] > float(absolute):
                flags.append(f"> budget {float(absolute):,.0f} €")
            rows.append({"scenario": sc, "id": vid,
                         f"c(N={base_N:g}) €": price_same_N[vid], "price growth": ratio,
                         "N": n_sc, "c(N) at scenario N €": price_full[vid],
                         "status": "; ".join(flags) or "OK"})
    return pd.DataFrame(rows)


def stability(ds: Dataset, methods=None, weight_sets=None, scenarios=None, custom=None):
    """Run every method × weight set × scenario. Returns (long runs table, summary per variant)."""
    methods = methods or list(METHODS)
    weight_sets = weight_sets or ROBUST_WEIGHT_SETS
    scenarios = scenarios or scenario_names(ds.config)
    rows = []
    for sc, ws, meth in itertools.product(scenarios, weight_sets, methods):
        r = evaluate(ds, sc, ws, meth, custom=custom)
        for vid, rr in r.ranking.iterrows():
            rows.append({"scenario": sc, "weight_set": ws, "method": meth, "id": vid,
                         "rank": int(rr["rank"]), "score": float(rr["score"])})
        for vid in r.screening.index[~r.screening["pass"]]:
            rows.append({"scenario": sc, "weight_set": ws, "method": meth, "id": vid,
                         "rank": np.nan, "score": np.nan})
    runs = pd.DataFrame(rows)
    n_runs = len(scenarios) * len(weight_sets) * len(methods)
    if runs.empty:
        return runs, pd.DataFrame()
    g = runs.groupby("id")
    summary = pd.DataFrame({
        "rank-1 share": g["rank"].apply(lambda s: (s == 1).sum() / n_runs),
        "top-3 share": g["rank"].apply(lambda s: (s <= 3).sum() / n_runs),
        "mean rank": g["rank"].mean(),
        "worst rank": g["rank"].max(),
        "screened out": g["rank"].apply(lambda s: s.isna().sum() / n_runs),
    }).sort_values(["rank-1 share", "mean rank"], ascending=[False, True])
    return runs, summary


def _perturbed(w: dict, key: str, new: float) -> dict:
    rest = 1 - w[key]
    out = {}
    for k in CRIT_KEYS:
        if k == key:
            out[k] = new
        elif rest > 1e-12:
            out[k] = w[k] * (1 - new) / rest
        else:
            out[k] = (1 - new) / (len(CRIT_KEYS) - 1)
    return out


def oat_sensitivity(ds: Dataset, scenario=None, weight_set="default", method="smarts_minmax",
                    custom=None, step: float = 0.005) -> pd.DataFrame:
    """C4 §5.2: one-at-a-time weight perturbation – smallest change of each weight (others rescaled
    proportionally) that changes the rank-1 variant."""
    base = evaluate(ds, scenario, weight_set, method, custom=custom)
    leader = base.leader
    rows = []
    for k in CRIT_KEYS:
        w0 = base.weights[k]
        res = {"criterion": k, "weight %": w0 * 100}
        for sign, label in ((+1, "increase"), (-1, "decrease")):
            found, new_leader = None, None
            new = w0
            while True:
                new = round(new + sign * step, 6)
                if new < 0 or new > 1:
                    break
                r = mcda.run(method, base.matrix, _perturbed(base.weights, k, new), ds.config)
                if not r.empty and r.index[0] != leader:
                    found, new_leader = new, r.index[0]
                    break
            res[f"{label} needed (pp)"] = np.nan if found is None else abs(found - w0) * 100
            res[f"new leader on {label}"] = new_leader or "– (stable)"
        rows.append(res)
    df = pd.DataFrame(rows).set_index("criterion")
    df.attrs["leader"] = leader
    return df


def rank_reversal_test(ds: Dataset, scenario=None, weight_set="default", custom=None) -> pd.DataFrame:
    """C4 §3, §6.3: remove one variant at a time (weights held fixed) and count how many pairs of the
    remaining variants swap order. Fixed-bounds SMARTS should always give 0."""
    rows = []
    for meth in METHODS:
        full = evaluate(ds, scenario, weight_set, meth, custom=custom)
        order = list(full.ranking.index)
        for removed in order:
            sub = full.matrix.drop(index=removed)
            r = mcda.run(meth, sub, full.weights, ds.config)
            new_pos = {vid: i for i, vid in enumerate(r.index)}
            rest = [v for v in order if v != removed]
            swaps = sum(1 for a, b in itertools.combinations(rest, 2) if new_pos[a] > new_pos[b])
            old_top = rest[0] if rest else None
            rows.append({"method": meth, "removed": removed, "pairs reversed": swaps,
                         "leader changed": bool(rest) and r.index[0] != old_top})
    return pd.DataFrame(rows)


def kendall_tau(a: pd.Series, b: pd.Series) -> float:
    idx = a.index.intersection(b.index)
    if len(idx) < 2:
        return float("nan")
    x, y = a[idx].values, b[idx].values
    conc = disc = 0
    for i, j in itertools.combinations(range(len(idx)), 2):
        s = np.sign(x[i] - x[j]) * np.sign(y[i] - y[j])
        conc += s > 0
        disc += s < 0
    tot = conc + disc
    return (conc - disc) / tot if tot else float("nan")


def method_agreement(ds: Dataset, scenario=None, weight_set="default", N=None, custom=None):
    """Spearman and Kendall correlation between the method rankings (C4 §5.2 'consistency')."""
    ranks = {}
    for meth in METHODS:
        ranks[meth] = evaluate(ds, scenario, weight_set, meth, N, custom).ranking["rank"]
    R = pd.DataFrame(ranks)
    spearman = R.rank().corr(method="pearson") if len(R) > 1 else pd.DataFrame()
    kendall = pd.DataFrame({a: {b: kendall_tau(R[a], R[b]) for b in R} for a in R})
    return R, spearman, kendall
