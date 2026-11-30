"""Streamlit GUI for the C5 prototype. Start with `c5 gui` (or ./run_gui.sh / run_gui.bat)."""
from __future__ import annotations

import copy
import io as _bio
import json
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

from siaae_c5 import analysis, charts, io, report
from siaae_c5.criteria import (COST_COMPONENTS, COST_FIELDS, CRIT, CRIT_KEYS, MECH_MODES, METHODS,
                               VARIANT_COLUMNS, WEIGHT_SETS)
from siaae_c5.pareto import pareto_mask

st.set_page_config(page_title="C5 – SIAAE prototype", layout="wide", page_icon="🛰️")
st.markdown("""<style>
div[data-testid="stMetricValue"] {font-size: 1.5rem;}
div[data-testid="stMetricValue"] > div, div[data-testid="stMetricLabel"] div, div[data-testid="stMetricLabel"] p
  {white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
   overflow-wrap: anywhere; line-height: 1.25;}
.block-container {padding-top: 1.6rem;}
</style>""", unsafe_allow_html=True)

ss = st.session_state


def chart(container, fig, key: str) -> None:
    """Show a Plotly figure with its title as a Streamlit heading instead of inside the plot, so the title can
    never overlap the legend or the hover toolbar, and long titles wrap instead of being clipped."""
    title = fig.layout.title.text
    if title:
        container.markdown(f"**{title}**")
        fig.update_layout(title=None, margin=dict(t=44))  # room for the hover toolbar
    container.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})



# ------------------------------------------------------------------ state
def load_from_disk():
    ds = io.load()
    ss.disk = ds.copy()
    ss.base = ds.copy()
    ss.ver = ss.get("ver", 0) + 1


if "base" not in ss:
    load_from_disk()


def K(name: str) -> str:  # widget keys are versioned so that reload/reset refreshes every input
    return f"{name}__{ss.ver}"


def _canon_df(df: pd.DataFrame) -> str:
    d = df.reset_index(drop=True).copy()
    for c in d.columns:
        num = pd.to_numeric(d[c], errors="coerce")
        if num.notna().sum() == d[c].notna().sum() and d[c].dtype != bool:
            d[c] = num.astype(float).round(9)
        else:
            d[c] = d[c].astype(str)
    return d.to_csv(index=False)


def _canon_cfg(cfg_: dict) -> str:
    return json.dumps(json.loads(json.dumps(cfg_, default=str), parse_int=float), sort_keys=True)


def same(a: io.Dataset, b: io.Dataset) -> bool:
    return (_canon_df(a.variants) == _canon_df(b.variants) and _canon_df(a.costs) == _canon_df(b.costs)
            and _canon_cfg(a.config) == _canon_cfg(b.config))


base: io.Dataset = ss.base
cfg = copy.deepcopy(base.config)

st.title("🛰️ C5 – material & process selection prototype")
st.caption("Cost model (C3) → screening → SMARTS / TOPSIS / CRITIC ranking (C1, C2) → scenarios & robustness (C4). "
           "Every number can be edited; nothing is final until you press **Save** in the sidebar.")
banner = st.empty()

tabs = st.tabs(["🏁 Overview", "📋 Data", "💶 Cost model", "🚦 Screening", "🏆 Ranking",
                "🌪️ Scenarios & robustness", "⚖️ Pareto", "📤 Export", "❓ Help"])
T_OVER, T_DATA, T_COST, T_SCREEN, T_RANK, T_SCEN, T_PARETO, T_EXPORT, T_HELP = tabs

