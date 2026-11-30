"""Weights: SMARTS swing weights, Rank Sum weights (C2 §2–3) and CRITIC objective weights (C2 §4)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .criteria import CRIT, CRIT_KEYS


def normalize(w: dict[str, float]) -> dict[str, float]:
    w = {k: max(float(w.get(k, 0) or 0), 0.0) for k in CRIT_KEYS}
    s = sum(w.values())
    if s <= 0:
        return {k: 1 / len(CRIT_KEYS) for k in CRIT_KEYS}
    return {k: v / s for k, v in w.items()}


def swing_weights(swings: dict[str, float]) -> dict[str, float]:
    """w_j = swing_j / Σ swing  (C2 §2.2)."""
    return normalize(swings)


def rank_sum_weights(ranks: dict[str, float]) -> dict[str, float]:
    """Rank Sum: w_j ∝ (n + 1 − R_j), normalised (= 2(n+1−R_j) / n(n+1) without ties)."""
    n = len(CRIT_KEYS)
    return normalize({k: n + 1 - float(ranks[k]) for k in CRIT_KEYS})


def directed_minmax(matrix: pd.DataFrame) -> pd.DataFrame:
    """x' = (x − min)/(max − min) for benefit, (max − x)/(max − min) for cost; constant columns → 1."""
    out = pd.DataFrame(index=matrix.index)
    for k in CRIT_KEYS:
        col = matrix[k].astype(float)
        lo, hi = col.min(), col.max()
        if hi - lo <= 1e-12:
            out[k] = 1.0
        else:
            out[k] = (col - lo) / (hi - lo) if CRIT[k].benefit else (hi - col) / (hi - lo)
    return out


def critic_weights(matrix: pd.DataFrame) -> dict[str, float]:
    """CRITIC: C_j = σ_j · Σ_k (1 − r_jk),  w_j = C_j / Σ C_k."""
    if len(matrix) < 3:
        return {k: 1 / len(CRIT_KEYS) for k in CRIT_KEYS}
    x = directed_minmax(matrix)
    sigma = x.std(ddof=1)
    r = x.corr().fillna(0.0)
    for k in CRIT_KEYS:
        r.loc[k, k] = 1.0
    C = {k: float(sigma[k] * (1 - r[k]).sum()) for k in CRIT_KEYS}
    if not np.isfinite(sum(C.values())) or sum(C.values()) <= 0:
        return {k: 1 / len(CRIT_KEYS) for k in CRIT_KEYS}
    return normalize(C)


def resolve(weight_set: str, method: str, config: dict, matrix: pd.DataFrame,
            custom: dict[str, float] | None = None) -> tuple[str, dict[str, float]]:
    """Return (effective weight-set name, weights)."""
    wcfg = config.get("weights", {})
    ws = weight_set
    if ws == "default":
        ws = "rank_sum" if method.startswith("topsis") else "swing"
    if ws == "swing":
        return ws, swing_weights(wcfg["smarts_swings"])
    if ws == "rank_sum":
        return ws, rank_sum_weights(wcfg["rank_sum_ranks"])
    if ws == "strict_budget":
        return ws, swing_weights(wcfg["strict_budget_swings"])
    if ws == "critic":
        return ws, critic_weights(matrix)
    if ws == "custom":
        return ws, normalize(custom or wcfg.get("custom", {}) or wcfg["smarts_swings"])
    raise ValueError(f"Unknown weight set '{weight_set}'")
