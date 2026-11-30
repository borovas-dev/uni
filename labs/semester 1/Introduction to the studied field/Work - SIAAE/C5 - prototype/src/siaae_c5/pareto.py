"""Pareto (non-dominated) set for the mass-versus-cost trade-off (project brief, C3 §2)."""
from __future__ import annotations

import pandas as pd


def pareto_mask(df: pd.DataFrame, minimize: list[str], maximize: list[str] | None = None) -> pd.Series:
    """True for rows not dominated by any other row."""
    maximize = maximize or []
    vals = df[minimize + maximize].astype(float).copy()
    for c in maximize:
        vals[c] = -vals[c]  # turn into minimisation
    arr = vals.values
    keep = []
    for i in range(len(arr)):
        dominated = False
        for j in range(len(arr)):
            if i != j and (arr[j] <= arr[i]).all() and (arr[j] < arr[i]).any():
                dominated = True
                break
        keep.append(not dominated)
    return pd.Series(keep, index=df.index, name="pareto")
