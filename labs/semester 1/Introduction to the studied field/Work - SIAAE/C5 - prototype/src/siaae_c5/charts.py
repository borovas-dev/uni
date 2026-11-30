"""Plotly figures shared by the GUI and the HTML report."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .criteria import COST_COMPONENTS, CRIT, CRIT_KEYS, METHODS

PALETTE = ["#2a6fdb", "#e8833a", "#3aa57a", "#c0485f", "#8a63d2", "#b5a33a", "#4bb3c4", "#7f7f7f"]
# Legend sits to the RIGHT of the plot (vertical) so it can never collide with the title, the axis labels
# or Plotly's hover toolbar, which lives in the top margin.
LAYOUT = dict(template="plotly_white", margin=dict(l=10, r=10, t=60, b=10), font=dict(size=13),
              legend=dict(orientation="v", yanchor="top", y=1, x=1.02, xanchor="left"))



def _style(fig: go.Figure, **kw) -> None:
    fig.update_layout(**{**LAYOUT, **kw})  # per-chart settings override the shared defaults
    fig.update_layout(title_x=0, title_xanchor="left", title_font_size=15)


# Short, line-broken method names for axes where the full names would overlap
METHOD_SHORT = {"smarts_minmax": "SMARTS<br>min–max", "smarts_fixed": "SMARTS<br>fixed bounds",
                "topsis_vector": "TOPSIS<br>vector", "topsis_minmax": "TOPSIS<br>min–max"}


def cost_breakdown(costs: pd.DataFrame) -> go.Figure:
    comp = list(COST_COMPONENTS)
    df = costs[comp].reset_index().melt(id_vars="id", var_name="component", value_name="€")
    df["component"] = df["component"].map(lambda c: f"{c} – {COST_COMPONENTS[c]}")
    order = costs["c(N)"].sort_values().index.tolist()
    fig = px.bar(df, x="€", y="id", color="component", orientation="h",
                 category_orders={"id": order}, color_discrete_sequence=PALETTE,
                 title="Unit cost c(N) breakdown")
    _style(fig, yaxis_title=None, legend_title=None, height=120 + 45 * len(order))
    return fig


def method_scores(compare: pd.DataFrame) -> go.Figure:
    """Ranks per method (1 = best) – a slope-style chart makes disagreements visible."""
    fig = go.Figure()
    meths = [m for m in METHODS if (m, "rank") in compare.columns]
    for i, vid in enumerate(compare.index):
        fig.add_trace(go.Scatter(x=[METHOD_SHORT.get(m, m) for m in meths],
                                 y=[compare.loc[vid, (m, "rank")] for m in meths],
                                 mode="lines+markers", name=vid, line=dict(width=3, color=PALETTE[i % len(PALETTE)]),
                                 marker=dict(size=11),
                                 hovertemplate=f"{vid}<br>%{{x}}<br>rank %{{y}}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", dtick=1, title="rank")
    _style(fig, title="Rank by method (1 = best)", height=420)
    return fig


def contributions(ranking: pd.DataFrame) -> go.Figure:
    cols = [f"contrib_{k}" for k in CRIT_KEYS if f"contrib_{k}" in ranking.columns]
    df = ranking[cols].rename(columns=lambda c: CRIT[c[8:]].name).reset_index()
    df = df.melt(id_vars="id", var_name="criterion", value_name="points")
    fig = px.bar(df, x="points", y="id", color="criterion", orientation="h",
                 category_orders={"id": list(ranking.index)}, color_discrete_sequence=PALETTE,
                 title="SMARTS score = sum of weighted criterion contributions")
    _style(fig, yaxis_title=None, legend_title=None, height=120 + 45 * len(ranking))
    return fig


def weights_bar(w: dict) -> go.Figure:
    keys = CRIT_KEYS[::-1]  # first criterion on top
    fig = go.Figure(go.Bar(y=[CRIT[k].name for k in keys], x=[w[k] * 100 for k in keys], orientation="h",
                           text=[f"{w[k]*100:.1f}%" for k in keys], textposition="outside", cliponaxis=False,
                           marker_color=PALETTE[0]))
    _style(fig, title="Weights used", xaxis_title="%", height=320,
                      xaxis_range=[0, max(w.values()) * 100 * 1.4], margin=dict(l=10, r=30, t=60, b=10))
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
    fig.update_traces(marker=dict(size=13), selector=dict(mode="markers+text"))
    # pad both axes so labels of edge points stay inside the plot instead of covering the tick labels
    def _pad(col, frac):
        lo, hi = float(d[col].min()), float(d[col].max())
        span = (hi - lo) or abs(hi) or 1.0
        return [lo - frac * span, hi + frac * span]
    fig.update_xaxes(range=_pad(x, 0.25))
    fig.update_yaxes(range=_pad(y, 0.15))
    # labels of near-identical points would sit on top of each other: alternate above / below
    xr = (d[x].max() - d[x].min()) or 1
    yr = (d[y].max() - d[y].min()) or 1
    pos, placed = {}, []
    for _, row in d.sort_values(y, ascending=False).iterrows():  # higher point → label above, lower → below
        near = [p for p in placed if abs(p[0] - row[x]) / xr < 0.12 and abs(p[1] - row[y]) / yr < 0.12]
        pos[row["id"]] = "bottom center" if len(near) % 2 else "top center"
        placed.append((row[x], row[y]))
    for tr in fig.data:
        if tr.mode == "markers+text" and tr.text is not None:
            tr.textposition = [pos.get(t, "top center") for t in tr.text]
    _style(fig, xaxis_title="part mass [kg]", yaxis_title="unit cost c(N) [€]", height=480,
                      legend_title=None)
    return fig


def rank1_share(summary: pd.DataFrame) -> go.Figure:
    s = summary["rank-1 share"].sort_values()
    fig = go.Figure(go.Bar(x=s.values * 100, y=s.index, orientation="h", marker_color=PALETTE[0],
                           text=[f"{v*100:.0f}%" for v in s.values], textposition="outside", cliponaxis=False))
    _style(fig, title="Share of runs where each variant ranks 1st",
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
    _style(fig, title="Rank in every run (blank = screened out)", height=150 + 40 * len(piv))
    fig.update_xaxes(showticklabels=False, title="runs (hover for details)")
    return fig


def scenario_lines(runs: pd.DataFrame, method: str, weight_set: str) -> go.Figure:
    r = runs[(runs["method"] == method) & (runs["weight_set"] == weight_set)]
    fig = px.line(r, x="scenario", y="rank", color="id", markers=True, color_discrete_sequence=PALETTE,
                  category_orders={"scenario": list(dict.fromkeys(runs["scenario"]))},
                  title=f"Rank across scenarios – {METHODS.get(method, method)}, {weight_set} weights")
    fig.update_yaxes(autorange="reversed", dtick=1)
    _style(fig, height=420, legend_title=None)
    return fig