# ------------------------------------------------------------------ inputs: data
with T_DATA:
    st.subheader("Material–process variants")
    st.caption("Add a row at the bottom to add a variant, select rows and press 🗑 to delete. "
               "Set **status** to `sourced` once a value is verified – everything else is treated as illustrative.")
    vcfg = {
        "id": st.column_config.TextColumn("id", help=VARIANT_COLUMNS["id"], required=True),
        "process_type": st.column_config.SelectboxColumn("process_type", options=["CNC", "AM"],
                                                         help=VARIANT_COLUMNS["process_type"]),
        "status": st.column_config.SelectboxColumn("status", options=["illustrative", "estimated", "sourced"],
                                                   help=VARIANT_COLUMNS["status"]),
        "excluded": st.column_config.CheckboxColumn("excluded", help=VARIANT_COLUMNS["excluded"]),
    }
    for c in io.NUMERIC_VARIANT_COLS:
        vcfg[c] = st.column_config.NumberColumn(c, help=VARIANT_COLUMNS[c], format="%.2f")
    for c in ("material", "process", "exclusion_reason", "source"):
        vcfg[c] = st.column_config.TextColumn(c, help=VARIANT_COLUMNS[c])
    ed_var = st.data_editor(base.variants, num_rows="dynamic", width="stretch", hide_index=True,
                            column_config=vcfg, key=K("ed_var"))

    st.subheader("Cost-model inputs (C3)")
    st.caption("One row per variant id. Hover a column header for its meaning and unit. "
               "Leave **M_kg** empty to compute mass from density × part volume. "
               "New variants automatically get a template row copied from the same process type.")
    ccfg = {k: st.column_config.NumberColumn(f"{k} [{u}]", help=d, format="%.3g") for k, (d, u) in COST_FIELDS.items()}
    ccfg["id"] = st.column_config.TextColumn("id", disabled=False)
    ed_cost = st.data_editor(base.costs, num_rows="dynamic", width="stretch", hide_index=True,
                             column_config=ccfg, key=K("ed_cost"))

    st.subheader("Part & model settings")
    c1, c2, c3, c4 = st.columns(4)
    part = cfg.setdefault("part", {})
    part["volume_cm3"] = c1.number_input("Part volume [cm³]", 0.1, 1e6, float(part.get("volume_cm3", 120)),
                                         key=K("vol"), help="Used for mass M = d × V when M_kg is empty")
    part["N_baseline"] = c2.number_input("Baseline batch size N", 1, 100000, int(part.get("N_baseline", 5)),
                                         key=K("Nb"))
    part["hours_per_year"] = c3.number_input("Hours per year yI", 1, 8784, int(part.get("hours_per_year", 8760)),
                                             key=K("hpy"))
    cfg["am_knockdown"] = c4.number_input("AM knock-down (stress scenario)", 0.1, 1.0,
                                          float(cfg.get("am_knockdown", 0.9)), 0.01, key=K("amk"),
                                          help="Multiplier on lower-bound Rm and KIc of AM variants in 'lower_am' mode")

# ------------------------------------------------------------------ inputs: screening
with T_SCREEN:
    st.subheader("Hard screening thresholds")
    st.caption("Applied before any ranking (C4 §6.1) – a variant that fails is never ranked. Leave a box empty for no limit. "
               "Placeholder values until the team's thresholds are fixed.")
    sc_cfg = cfg.setdefault("screening", {})
    cols = st.columns(5)
    spec = [("E_min", "E ≥ [GPa]"), ("Rm_min", "Rm ≥ [MPa]"), ("KIc_min", "KIc ≥ [MPa√m]"),
            ("d_max", "d ≤ [Mg/m³]"), ("price_max", "c(N) ≤ [€]")]
    for col, (k, label) in zip(cols, spec):
        cur = sc_cfg.get(k)
        sc_cfg[k] = col.number_input(label, value=None if cur is None else float(cur), placeholder="no limit",
                                     key=K(f"thr_{k}"))

