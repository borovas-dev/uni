"""Criteria definitions (C2 §1.1) and cost-model field glossary (C3)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Criterion:
    key: str
    name: str
    unit: str
    benefit: bool  # True = higher is better, False = lower is better

    @property
    def direction(self) -> str:
        return "max" if self.benefit else "min"


CRITERIA: list[Criterion] = [
    Criterion("E", "Young's modulus", "GPa", True),
    Criterion("Rm", "Tensile strength", "MPa", True),
    Criterion("KIc", "Fracture toughness", "MPa·√m", True),
    Criterion("d", "Density", "Mg/m³", False),
    Criterion("price", "Unit cost c(N)", "€", False),
]
CRIT_KEYS = [c.key for c in CRITERIA]
CRIT = {c.key: c for c in CRITERIA}

# Variant (material–process) table columns
VARIANT_COLUMNS = {
    "id": "Unique short identifier (used to link cost inputs)",
    "material": "Material / alloy name",
    "process": "Manufacturing process description",
    "process_type": "CNC or AM (AM variants get the extra 'lower AM bound' knock-down in the stress scenario)",
    "E": "Young's modulus [GPa]",
    "Rm": "Tensile strength, nominal [MPa]",
    "Rm_lo": "Tensile strength, lower bound [MPa]",
    "Rm_hi": "Tensile strength, upper bound [MPa]",
    "d": "Density [Mg/m³] (= g/cm³)",
    "KIc": "Fracture toughness, nominal [MPa·√m]",
    "KIc_lo": "Fracture toughness, lower bound [MPa·√m]",
    "KIc_hi": "Fracture toughness, upper bound [MPa·√m]",
    "excluded": "True = discarded as unsafe (C4 §3a/3c) regardless of scores",
    "exclusion_reason": "Why it was excluded",
    "status": "illustrative / estimated / sourced",
    "source": "Where the numbers come from",
}

# Cost-model inputs (C3). (symbol, description, unit)
COST_FIELDS: dict[str, tuple[str, str]] = {
    "M_kg": ("Weight of final product (blank = density × part volume)", "kg"),
    "vM": ("Market value of the material", "€/kg"),
    "BTF": ("Buy-to-fly ratio (material bought / material in part)", "–"),
    "sL": ("Salary of an employee", "€/h"),
    "nL": ("Number of employees per unit", "–"),
    "tL": ("Active supervision time per unit", "h"),
    "tI": ("Machine working time per unit", "h"),
    "P_kW": ("Power of the machine(s) (called pI in C3's energy formula)", "kW"),
    "eI": ("Energy price", "€/kWh"),
    "gc": ("Inert gas consumption rate", "kg/h"),
    "gp": ("Inert gas price", "€/kg"),
    "pI": ("Price of infrastructure & machines", "€"),
    "aI": ("Amortisation time of the machine", "years"),
    "mI": ("Yearly maintenance cost", "€/year"),
    "uI": ("Machine usage rate (0–1)", "–"),
    "oI": ("Overhead rate", "€/h"),
    "tS": ("Setup & calibration time per batch", "h"),
    "rP": ("Support removal & cutting cost", "€"),
    "hP": ("Heat / high-temperature processing cost", "€"),
    "sP": ("Surface & shape refinement cost", "€"),
    "cQ": ("Quality control cost per unit", "€"),
    "W": ("Expected rejection / defect rate (0–1)", "–"),
}
COST_INPUT_KEYS = list(COST_FIELDS)

COST_COMPONENTS = {
    "cL": "Labour",
    "cM": "Material",
    "cE": "Energy & gas",
    "cI": "Infrastructure & machinery",
    "cS/N": "Setup (per unit)",
    "cP": "Post-processing",
    "cQ": "Quality control",
    "cF": "Flaws / scrap",
}

METHODS = {
    "smarts_minmax": "SMARTS (min–max)",
    "smarts_fixed": "SMARTS (fixed bounds, rank-reversal resistant)",
    "topsis_vector": "TOPSIS (vector norm.)",
    "topsis_minmax": "TOPSIS (min–max norm.)",
}

WEIGHT_SETS = {
    "default": "Method default (SMARTS → swing, TOPSIS → Rank Sum)",
    "swing": "SMARTS swing weights (C2 §3.1)",
    "rank_sum": "Rank Sum weights (C2 §3.2)",
    "critic": "CRITIC objective weights (C2 §4)",
    "strict_budget": "Strict-budget profile (C4 §2d)",
    "custom": "Custom",
}

MECH_MODES = {
    "upper": "Upper bound",
    "nominal": "Nominal",
    "lower": "Lower bound",
    "lower_am": "Lower bound + AM knock-down",
}
