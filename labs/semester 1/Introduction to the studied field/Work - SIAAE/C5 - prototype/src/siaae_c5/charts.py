"""Plotly figures shared by the GUI and the HTML report."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .criteria import COST_COMPONENTS, CRIT, CRIT_KEYS, METHODS

PALETTE = ["#2a6fdb", "#e8833a", "#3aa57a", "#c0485f", "#8a63d2", "#b5a33a", "#4bb3c4", "#7f7f7f"]
LAYOUT = dict(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10), font=dict(size=13),
              legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))


def cost_breakdown(costs: pd.DataFrame) -> go.Figure:
    comp = list(COST_COMPONENTS)
    df = costs[comp].reset_index().melt(id_vars="id", var_name="component", value_name="€")
    df["component"] = df["component"].map(lambda c: f"{c} – {COST_COMPONENTS[c]}")
    order = costs["c(N)"].sort_values().index.tolist()
    fig = px.bar(df, x="€", y="id", color="component", orientation="h",
                 category_orders={"id": order}, color_discrete_sequence=PALETTE,
                 title="Unit cost c(N) breakdown")
    fig.update_layout(**LAYOUT, yaxis_title=None, legend_title=None, height=120 + 45 * len(order))
    return fig


def method_scores(compare: pd.DataFrame) -> go.Figure:
    """Ranks per method (1 = best) – a slope-style chart makes disagreements visible."""
    fig = go.Figure()
    meths = [m for m in METHODS if (m, "rank") in compare.columns]
    for i, vid in enumerate(compare.index):
        fig.add_trace(go.Scatter(x=[METHODS[m] for m in meths], y=[compare.loc[vid, (m, "rank")] for m in meths],
                                 mode="lines+markers+text", name=vid, text=[vid if j == 0 else "" for j in range(len(meths))],
                                 textposition="middle left", line=dict(width=3, color=PALETTE[i % len(PALETTE)]),
                                 marker=dict(size=11)))
    fig.update_yaxes(autorange="reversed", dtick=1, title="rank")
    fig.update_layout(**LAYOUT, title="Rank by method (1 = best)", height=420, showlegend=False)
    return fig


def contributions(ranking: pd.DataFrame) -> go.Figure:
    cols = [f"contrib_{k}" for k in CRIT_KEYS if f"contrib_{k}" in ranking.columns]
    df = ranking[cols].rename(columns=lambda c: CRIT[c[8:]].name).reset_index()
    df = df.melt(id_vars="id", var_name="criterion", value_name="points")
    fig = px.bar(df, x="points", y="id", color="criterion", orientation="h",
                 category_orders={"id": list(ranking.index)}, color_discrete_sequence=PALETTE,
                 title="SMARTS score = sum of weighted criterion contributions")
    fig.update_layout(**LAYOUT, yaxis_title=None, legend_title=None, height=120 + 45 * len(ranking))
    return fig


def weights_bar(w: dict) -> go.Figure:
    fig = go.Figure(go.Bar(x=[CRIT[k].name for k in CRIT_KEYS], y=[w[k] * 100 for k in CRIT_KEYS],
                           text=[f"{w[k]*100:.1f}%" for k in CRIT_KEYS], textposition="outside",
                           marker_color=PALETTE[0]))
    fig.update_layout(**LAYOUT, title="Weights used", yaxis_title="%", height=300)
    return fig


def pareto(df: pd.DataFrame, x="mass_kg", y="price") -> go.Figure:
    d = df.reset_index()
    d["set"] = d["pareto"].map({True: "Pareto-optimal", False: "dominated"})
    fig = px.scatter(d, x=x, y=y, color="set", text="id", hover_data=d.columns,
                     color_discrete_map={"Pareto-optimal": PALETTE[2], "dominated": "#aaaaaa"},
                     title="Mass vs cost trade-off (lower-left is better)")
    front = d[d["pareto"]].sort_values(x)
    fig.add_trace(go.Scatter(x=front[x], y=front[y], mode="lines", line=dict(dash="dot", color=PALETTE[2]),
                             showlegend=False, hoverinfo="skip"))
    fig.update_traces(textposition="top center", marker=dict(size=13), selector=dict(mode="markers+text"))
    fig.update_layout(**LAYOUT, xaxis_title="part mass [kg]", yaxis_title="unit cost c(N) [€]", height=480,
                      legend_title=None)
    return fig


def rank1_share(summary: pd.DataFrame) -> go.Figure:
    s = summary["rank-1 share"].sort_values()
    fig = go.Figure(go.Bar(x=s.values * 100, y=s.index, orientation="h", marker_color=PALETTE[0],
                           text=[f"{v*100:.0f}%" for v in s.values], textposition="outside"))
    fig.update_layout(**LAYOUT, title="How often each variant ranks 1st (all methods × weights × scenarios)",
                      xaxis_title="% of runs", height=120 + 40 * len(s), xaxis_range=[0, 110])
    return fig


def rank_heatmap(runs: pd.DataFrame) -> go.Figure:
    r = runs.copy()
    r["run"] = r["scenario"] + " · " + r["weight_set"] + " · " + r["method"]
    piv = r.pivot_table(index="id", columns="run", values="rank", aggfunc="first")
    order = piv.mean(axis=1).sort_values().index
    piv = piv.loc[order]
    fig = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=piv.index, colorscale="RdYlGn_r",
                               colorbar=dict(title="rank"), hovertemplate="%{y}<br>%{x}<br>rank %{z}<extra></extra>",
                               zmin=1))
    fig.update_layout(**LAYOUT, title="Rank in every run (blank = screened out)", height=150 + 40 * len(piv))
    fig.update_xaxes(showticklabels=False, title="runs (hover for details)")
    return fig


def scenario_lines(runs: pd.DataFrame, method: str, weight_set: str) -> go.Figure:
    r = runs[(runs["method"] == method) & (runs["weight_set"] == weight_set)]
    fig = px.line(r, x="scenario", y="rank", color="id", markers=True, color_discrete_sequence=PALETTE,
                  category_orders={"scenario": list(dict.fromkeys(runs["scenario"]))},
                  title=f"Rank across scenarios – {METHODS.get(method, method)}, {weight_set} weights")
    fig.update_yaxes(autorange="reversed", dtick=1)
    fig.update_layout(**LAYOUT, height=420, legend_title=None)
    return fig