# ------------------------------------------------------------------ inputs: weights & bounds
with T_RANK:
    with st.expander("⚙️ Weight settings & fixed bounds (C2 §2–3)", expanded=False):
        w = cfg.setdefault("weights", {})
        st.markdown("**SMARTS swing points** (0–100) – weights = swing / Σ swing")
        cols = st.columns(5)
        w["smarts_swings"] = {k: col.number_input(CRIT[k].name, 0.0, 100.0, float(w["smarts_swings"][k]),
                                                  key=K(f"sw_{k}")) for col, k in zip(cols, CRIT_KEYS)}
        st.markdown("**Rank Sum ranks** for TOPSIS (1 = most important, ties allowed)")
        cols = st.columns(5)
        w["rank_sum_ranks"] = {k: col.number_input(CRIT[k].name, 1, 5, int(w["rank_sum_ranks"][k]),
                                                   key=K(f"rs_{k}")) for col, k in zip(cols, CRIT_KEYS)}
        st.markdown("**Strict-budget swing profile** (C4 §2d – price importance raised)")
        cols = st.columns(5)
        w["strict_budget_swings"] = {k: col.number_input(CRIT[k].name, 0.0, 100.0,
                                                         float(w["strict_budget_swings"][k]), key=K(f"sb_{k}"))
                                     for col, k in zip(cols, CRIT_KEYS)}
        st.markdown("**Fixed reference bounds** for rank-reversal-resistant SMARTS (values outside are clipped)")
        fb = pd.DataFrame({k: cfg["fixed_bounds"][k] for k in CRIT_KEYS}, index=["lower", "upper"]).T
        fb.insert(0, "unit", [CRIT[k].unit for k in CRIT_KEYS])
        fb_ed = st.data_editor(fb, key=K("fb"), disabled=["unit"], width="content")
        cfg["fixed_bounds"] = {k: [float(fb_ed.loc[k, "lower"]), float(fb_ed.loc[k, "upper"])] for k in CRIT_KEYS}

# ------------------------------------------------------------------ inputs: scenarios
with T_SCEN:
    with st.expander("⚙️ Scenario definitions & budget rule (C4 §2, §5.1)", expanded=False):
        st.caption("cost change = applied to all non-material cost components; vM change = material market value; "
                   "N = batch size; mechanical = which property bound is used. Add rows for your own scenarios.")
        sdf = pd.DataFrame([{"scenario": n, "cost change %": s.get("cost_factor", 0) * 100,
                             "vM change %": s.get("vM_factor", 0) * 100, "N": s.get("N", 5),
                             "mechanical": s.get("mech", "nominal")} for n, s in cfg["scenarios"].items()])
        sdf_ed = st.data_editor(sdf, num_rows="dynamic", hide_index=True, key=K("scen"), column_config={
            "mechanical": st.column_config.SelectboxColumn(options=list(MECH_MODES), help=str(MECH_MODES)),
            "N": st.column_config.NumberColumn(min_value=1, step=1)})
        new_sc = {}
        for _, r in sdf_ed.dropna(subset=["scenario"]).iterrows():
            new_sc[str(r["scenario"])] = {"cost_factor": float(r["cost change %"] or 0) / 100,
                                          "vM_factor": float(r["vM change %"] or 0) / 100,
                                          "N": float(r["N"] or 1), "mech": r["mechanical"] or "nominal"}
        cfg["scenarios"] = new_sc or {"baseline": {"cost_factor": 0, "vM_factor": 0, "N": 5, "mech": "nominal"}}
        b = cfg.setdefault("budget", {})
        c1, c2 = st.columns(2)
        b["growth_limit"] = c1.number_input("Max price growth vs baseline (AACE Class 3 = 1.30)", 1.0, 5.0,
                                            float(b.get("growth_limit", 1.3)), 0.05, key=K("gl"))
        cur = b.get("absolute_eur")
        b["absolute_eur"] = c2.number_input("Absolute budget per unit [€] (strict budget, optional)",
                                            value=None if cur is None else float(cur), placeholder="none",
                                            key=K("abs"))

