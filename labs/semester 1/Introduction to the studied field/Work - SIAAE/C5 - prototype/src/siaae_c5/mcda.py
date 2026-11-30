"""MCDA methods: SMARTS (min–max and fixed bounds) and TOPSIS (vector and min–max normalisation)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .criteria import CRIT, CRIT_KEYS
from .weights import directed_minmax


def smarts_values(matrix: pd.DataFrame, bounds: dict[str, list[float]] | None = None) -> pd.DataFrame:
    """Value scores 0–100 (C2 §2.1).

    max-desired: v = (x − min)/(max − min)·100 ; min-desired: v = (max − x)/(max − min)·100
    bounds=None → min/max taken from the data (min–max SMARTS);
    bounds given → fixed reference range per criterion, clipped to 0–100 (rank-reversal resistant).
    """
    v = pd.DataFrame(index=matrix.index)
    for k in CRIT_KEYS:
        x = matrix[k].astype(float)
        if bounds is not None:
            lo, hi = float(bounds[k][0]), float(bounds[k][1])
        else:
            lo, hi = x.min(), x.max()
        if hi - lo <= 1e-12:
            v[k] = 100.0
            continue
        s = (x - lo) / (hi - lo) if CRIT[k].benefit else (hi - x) / (hi - lo)
        v[k] = (s * 100).clip(0, 100)
    return v


def smarts(matrix: pd.DataFrame, w: dict[str, float], bounds=None) -> pd.DataFrame:
    """U_i = Σ_j w_j · v_ij. Returns score plus per-criterion contributions."""
    v = smarts_values(matrix, bounds)
    contrib = v.mul(pd.Series(w))[CRIT_KEYS]
    out = contrib.add_prefix("contrib_")
    out.insert(0, "score", contrib.sum(axis=1))
    return out


def topsis(matrix: pd.DataFrame, w: dict[str, float], norm: str = "vector") -> pd.DataFrame:
    """C_i = d⁻_i / (d⁺_i + d⁻_i), Euclidean distances."""
    x = matrix[CRIT_KEYS].astype(float)
    wv = np.array([w[k] for k in CRIT_KEYS])
    if norm == "vector":
        denom = np.sqrt((x ** 2).sum())
        r = x / denom.replace(0, 1)
        v = r * wv
        ideal = np.array([v[k].max() if CRIT[k].benefit else v[k].min() for k in CRIT_KEYS])
        anti = np.array([v[k].min() if CRIT[k].benefit else v[k].max() for k in CRIT_KEYS])
    elif norm == "minmax":
        r = directed_minmax(x)  # already oriented: higher = better
        v = r * wv
        ideal, anti = v.max().values, v.min().values
    else:
        raise ValueError(norm)
    dp = np.sqrt(((v.values - ideal) ** 2).sum(axis=1))
    dm = np.sqrt(((v.values - anti) ** 2).sum(axis=1))
    tot = dp + dm
    c = np.where(tot > 0, dm / np.where(tot > 0, tot, 1), 0.5)
    return pd.DataFrame({"score": c, "d_plus": dp, "d_minus": dm}, index=matrix.index)


def run(method: str, matrix: pd.DataFrame, w: dict[str, float], config: dict) -> pd.DataFrame:
    if len(matrix) == 0:
        return pd.DataFrame(columns=["score", "rank"])
    if method == "smarts_minmax":
        out = smarts(matrix, w)
    elif method == "smarts_fixed":
        out = smarts(matrix, w, bounds=config["fixed_bounds"])
    elif method == "topsis_vector":
        out = topsis(matrix, w, "vector")
    elif method == "topsis_minmax":
        out = topsis(matrix, w, "minmax")
    else:
        raise ValueError(f"Unknown method '{method}'")
    out.insert(1, "rank", out["score"].rank(ascending=False, method="min").astype(int))
    return out.sort_values(["rank", "score"], ascending=[True, False])
