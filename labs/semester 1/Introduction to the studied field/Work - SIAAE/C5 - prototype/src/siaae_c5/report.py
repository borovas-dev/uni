"""Full reproducible export: every table (CSV + one XLSX), an HTML report with charts and run_info.json."""
from __future__ import annotations

import json
import platform
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import __version__, analysis, charts
from .criteria import METHODS
from .io import Dataset, data_dir, file_hashes
from .pareto import pareto_mask


def collect(ds: Dataset, scenario=None, weight_set="default", N=None, custom=None) -> dict:
    scenario = scenario or analysis.baseline_name(ds.config)
    primary = analysis.evaluate(ds, scenario, weight_set, "smarts_minmax", N, custom)
    compare = analysis.compare_methods(ds, scenario, weight_set, N, custom)
    runs, summary = analysis.stability(ds, custom=custom)
    R, spearman, kendall = analysis.method_agreement(ds, scenario, weight_set, N, custom)
    oat = {m: analysis.oat_sensitivity(ds, scenario, weight_set, m, custom) for m in METHODS}
    pareto_df = primary.matrix_all.join(primary.costs[["mass_kg"]]).join(primary.screening["pass"])
    pareto_df = pareto_df[pareto_df["pass"]]
    pareto_df["pareto"] = pareto_mask(pareto_df, ["mass_kg", "price"]) if len(pareto_df) else []
    return {
        "scenario": scenario, "weight_set": weight_set, "primary": primary, "compare": compare,
        "runs": runs, "stability": summary, "spearman": spearman, "kendall": kendall, "oat": oat,
        "rank_reversal": analysis.rank_reversal_test(ds, scenario, weight_set, custom),
        "budget": analysis.budget_check(ds), "pareto": pareto_df,
    }


def write_report(ds: Dataset, out: Path, scenario=None, weight_set="default", N=None, custom=None) -> Path:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = collect(ds, scenario, weight_set, N, custom)
    p = res["primary"]
    flat_compare = res["compare"].copy()
    flat_compare.columns = [f"{a}_{b}" for a, b in flat_compare.columns]
    tables = {
        "inputs_variants": ds.variants, "inputs_cost": ds.costs,
        "cost_breakdown": p.costs.reset_index(), "decision_matrix": p.matrix_all.reset_index(),
        "screening": p.screening.reset_index(), "ranking_methods": flat_compare.reset_index(),
        "weights": pd.DataFrame([p.weights]),
        "stability_summary": res["stability"].reset_index(), "stability_runs": res["runs"],
        "spearman": res["spearman"].reset_index(), "kendall": res["kendall"].reset_index(),
        "rank_reversal": res["rank_reversal"], "budget_check": res["budget"],
        "pareto": res["pareto"].reset_index(),
    }
    for m, df in res["oat"].items():
        tables[f"oat_{m}"] = df.reset_index()
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    with pd.ExcelWriter(out / "results.xlsx", engine="openpyxl") as xw:
        for name, df in tables.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)

    figs = [charts.cost_breakdown(p.costs), charts.method_scores(res["compare"]),
            charts.contributions(p.ranking), charts.weights_bar(p.weights),
            charts.rank1_share(res["stability"]), charts.rank_heatmap(res["runs"]),
            charts.pareto(res["pareto"])]
    illus = ds.illustrative_ids
    html = [f"<html><head><meta charset='utf-8'><title>C5 report</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:1100px;margin:auto;padding:16px}"
            "table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #ddd;padding:4px 8px}"
            ".warn{background:#fff4d6;border:1px solid #e8c55a;padding:10px;border-radius:6px}</style></head><body>",
            f"<h1>C5 prototype report</h1><p>Generated {datetime.now():%Y-%m-%d %H:%M}, scenario "
            f"<b>{res['scenario']}</b>, weights <b>{weight_set}</b>, N = {p.N:g}.</p>"]
    if illus:
        html.append(f"<p class='warn'><b>ILLUSTRATIVE DATA</b> – {len(illus)} of {len(ds.variants)} variants are not "
                    "sourced values. Do not cite these results as engineering conclusions.</p>")
    html.append("<h2>Screening</h2>" + p.screening.to_html())
    html.append("<h2>Ranking by method</h2>" + res["compare"].round(3).to_html())
    html.append("<h2>Rank stability</h2>" + res["stability"].round(3).to_html())
    html.append("<h2>Budget check (C4 §2)</h2>" + res["budget"].round(3).to_html(index=False))
    for i, f in enumerate(figs):
        html.append(f.to_html(full_html=False, include_plotlyjs=(i == 0)))
    html.append("</body></html>")
    (out / "report.html").write_text("\n".join(html), encoding="utf-8")

    info = {"generated": datetime.now().isoformat(timespec="seconds"), "c5_version": __version__,
            "python": platform.python_version(), "data_dir": str(data_dir()),
            "input_sha256_16": file_hashes(), "scenario": res["scenario"], "weight_set": weight_set,
            "N": p.N, "illustrative_variants": illus}
    (out / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return out