# ------------------------------------------------------------------ build dataset
ds = io.clean(ed_var, ed_cost, cfg)
dirty = not same(ds, ss.disk)

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Analysis settings")
    scen_names = analysis.scenario_names(ds.config)
    scenario = st.selectbox("Scenario", scen_names, index=scen_names.index(analysis.baseline_name(ds.config)),
                            key=K("sel_scen"))
    sc_N = float(ds.config["scenarios"][scenario].get("N", 5))
    override = st.checkbox(f"Override batch size (scenario uses N = {sc_N:g})", key=K("ovN"))
    N = st.number_input("N", 1, 100000, int(sc_N), key=K("N")) if override else None
    weight_set = st.selectbox("Weights", list(WEIGHT_SETS), format_func=WEIGHT_SETS.get, key=K("ws"),
                              help="Method default = SMARTS uses swing weights, TOPSIS uses Rank Sum weights (C2 §3). "
                                   "CRITIC = objective control weights; strict budget = price importance raised (C4 §2d).")
    custom = None
    if weight_set == "custom":
        st.caption("Importance points (normalised automatically)")
        custom = {k: st.slider(CRIT[k].name, 0, 100, int(ds.config["weights"]["smarts_swings"][k]), key=K(f"cu_{k}"))
                  for k in CRIT_KEYS}
    method = st.selectbox("Main method", list(METHODS), format_func=METHODS.get, key=K("meth"),
                          help="SMARTS (fixed bounds) normalises against fixed reference ranges, so adding or removing "
                               "a variant cannot reorder the others (rank-reversal resistant control, C4 §3).")

    st.divider()
    st.header("Data")
    if dirty:
        st.warning("You have unsaved changes.")
    else:
        st.success("Everything saved.")
    if st.button("💾 Save to data/", type="primary", width="stretch", disabled=not dirty):
        io.save(ds)
        load_from_disk()
        st.toast("Saved to data/ ✔")
        st.rerun()
    if st.button("↩️ Discard changes (reload from disk)", width="stretch", disabled=not dirty):
        load_from_disk()
        st.rerun()
    with st.popover("⟲ Reset to illustrative sample", width="stretch"):
        st.write("Overwrites the files in data/ with the shipped illustrative sample. Export first if you want a copy.")
        if st.button("Yes, reset", type="primary"):
            io.reset_to_sample()
            load_from_disk()
            st.rerun()
    st.caption(f"Data folder: `{io.data_dir()}`")

# ------------------------------------------------------------------ banner & messages
illus = ds.illustrative_ids
if illus:
    banner.warning(f"**ILLUSTRATIVE DATA** – {len(illus)} of {len(ds.variants)} variants are not marked `sourced`. "
                   "Use the results to test the method, not as engineering conclusions.", icon="⚠️")
for m in ds.messages:
    st.toast(m, icon="ℹ️")


# ------------------------------------------------------------------ calculations
def _key(ds_):
    return (ds_.variants.to_json(), ds_.costs.to_json(), json.dumps(ds_.config, sort_keys=True, default=str))


@st.cache_data(show_spinner=False)
def heavy(vj, cj, conf, scenario, weight_set, method, custom_json):
    d = io.clean(pd.read_json(_bio.StringIO(vj)), pd.read_json(_bio.StringIO(cj)), json.loads(conf))
    cu = json.loads(custom_json) if custom_json else None
    runs, summary = analysis.stability(d, custom=cu)
    return {
        "runs": runs, "summary": summary,
        "oat": analysis.oat_sensitivity(d, scenario, weight_set, method, cu),
        "rr": analysis.rank_reversal_test(d, scenario, weight_set, cu),
        "budget": analysis.budget_check(d),
    }


try:
    res = analysis.evaluate(ds, scenario, weight_set, method, N, custom)
    compare = analysis.compare_methods(ds, scenario, weight_set, N, custom)
    R, spearman, kendall = analysis.method_agreement(ds, scenario, weight_set, N, custom)
    with st.spinner("Running robustness analysis …"):
        H = heavy(*_key(ds), scenario, weight_set, method, json.dumps(custom) if custom else "")
except Exception as e:  # show a readable error instead of a stack trace
    st.error(f"Could not compute results – please check the inputs. Details: {e}")
    st.stop()

passed = res.screening["pass"].sum()

