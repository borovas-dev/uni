"""Command-line interface: `c5` (interactive menu) or `c5 <command>`."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

from . import analysis, io
from .criteria import COST_FIELDS, CRIT, CRIT_KEYS, METHODS, VARIANT_COLUMNS, WEIGHT_SETS

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_colwidth", 60)

BOLD, DIM, YEL, GRN, RED, END = "\033[1m", "\033[2m", "\033[33m", "\033[32m", "\033[31m", "\033[0m"
if not sys.stdout.isatty():
    BOLD = DIM = YEL = GRN = RED = END = ""


def h(title: str) -> None:
    print(f"\n{BOLD}{title}{END}\n" + "─" * min(len(title), 80))


def show(df: pd.DataFrame, digits: int = 2) -> None:
    print(df.to_string(float_format=lambda x: f"{x:,.{digits}f}"))


def warn_illustrative(ds: io.Dataset) -> None:
    n = len(ds.illustrative_ids)
    if n:
        print(f"{YEL}⚠ ILLUSTRATIVE DATA: {n}/{len(ds.variants)} variants are not marked 'sourced'.{END}")
    for m in ds.messages:
        print(f"{YEL}• {m}{END}")


# ---------------------------------------------------------------- commands
def cmd_cost(ds, a):
    m, costs, N = analysis.build_matrix(ds, a.scenario or analysis.baseline_name(ds.config), a.N)
    h(f"C3 unit cost breakdown [€]  (scenario: {a.scenario or 'baseline'}, N = {N:g})")
    show(costs.drop(columns=["cS"]).sort_values("c(N)"))


def cmd_screen(ds, a):
    r = analysis.evaluate(ds, a.scenario, N=a.N)
    h(f"Screening (scenario: {r.scenario})  thresholds: {ds.config.get('screening')}")
    for vid, row in r.screening.iterrows():
        mark = f"{GRN}PASS{END}" if row["pass"] else f"{RED}FAIL{END}"
        print(f"  {mark}  {vid:<18} {row['reasons']}")


def cmd_rank(ds, a):
    methods = list(METHODS) if a.method == "all" else [a.method]
    for meth in methods:
        r = analysis.evaluate(ds, a.scenario, a.weights, meth, a.N)
        h(f"{METHODS[meth]}  |  scenario: {r.scenario}, N = {r.N:g}, weights: {r.weight_set}")
        print("  weights: " + ", ".join(f"{k} {r.weights[k]*100:.1f}%" for k in CRIT_KEYS))
        show(r.ranking.join(r.matrix), 3)
        failed = r.screening[~r.screening["pass"]]
        if len(failed):
            print(f"{DIM}  screened out: " + "; ".join(f"{i} ({x})" for i, x in failed["reasons"].items()) + END)


def cmd_scenarios(ds, a):
    h("Budget check (C4 §2: price growth at baseline N must stay ≤ limit)")
    b = analysis.budget_check(ds)
    show(b.set_index(["scenario", "id"]))
    h("Rank stability – all methods × weight sets × scenarios")
    runs, summary = analysis.stability(ds)
    show(summary, 2)
    best = summary.index[0]
    print(f"\n  → {BOLD}{best}{END} ranks 1st in {summary.loc[best, 'rank-1 share']*100:.0f}% of "
          f"{runs.groupby(['scenario','weight_set','method']).ngroups} runs.")
    h("Method agreement (Spearman ρ of ranks, current scenario)")
    _, sp, _ = analysis.method_agreement(ds, a.scenario)
    show(sp, 2)
    h("Rank-reversal test (remove one variant at a time, weights fixed)")
    rr = analysis.rank_reversal_test(ds, a.scenario)
    show(rr.groupby("method")[["pairs reversed", "leader changed"]].sum())


def cmd_sensitivity(ds, a):
    meth = a.method if a.method != "all" else "smarts_minmax"
    df = analysis.oat_sensitivity(ds, a.scenario, a.weights, meth)
    h(f"One-at-a-time weight sensitivity – {METHODS[meth]} (leader now: {df.attrs['leader']})")
    print("  Percentage points a single weight must move (others rescaled) before rank 1 changes:")
    show(df, 1)


def cmd_report(ds, a):
    from .report import write_report
    out = write_report(ds, Path(a.out), a.scenario, a.weights, a.N)
    print(f"{GRN}Report written to {out.resolve()}{END}  (open report.html; all tables also in results.xlsx)")


def cmd_set(ds, a):
    if a.table == "config":
        io.set_config_value(ds.config, a.key, a.value)
        ds = io.clean(ds.variants, ds.costs, ds.config)
        print(f"config.{a.key} = {a.value}")
    else:
        ds = io.set_table_value(ds, a.table, a.key, a.field, a.value)
        print(f"{a.table}[{a.key}].{a.field} = {a.value}")
    io.save(ds)
    print(f"{GRN}Saved to {io.data_dir()}{END}")


def cmd_show(ds, a):
    if a.what == "variants":
        show(ds.variants.set_index("id"), 2)
    elif a.what == "cost":
        show(ds.costs.set_index("id"), 2)
    elif a.what == "config":
        import json
        print(json.dumps(ds.config, indent=2, ensure_ascii=False))
    else:
        h("Variant table columns")
        for k, v in VARIANT_COLUMNS.items():
            print(f"  {k:<16} {v}")
        h("Cost input columns (C3)")
        for k, (d, u) in COST_FIELDS.items():
            print(f"  {k:<6} [{u}]  {d}")
        h("Criteria")
        for k in CRIT_KEYS:
            c = CRIT[k]
            print(f"  {k:<6} {c.name} [{c.unit}] – desired {c.direction}")


def cmd_reset(ds, a):
    if not a.yes:
        if input("Overwrite data/ with the illustrative sample? [y/N] ").strip().lower() != "y":
            print("Cancelled.")
            return
    print(f"Reset {io.reset_to_sample()}")


def cmd_gui(ds=None, a=None):
    gui = Path(__file__).with_name("gui.py")
    print("Starting the GUI in your browser (Ctrl+C here to stop) ...")
    port = getattr(a, "port", None) or 8501
    try:
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(gui), "--server.port", str(port),
                        "--browser.gatherUsageStats", "false"], check=False)
    except KeyboardInterrupt:
        pass


# ---------------------------------------------------------------- interactive menu
def _ask(prompt, options: dict, default):
    keys = list(options)
    print(f"\n{prompt}")
    for i, k in enumerate(keys, 1):
        print(f"  {i}) {options[k]}" + ("  [default]" if k == default else ""))
    raw = input("> ").strip()
    if not raw:
        return default
    if raw.isdigit() and 1 <= int(raw) <= len(keys):
        return keys[int(raw) - 1]
    return raw if raw in options else default


def interactive():
    state = argparse.Namespace(scenario=None, weights="default", method="all", N=None, out="results")
    while True:
        ds = io.load()
        print(f"\n{BOLD}══ C5 prototype – material & process selection ══{END}")
        print(f"{DIM}data: {io.data_dir()}{END}")
        warn_illustrative(ds)
        print(f"Current: scenario={state.scenario or 'baseline'}, weights={state.weights}, method={state.method}"
              + (f", N={state.N:g}" if state.N else ""))
        menu = {
            "1": "Cost model breakdown (C3)", "2": "Screening", "3": "Ranking (SMARTS / TOPSIS)",
            "4": "Scenarios & robustness (C4)", "5": "Weight sensitivity", "6": "Change scenario / weights / method / N",
            "7": "Edit a value", "8": "Show input tables", "9": "Export full report", "g": "Open the GUI",
            "r": "Reset data to illustrative sample", "q": "Quit"}
        for k, v in menu.items():
            print(f"  {BOLD}{k}{END}) {v}")
        c = input("> ").strip().lower()
        try:
            if c == "1": cmd_cost(ds, state)
            elif c == "2": cmd_screen(ds, state)
            elif c == "3": cmd_rank(ds, state)
            elif c == "4": cmd_scenarios(ds, state)
            elif c == "5": cmd_sensitivity(ds, state)
            elif c == "6":
                sc = {s: s for s in analysis.scenario_names(ds.config)}
                state.scenario = _ask("Scenario:", sc, state.scenario or analysis.baseline_name(ds.config))
                state.weights = _ask("Weight set:", {k: v for k, v in WEIGHT_SETS.items() if k != "custom"}, state.weights)
                state.method = _ask("Method:", {"all": "All methods", **METHODS}, state.method)
                n = input("Batch size N (blank = scenario default): ").strip()
                state.N = float(n) if n else None
            elif c == "7":
                t = _ask("Which table?", {"variants": "Variants (properties)", "cost": "Cost inputs", "config": "Config"}, "variants")
                if t == "config":
                    print("Examples: screening.Rm_min   weights.smarts_swings.price   scenarios.stress.cost_factor")
                    key = input("Key: ").strip(); val = input("Value: ").strip()
                    cmd_set(ds, argparse.Namespace(table="config", key=key, value=val, field=None))
                else:
                    print("Ids: " + ", ".join(ds.variants["id"]))
                    vid = input("Variant id (new id = add variant): ").strip()
                    cols = list(VARIANT_COLUMNS) if t == "variants" else list(COST_FIELDS)
                    print("Columns: " + ", ".join(cols))
                    fld = input("Column: ").strip(); val = input("New value: ").strip()
                    cmd_set(ds, argparse.Namespace(table=t, key=vid, field=fld, value=val))
            elif c == "8":
                cmd_show(ds, argparse.Namespace(what=_ask("Show:", {"variants": "Variants", "cost": "Cost inputs",
                                                                     "config": "Config", "glossary": "Glossary"}, "variants")))
            elif c == "9":
                cmd_report(ds, state)
            elif c == "g": cmd_gui()
            elif c == "r": cmd_reset(ds, argparse.Namespace(yes=False))
            elif c in ("q", "quit", "exit"): return
            else: continue
        except Exception as e:  # keep the menu alive on bad input
            print(f"{RED}Error: {e}{END}")
        input(f"\n{DIM}[Enter] back to menu{END}")


# ---------------------------------------------------------------- entry point
def main(argv=None):
    p = argparse.ArgumentParser(prog="c5", description="C5 prototype – cost model, screening, MCDA ranking and "
                                "scenario analysis. Run without arguments for an interactive menu.")
    sub = p.add_subparsers(dest="cmd")

    def common(sp, method=True, weights=True):
        sp.add_argument("-s", "--scenario", help="scenario name from config (default: baseline)")
        sp.add_argument("-N", type=float, help="batch size override")
        if weights:
            sp.add_argument("-w", "--weights", default="default", choices=[k for k in WEIGHT_SETS if k != "custom"])
        if method:
            sp.add_argument("-m", "--method", default="all", choices=["all", *METHODS])
        return sp

    common(sub.add_parser("cost", help="C3 cost breakdown"), False, False).set_defaults(f=cmd_cost)
    common(sub.add_parser("screen", help="screening pass/fail"), False, False).set_defaults(f=cmd_screen)
    common(sub.add_parser("rank", help="ranking by method")).set_defaults(f=cmd_rank)
    common(sub.add_parser("scenarios", help="budget check, rank stability, agreement, rank reversal"),
           False, False).set_defaults(f=cmd_scenarios)
    common(sub.add_parser("sensitivity", help="one-at-a-time weight sensitivity")).set_defaults(f=cmd_sensitivity)
    rp = common(sub.add_parser("report", help="export every table + HTML charts"), False)
    rp.add_argument("--out", default="results")
    rp.set_defaults(f=cmd_report)
    sp = sub.add_parser("set", help="edit one value, e.g. `c5 set variants Ti64-LPBF Rm 900`, "
                        "`c5 set cost Al7075-CNC vM 9`, `c5 set config screening.Rm_min 350`")
    sp.add_argument("table", choices=["variants", "cost", "config"])
    sp.add_argument("key", help="variant id, or dotted config key")
    sp.add_argument("field", nargs="?", help="column name (not for config)")
    sp.add_argument("value", nargs="?")
    sp.set_defaults(f=cmd_set)
    sh = sub.add_parser("show", help="print input tables or the glossary")
    sh.add_argument("what", choices=["variants", "cost", "config", "glossary"], nargs="?", default="variants")
    sh.set_defaults(f=cmd_show)
    rs = sub.add_parser("reset-data", help="restore the illustrative sample data")
    rs.add_argument("-y", "--yes", action="store_true")
    rs.set_defaults(f=cmd_reset)
    g = sub.add_parser("gui", help="open the graphical interface in the browser")
    g.add_argument("--port", type=int, default=8501)
    g.set_defaults(f=cmd_gui)

    a = p.parse_args(argv)
    if a.cmd is None:
        try:
            interactive()
        except (KeyboardInterrupt, EOFError):
            print()
        return
    if a.cmd == "set":
        if a.table == "config":
            a.value = a.field if a.value is None else a.value
        if a.value is None:
            p.error("set needs a value")
    ds = io.load()
    if a.cmd not in ("gui", "reset-data", "set"):
        warn_illustrative(ds)
    a.f(ds, a)


if __name__ == "__main__":
    main()
