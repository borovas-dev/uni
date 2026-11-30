"""C3 cost model: c(N) = cL + cM + cE + cI + cS/N + cP + cQ + cF."""
from __future__ import annotations

import math

import pandas as pd


def _f(row, key, default=0.0) -> float:
    v = row.get(key, default)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return default if math.isnan(v) else v


def machine_rate(row, hours_per_year: float = 8760.0) -> float:
    """rI = {[(pI / aI) + mI] / (yI · uI)} + oI   [€/h]"""
    pI, aI, mI, uI, oI = (_f(row, k) for k in ("pI", "aI", "mI", "uI", "oI"))
    denom = hours_per_year * uI
    fixed = ((pI / aI if aI > 0 else 0.0) + mI) / denom if denom > 0 else 0.0
    return fixed + oI


def unit_cost(row, N: float, mass_kg: float, *, hours_per_year: float = 8760.0,
              vm_factor: float = 0.0, cost_factor: float = 0.0) -> dict[str, float]:
    """Return every C3 component for one variant.

    vm_factor   – relative change of the material market value vM (C4 row 'vM'), e.g. +0.3
    cost_factor – relative change applied to all NON-material components (C4 row 'c(N)'),
                  so a scenario's material and other price shifts are not double counted.
    """
    N = max(float(N), 1.0)
    k = 1.0 + cost_factor
    sL, nL, tL, tI = (_f(row, x) for x in ("sL", "nL", "tL", "tI"))
    vM = _f(row, "vM") * (1.0 + vm_factor)
    rI = machine_rate(row, hours_per_year)

    cL = sL * nL * tL * k
    cM = mass_kg * vM * _f(row, "BTF", 1.0)
    cE = tI * (_f(row, "eI") * _f(row, "P_kW") + _f(row, "gc") * _f(row, "gp")) * k
    cI = tI * rI * k
    cS = _f(row, "tS") * (sL + rI) * k
    cP = (_f(row, "rP") + _f(row, "hP") + _f(row, "sP")) * k
    cQ = _f(row, "cQ") * k
    base = cL + cM + cE + cI + cS / N + cP + cQ
    cF = _f(row, "W") * base
    return {
        "mass_kg": mass_kg, "rI": rI,
        "cL": cL, "cM": cM, "cE": cE, "cI": cI, "cS": cS, "cS/N": cS / N,
        "cP": cP, "cQ": cQ, "cF": cF, "c(N)": base + cF,
    }


def part_mass(variant_row, cost_row, volume_cm3: float) -> float:
    m = _f(cost_row, "M_kg", float("nan"))
    if not math.isnan(m) and m > 0:
        return m
    return _f(variant_row, "d") * volume_cm3 / 1000.0  # Mg/m³ = g/cm³


def cost_table(variants: pd.DataFrame, costs: pd.DataFrame, config: dict, N: float,
               vm_factor: float = 0.0, cost_factor: float = 0.0) -> pd.DataFrame:
    part = config.get("part", {})
    vol = float(part.get("volume_cm3", 100))
    hpy = float(part.get("hours_per_year", 8760))
    vrows = variants.set_index("id")
    out = []
    for _, crow in costs.iterrows():
        vid = crow["id"]
        if vid not in vrows.index:
            continue
        m = part_mass(vrows.loc[vid], crow, vol)
        res = unit_cost(crow, N, m, hours_per_year=hpy, vm_factor=vm_factor, cost_factor=cost_factor)
        out.append({"id": vid, **res})
    return pd.DataFrame(out).set_index("id")