# ------------------------------------------------------------------ overview
with T_OVER:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Variants passing screening", f"{passed} / {len(res.screening)}")
    c2.metric(f"Rank 1 – {METHODS[method].split(' (')[0]}", res.leader or "–",
              help=f"{METHODS[method]}, scenario {scenario}, weights {res.weight_set}")
    if not H["summary"].empty:
        top = H["summary"].index[0]
        c3.metric("Most robust (rank-1 share)", top, f"{H['summary'].loc[top, 'rank-1 share']*100:.0f}% of runs",
                  delta_color="off")
    if not compare.empty:
        leaders = {m: compare[(m, "rank")].idxmin() for m in METHODS}
        n_agree = sum(1 for v in leaders.values() if v == res.leader)
        c4.metric("Methods agreeing on rank 1", f"{n_agree} / {len(METHODS)}")
    st.markdown("#### How to use")
    st.markdown(
        "1. **📋 Data** – check or edit the variant properties and cost inputs (or import an Excel file).\n"
        "2. **🚦 Screening** – set the hard thresholds; failing variants are never ranked.\n"
        "3. Choose **scenario, weights and method** in the sidebar.\n"
        "4. **🏆 Ranking** compares all four methods; **🌪️ Scenarios** shows how stable the recommendation is.\n"
        "5. **💾 Save** in the sidebar writes your edits to `data/`; **📤 Export** produces a full reproducible report.")
    if not compare.empty:
        chart(st, charts.method_scores(compare), "pc1")

# ------------------------------------------------------------------ cost
with T_COST:
    st.subheader(f"Unit cost c(N) – scenario *{scenario}*, N = {res.N:g}")
    st.latex(r"c(N)=c_L+c_M+c_E+c_I+\frac{c_S}{N}+c_P+c_Q+c_F")
    chart(st, charts.cost_breakdown(res.costs), "pc2")
    show_cols = ["mass_kg", "rI"] + list(COST_COMPONENTS) + ["c(N)"]
    st.dataframe(res.costs[show_cols].sort_values("c(N)").style.format("{:,.2f}"), width="stretch")
    st.caption("rI = machine hourly rate [€/h]; cS/N = setup cost spread over the batch. All values in € per unit.")

# ------------------------------------------------------------------ screening results
with T_SCREEN:
    st.subheader(f"Result – scenario *{scenario}*")
    scr = res.screening.join(res.matrix_all)
    st.dataframe(scr.style.apply(lambda r: ["background-color: rgba(46,160,67,0.20)" if r["pass"] else "background-color: rgba(248,81,73,0.20)"]
                                 * len(r), axis=1).format({k: "{:,.2f}" for k in CRIT_KEYS}),
                 width="stretch")
    st.caption("Mechanical values shown are the ones used in this scenario (nominal / bound). "
               "Use the **excluded** checkbox in the Data tab to discard a variant as unsafe (C4 §3).")

# ------------------------------------------------------------------ ranking
with T_RANK:
    if res.ranking.empty:
        st.error("No variant passes screening – relax the thresholds in 🚦 Screening.")
    else:
        st.subheader("All methods side by side")
        disp = compare.copy()
        disp.columns = [f"{METHODS[m].split(' (')[0]} ({m.split('_')[1]}) {k}" for m, k in disp.columns]
        st.dataframe(disp.style.format("{:.3f}", subset=[c for c in disp.columns if c.endswith("score")]),
                     width="stretch")
        c1, c2 = st.columns([3, 2])
        chart(c1, charts.method_scores(compare), "pc3")
        chart(c2, charts.weights_bar(res.weights), "pc4")
        st.subheader(f"Detail – {METHODS[method]}")
        st.dataframe(res.ranking.join(res.matrix).style.format("{:,.3f}"), width="stretch")
        if method.startswith("smarts"):
            chart(st, charts.contributions(res.ranking), "pc5")
        else:
            st.caption("TOPSIS score C = d⁻ / (d⁺ + d⁻): distance to anti-ideal relative to both distances.")
        st.download_button("⬇️ Download this ranking (CSV)", res.ranking.join(res.matrix).to_csv().encode(),
                           f"ranking_{method}_{scenario}.csv", "text/csv")

