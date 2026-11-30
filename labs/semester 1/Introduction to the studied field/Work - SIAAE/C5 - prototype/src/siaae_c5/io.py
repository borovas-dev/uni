"""Loading, validating and saving the editable input data (data/*.csv, data/config.json)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .criteria import COST_INPUT_KEYS, VARIANT_COLUMNS

PACKAGE_DIR = Path(__file__).resolve().parent
SAMPLE_DIR = PACKAGE_DIR / "sample_data"
FILES = ("variants.csv", "cost_inputs.csv", "config.json")


def project_root() -> Path:
    # src/siaae_c5/ -> project root (editable install). Fallback: current directory.
    root = PACKAGE_DIR.parent.parent
    return root if (root / "pyproject.toml").exists() else Path.cwd()


def data_dir() -> Path:
    env = os.environ.get("C5_DATA_DIR")
    d = Path(env) if env else project_root() / "data"
    if not all((d / f).exists() for f in FILES):
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            if not (d / f).exists():
                shutil.copy(SAMPLE_DIR / f, d / f)
    return d


NUMERIC_VARIANT_COLS = ["E", "Rm", "Rm_lo", "Rm_hi", "d", "KIc", "KIc_lo", "KIc_hi"]


@dataclass
class Dataset:
    variants: pd.DataFrame
    costs: pd.DataFrame
    config: dict
    messages: list[str] = field(default_factory=list)

    def copy(self) -> "Dataset":
        return Dataset(self.variants.copy(), self.costs.copy(), copy.deepcopy(self.config), list(self.messages))

    @property
    def illustrative_ids(self) -> list[str]:
        s = self.variants["status"].fillna("").astype(str).str.lower()
        return list(self.variants.loc[s != "sourced", "id"])


def _to_bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes", "y", "x")
    try:
        return bool(v) and not pd.isna(v)
    except (TypeError, ValueError):
        return bool(v)


def clean(variants: pd.DataFrame, costs: pd.DataFrame, config: dict) -> Dataset:
    """Normalise types, fill bounds, sync cost rows with variants. Returns Dataset with messages."""
    msgs: list[str] = []
    v = variants.copy()
    for col in VARIANT_COLUMNS:
        if col not in v.columns:
            v[col] = None
    v = v[list(VARIANT_COLUMNS)]
    v = v[v["id"].notna() & (v["id"].astype(str).str.strip() != "")].copy()
    v["id"] = v["id"].astype(str).str.strip()
    dup = v["id"][v["id"].duplicated()].unique()
    if len(dup):
        msgs.append(f"Duplicate variant ids removed (kept first): {', '.join(dup)}")
        v = v.drop_duplicates("id")
    for col in NUMERIC_VARIANT_COLS:
        v[col] = pd.to_numeric(v[col], errors="coerce").astype(float)
    for base in ("Rm", "KIc"):  # missing bounds = nominal
        for suf in ("_lo", "_hi"):
            v[base + suf] = v[base + suf].fillna(v[base])
    v["excluded"] = v["excluded"].map(_to_bool)
    v["process_type"] = v["process_type"].fillna("CNC").astype(str).str.upper().str.strip()
    v["status"] = v["status"].fillna("illustrative").replace("", "illustrative")
    for col in ("material", "process", "exclusion_reason", "source"):
        v[col] = v[col].astype(object).where(v[col].notna(), "").astype(str)
    missing = v.loc[v[["E", "Rm", "d", "KIc"]].isna().any(axis=1), "id"].tolist()
    if missing:
        msgs.append(f"Variants with missing E/Rm/d/KIc (they will fail screening): {', '.join(missing)}")

    c = costs.copy()
    for col in ["id"] + COST_INPUT_KEYS:
        if col not in c.columns:
            c[col] = None
    c = c[["id"] + COST_INPUT_KEYS]
    c = c[c["id"].notna()].copy()
    c["id"] = c["id"].astype(str).str.strip()
    c = c.drop_duplicates("id")
    for col in COST_INPUT_KEYS:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    orphan = sorted(set(c["id"]) - set(v["id"]))
    if orphan:
        msgs.append(f"Cost rows without a variant were ignored: {', '.join(orphan)}")
        c = c[c["id"].isin(v["id"])]
    for vid in v["id"]:
        if vid not in set(c["id"]):
            ptype = v.loc[v["id"] == vid, "process_type"].iloc[0]
            same = c[c["id"].isin(v.loc[v["process_type"] == ptype, "id"])]
            template = same.iloc[0] if len(same) else (c.iloc[0] if len(c) else pd.Series({k: 0.0 for k in COST_INPUT_KEYS}))
            row = template.copy()
            row["id"] = vid
            c = pd.concat([c, row.to_frame().T], ignore_index=True)
            msgs.append(f"'{vid}' had no cost inputs – copied a {ptype} template row; please review it.")
    for col in COST_INPUT_KEYS:
        c[col] = pd.to_numeric(c[col], errors="coerce").astype(float)
    order = {k: i for i, k in enumerate(v["id"])}
    c = c.sort_values("id", key=lambda s: s.map(order)).reset_index(drop=True)
    return Dataset(v.reset_index(drop=True), c, config, msgs)


def load(directory: Path | None = None) -> Dataset:
    d = Path(directory) if directory else data_dir()
    variants = pd.read_csv(d / "variants.csv")
    costs = pd.read_csv(d / "cost_inputs.csv")
    config = json.loads((d / "config.json").read_text(encoding="utf-8"))
    return clean(variants, costs, config)


def load_sample() -> Dataset:
    return load(SAMPLE_DIR)


def save(ds: Dataset, directory: Path | None = None) -> Path:
    d = Path(directory) if directory else data_dir()
    d.mkdir(parents=True, exist_ok=True)
    ds.variants.to_csv(d / "variants.csv", index=False)
    ds.costs.to_csv(d / "cost_inputs.csv", index=False)
    (d / "config.json").write_text(json.dumps(ds.config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return d


def reset_to_sample(directory: Path | None = None) -> Path:
    d = Path(directory) if directory else data_dir()
    for f in FILES:
        shutil.copy(SAMPLE_DIR / f, d / f)
    return d


def file_hashes(directory: Path | None = None) -> dict[str, str]:
    d = Path(directory) if directory else data_dir()
    return {f: hashlib.sha256((d / f).read_bytes()).hexdigest()[:16] for f in FILES}


def export_inputs_xlsx(ds: Dataset, path_or_buffer) -> None:
    flat = []
    def walk(prefix, obj):
        if isinstance(obj, dict):
            for k, val in obj.items():
                walk(f"{prefix}.{k}" if prefix else k, val)
        else:
            flat.append({"key": prefix, "value": json.dumps(obj)})
    walk("", ds.config)
    with pd.ExcelWriter(path_or_buffer, engine="openpyxl") as xw:
        ds.variants.to_excel(xw, sheet_name="variants", index=False)
        ds.costs.to_excel(xw, sheet_name="cost_inputs", index=False)
        pd.DataFrame(flat).to_excel(xw, sheet_name="config", index=False)


def import_inputs_xlsx(path_or_buffer, base_config: dict) -> Dataset:
    sheets = pd.read_excel(path_or_buffer, sheet_name=None, engine="openpyxl")
    cfg = copy.deepcopy(base_config)
    if "config" in sheets:
        for _, r in sheets["config"].iterrows():
            if isinstance(r.get("key"), str) and not r["key"].startswith("_"):
                set_config_value(cfg, r["key"], str(r["value"]))
    return clean(sheets["variants"], sheets["cost_inputs"], cfg)


def parse_value(text: str):
    t = text.strip()
    if t.lower() in ("null", "none", ""):
        return None
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return t


def set_config_value(cfg: dict, dotted_key: str, value_text: str) -> None:
    parts = dotted_key.split(".")
    node = cfg
    for p in parts[:-1]:
        node = node.setdefault(p, {})
    node[parts[-1]] = parse_value(value_text)


def set_table_value(ds: Dataset, table: str, vid: str, column: str, value_text: str) -> Dataset:
    df = ds.variants if table in ("variants", "variant", "v") else ds.costs
    if column not in df.columns:
        raise KeyError(f"Unknown column '{column}'. Available: {', '.join(df.columns)}")
    if vid not in set(df["id"]):
        if table in ("variants", "variant", "v"):
            df.loc[len(df), "id"] = vid
        else:
            raise KeyError(f"Unknown variant id '{vid}'")
    val = parse_value(value_text)
    df[column] = df[column].astype(object)
    df.loc[df["id"] == vid, column] = val
    return clean(ds.variants, ds.costs, ds.config)
