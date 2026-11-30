"""Hard screening before any ranking (C1 §1.1, C4 §6.1, C4 §3a/3c)."""
from __future__ import annotations

import math

import pandas as pd


def _num(v):
    try:
        v = float(v)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def screen(matrix: pd.DataFrame, variants: pd.DataFrame, thresholds: dict) -> pd.DataFrame:
    """matrix: index id, columns E, Rm, KIc, d, price (scenario-adjusted).
    Returns a table with pass flag and human-readable reasons."""
    E_min, Rm_min, K_min = (_num(thresholds.get(k)) for k in ("E_min", "Rm_min", "KIc_min"))
    d_max, p_max = _num(thresholds.get("d_max")), _num(thresholds.get("price_max"))
    vinfo = variants.set_index("id")
    rows = []
    for vid, r in matrix.iterrows():
        reasons = []
        if bool(vinfo.loc[vid, "excluded"]):
            why = vinfo.loc[vid, "exclusion_reason"] or "marked unsafe"
            reasons.append(f"excluded: {why}")
        for key, label in (("E", "E"), ("Rm", "Rm"), ("KIc", "KIc"), ("d", "d")):
            if pd.isna(r[key]):
                reasons.append(f"{label} missing")
        if E_min is not None and r["E"] < E_min:
            reasons.append(f"E {r['E']:.1f} < {E_min:g} GPa")
        if Rm_min is not None and r["Rm"] < Rm_min:
            reasons.append(f"Rm {r['Rm']:.0f} < {Rm_min:g} MPa")
        if K_min is not None and r["KIc"] < K_min:
            reasons.append(f"KIc {r['KIc']:.1f} < {K_min:g} MPa√m")
        if d_max is not None and r["d"] > d_max:
            reasons.append(f"d {r['d']:.2f} > {d_max:g} Mg/m³")
        if p_max is not None and r["price"] > p_max:
            reasons.append(f"c(N) {r['price']:.0f} > {p_max:g} €")
        rows.append({"id": vid, "pass": not reasons, "reasons": "; ".join(reasons) or "OK"})
    return pd.DataFrame(rows).set_index("id")