# ------------------------------------------------------------------ scenarios & robustness
with T_SCEN:
    st.subheader("Budget check")
    st.caption("C4 §2b/2c: price growth (same N as baseline) must not exceed the limit. "
               "The scenario's own batch size is shown separately.")
    bud = H["budget"]
    growth = bud.pivot(index="id", columns="scenario", values="price growth")[analysis.scenario_names(ds.config)]
    lim = float(ds.config["budget"]["growth_limit"])
    st.dataframe(growth.style.format("{:.0%}").map(
        lambda v: "background-color: rgba(248,81,73,0.25); font-weight: 600" if v > lim + 1e-9 else ""), width="stretch")
    with st.expander("Full budget table (absolute costs)"):
        st.dataframe(bud, width="stretch", hide_index=True)

    st.subheader("Rank stability")
    st.caption(f"{H['runs'].groupby(['scenario','weight_set','method']).ngroups} runs = every scenario × "
               "weight set (swing, Rank Sum, CRITIC, strict budget) × method.")
    c1, c2 = st.columns([2, 3])
    c1.dataframe(H["summary"].style.format({"rank-1 share": "{:.0%}", "top-3 share": "{:.0%}",
                                            "screened out": "{:.0%}", "mean rank": "{:.2f}", "worst rank": "{:.0f}"}),
                 width="stretch")
    chart(c2, charts.rank1_share(H["summary"]), "pc6")
    chart(st, charts.rank_heatmap(H["runs"]), "pc7")
    lw = res.weight_set if res.weight_set in analysis.ROBUST_WEIGHT_SETS else "swing"
    chart(st, charts.scenario_lines(H["runs"], method, lw), "pc8")

    st.subheader(f"Weight sensitivity (one at a time) – {METHODS[method]}")
    st.caption(f"How many percentage points one weight must move (others rescaled proportionally) before "
               f"**{H['oat'].attrs.get('leader')}** loses rank 1. Small numbers = fragile recommendation.")
    st.dataframe(H["oat"].style.format({"weight %": "{:.1f}", "increase needed (pp)": "{:.1f}",
                                        "decrease needed (pp)": "{:.1f}"}, na_rep="stable"),
                 width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Rank-reversal test")
        st.caption("Remove one variant at a time (weights fixed); count pairs of the remaining variants that swap.")
        rr = H["rr"].groupby("method")[["pairs reversed", "leader changed"]].sum()
        rr.index = rr.index.map(METHODS.get)
        st.dataframe(rr, width="stretch")
        with st.expander("Details"):
            st.dataframe(H["rr"], hide_index=True, width="stretch")
    with c2:
        st.subheader("Method agreement")
        st.caption("Spearman ρ between method rankings in the current scenario (1 = identical order).")
        if not spearman.empty:
            st.dataframe(spearman.style.format("{:.2f}").map(
                lambda v: "background-color: rgba(248,81,73,0.25)" if v < 0.5 else ""), width="stretch")
        with st.expander("Kendall τ"):
            st.dataframe(kendall.style.format("{:.2f}"), width="stretch")

# ------------------------------------------------------------------ pareto
with T_PARETO:
    st.subheader("Mass vs cost")
    pdf = res.matrix_all.join(res.costs[["mass_kg"]]).join(res.screening["pass"])
    pdf = pdf[pdf["pass"]].copy()
    if len(pdf):
        pdf["pareto"] = pareto_mask(pdf, ["mass_kg", "price"])
        chart(st, charts.pareto(pdf), "pc9")
        st.dataframe(pdf.drop(columns=["pass"]).sort_values("price").style.format(
            {k: "{:,.2f}" for k in CRIT_KEYS + ["mass_kg"]}), width="stretch")
        st.caption("A variant is Pareto-optimal if no other passing variant is both lighter and cheaper.")
    else:
        st.info("No variants pass screening.")

# ------------------------------------------------------------------ export
with T_EXPORT:
    st.subheader("Inputs")
    c1, c2 = st.columns(2)
    buf = _bio.BytesIO()
    io.export_inputs_xlsx(ds, buf)
    c1.download_button("⬇️ Download inputs (Excel)", buf.getvalue(), "c5_inputs.xlsx", width="stretch")
    up = c2.file_uploader("⬆️ Import inputs (Excel exported by this tool)", type=["xlsx"])
    if up is not None and ss.get("imported_id") != up.file_id:
        try:
            imp = io.import_inputs_xlsx(up, ds.config)
            ss.imported_id = up.file_id
            ss.base = imp
            ss.ver += 1
            st.rerun()
        except Exception as e:
            st.error(f"Import failed: {e}")
    if ss.get("imported_id"):
        st.info("Imported values are loaded but **not saved** – press 💾 Save in the sidebar to keep them.")

    st.subheader("Full reproducible report")
    st.caption("All tables (CSV + one Excel workbook), an HTML report with every chart, and run_info.json "
               "with input file hashes, using the current sidebar settings.")
    if st.button("📦 Generate report", type="primary"):
        with st.spinner("Generating …"), tempfile.TemporaryDirectory() as tmp:
            out = report.write_report(ds, Path(tmp) / "c5_report", scenario, weight_set, N, custom)
            zbuf = _bio.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
                for f in out.iterdir():
                    z.write(f, f"c5_report/{f.name}")
            ss.report_zip = zbuf.getvalue()
    if ss.get("report_zip"):
        st.download_button("⬇️ Download report (.zip)", ss.report_zip, "c5_report.zip", "application/zip")

# ------------------------------------------------------------------ help
with T_HELP:
    st.subheader("Formulas used (traceable to C1–C4)")
    st.markdown("**C3 – cost model**")
    st.latex(r"c(N)=c_L+c_M+c_E+c_I+\tfrac{c_S}{N}+c_P+c_Q+c_F")
    st.latex(r"c_L=s_L n_L t_L\quad c_M=M\,v_M\,BTF\quad c_E=t_I(e_I P+g_c g_p)\quad c_I=t_I r_I")
    st.latex(r"r_I=\frac{p_I/a_I+m_I}{y_I u_I}+o_I\qquad c_S=t_S(s_L+r_I)\qquad c_P=r_P+h_P+s_P")
    st.latex(r"c_F=W\,(c_L+c_M+c_E+c_I+c_S/N+c_P+c_Q)")
    st.caption("C3 uses the symbol pI both for machine power and machine price; here power is `P_kW` and price `pI`. "
               "Scenario 'cost change' multiplies the non-material components; 'vM change' multiplies vM.")
    st.markdown("**C2 – SMARTS** (value 0–100, weighted sum)")
    st.latex(r"v_{ij}^{max}=\frac{x_{ij}-\min_j}{\max_j-\min_j}100,\quad v_{ij}^{min}=\frac{\max_j-x_{ij}}{\max_j-\min_j}100,"
             r"\quad w_j=\frac{swing_j}{\sum swing},\quad U_i=\sum_j w_j v_{ij}")
    st.caption("Fixed-bounds SMARTS uses the reference bounds instead of the data min/max, so adding/removing a "
               "variant cannot reorder the others.")
    st.markdown("**C2 – TOPSIS** (Rank Sum weights)")
    st.latex(r"r_{ij}=\frac{x_{ij}}{\sqrt{\sum_k x_{kj}^2}},\quad w_j^{RS}=\frac{2(n+1-R_j)}{n(n+1)},"
             r"\quad C_i=\frac{d_i^-}{d_i^++d_i^-}")
    st.markdown("**C2 – CRITIC** (objective control weights)")
    st.latex(r"C_j=\sigma_j\sum_{k}(1-r_{jk}),\qquad w_j=\frac{C_j}{\sum_k C_k}")
    st.markdown("**C4 – robustness**: scenarios (optimistic / baseline / moderate / stress), 130 % price growth rule, "
                "one-at-a-time weight sensitivity, rank-1 frequency across all runs, rank-reversal test, "
                "method agreement.")
    st.subheader("Glossary")
    g1 = pd.DataFrame([{"column": k, "meaning": v} for k, v in VARIANT_COLUMNS.items()])
    g2 = pd.DataFrame([{"column": k, "meaning": d, "unit": u} for k, (d, u) in COST_FIELDS.items()])
    c1, c2 = st.columns(2)
    c1.dataframe(g1, hide_index=True, width="stretch")
    c2.dataframe(g2, hide_index=True, width="stretch")
