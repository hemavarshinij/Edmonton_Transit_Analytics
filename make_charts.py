"""
make_charts.py
Makes the 5 presentation charts (PNG) in docs/charts/ from the summary tables.

Run from the project folder, after build_summary.py:
    python3 make_charts.py

Needs plotly and kaleido (kaleido uses the Chrome installed on the computer).
Colours mean the same thing everywhere: early = blue, on time = green, late = orange.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

DATA = Path("data/summary")
OUT = Path("docs/charts")
OUT.mkdir(parents=True, exist_ok=True)

EARLY, ONTIME, LATE = "#257de0", "#00b894", "#f47230"
LATE_TINT = "#f9c9ad"
LATE_RAMP = [[0.0, "#fdeee4"], [0.25, "#f9b48c"], [0.5, "#f47230"], [0.75, "#b84a14"], [1.0, "#6e2a09"]]
INK, MUTED, GRID = "#222222", "#666666", "#e6e6e6"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SOURCE = "Source: ETS GTFS-Realtime feed, 19-26 Oct 2026, 28,708 stop visits."

head = pd.read_csv(DATA / "headline.csv").iloc[0]
NETWORK_LATE = float(head["late_pct"])


def style(fig, title, subtitle, height=520, width=1000):
    fig.update_layout(
        title=dict(text=f"<b>{title}</b><br><span style='font-size:14px;color:{MUTED}'>{subtitle}</span>",
                   x=0.01, xanchor="left", y=0.96),
        template="plotly_white", width=width, height=height,
        font=dict(family="Helvetica, Arial, sans-serif", size=13, color=INK),
        margin=dict(l=70, r=40, t=100, b=115), bargap=0.2, showlegend=False)
    fig.update_xaxes(showgrid=False, linecolor="#bbbbbb", ticks="outside", tickcolor="#bbbbbb")
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.add_annotation(text=SOURCE, xref="paper", yref="paper", x=0, y=0, yshift=-88, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(size=11, color=MUTED))
    return fig


def save(fig, name):
    fig.write_image(OUT / name, scale=2)
    print("wrote", OUT / name)


# 1. Delay distribution -----------------------------------------------------------
d = pd.read_csv(DATA / "delay_distribution.csv")
d = d[d["bin_start"] < 1200]
groups = [("Early (more than 1 min)", d["bin_start"] < -60, EARLY, head["early_pct"]),
          ("On time", (d["bin_start"] >= -60) & (d["bin_start"] < 300), ONTIME, head["on_time_pct"]),
          ("Late (more than 5 min)", d["bin_start"] >= 300, LATE, head["late_pct"])]
fig = go.Figure()
for name, mask, colour, share in groups:
    part = d[mask]
    fig.add_bar(x=part["bin_start"] + 15, y=part["visits"], width=28, marker_color=colour, name=name,
                marker_line_width=0)
label_y = d["visits"].max()
for text, x, colour in [(f"Early<br><b>{head['early_pct']:.1f}%</b>", -330, EARLY),
                        (f"On time<br><b>{head['on_time_pct']:.1f}%</b>", 120, ONTIME),
                        (f"Late<br><b>{head['late_pct']:.1f}%</b>", 600, LATE)]:
    fig.add_annotation(x=x, y=label_y * 0.8, text=text, showarrow=False, font=dict(size=16, color=INK),
                       bgcolor="rgba(255,255,255,0.85)", bordercolor=colour, borderwidth=2, borderpad=5)
for x in (-60, 300):
    fig.add_vline(x=x, line=dict(color=MUTED, width=1, dash="dot"))
fig.update_xaxes(title="Delay at the stop in seconds (negative = early, positive = late); 30-second buckets",
                 range=[-620, 1220], dtick=120)
fig.update_yaxes(title="Stop visits")
style(fig, "Most buses run ahead of schedule; few run more than 5 minutes late",
      f"Typical stop visit: {abs(head['median_delay_s']):.0f} s early. Early share is as reported by the feed, "
      "not GPS-verified. Visits over 20 min late not shown.")
save(fig, "1_delay_distribution.png")

# 2. Worst routes with 95% ranges ---------------------------------------------------
r = pd.read_csv(DATA / "routes_summary.csv", dtype={"route_id": str})
w = r[r["reliably_late"]].sort_values("late_pct", ascending=False).head(15).sort_values("late_pct")
w = w.assign(label=w["route_id"] + "  " + w["route_long_name"].str.slice(0, 40)
             + "  (" + w["visits"].astype(int).astype(str) + " visits)")
fig = go.Figure(go.Bar(
    x=w["late_pct"], y=w["label"], orientation="h", marker_color=LATE, marker_line_width=0,
    error_x=dict(type="data", symmetric=False, array=w["late_hi"] - w["late_pct"],
                 arrayminus=w["late_pct"] - w["late_lo"], color=INK, thickness=1.5, width=4)))
for _, row in w.iterrows():
    fig.add_annotation(x=row["late_hi"] + 1, y=row["label"], text=f"{row['late_pct']:.1f}%",
                       showarrow=False, xanchor="left", font=dict(size=12, color=INK))
fig.add_vline(x=NETWORK_LATE, line=dict(color=INK, width=1.5, dash="dash"))
fig.add_annotation(x=NETWORK_LATE, y=1.0, yref="paper", yanchor="bottom", text=f"Network average {NETWORK_LATE:.1f}%",
                   showarrow=False, xanchor="left", xshift=-8, font=dict(size=12, color=INK))
fig.update_xaxes(title="Late (more than 5 min), % of the route's stop visits, with 95% Wilson range",
                 range=[0, 62], showgrid=True, gridcolor=GRID)
fig.update_yaxes(showgrid=False)
style(fig, f"{int(head['reliably_late_routes'])} routes are reliably late; these are the worst 15",
      "Bar = late share; black line = 95% range. Every range sits above the network average, "
      "so the result is not luck. Small routes have wide ranges.", height=640)
fig.update_layout(margin=dict(l=20))
save(fig, "2_worst_routes_95_ranges.png")

# 3. Pareto ---------------------------------------------------------------------------
p = pd.read_csv(DATA / "pareto_summary.csv", dtype={"route_id": str}).head(20)
colours = [LATE if i < 10 else LATE_TINT for i in range(len(p))]
fig = go.Figure()
fig.add_bar(x=p["route_id"], y=p["late_share_pct"], marker_color=colours, marker_line_width=0,
            name="Share of all late visits")
fig.add_scatter(x=p["route_id"], y=p["late_cum_pct"], mode="lines+markers", name="Running total",
                line=dict(color=INK, width=2), marker=dict(size=8, color=INK))
top10 = p.iloc[9]
fig.add_annotation(x=9, y=top10["late_cum_pct"],
                   text=f"Top 10 routes = <b>{head['top10_late_share_pct']:.1f}%</b> of all late visits",
                   showarrow=True, arrowhead=0, ax=-40, ay=-70, xanchor="right", font=dict(size=14, color=INK),
                   bgcolor="rgba(255,255,255,0.9)")
fig.add_annotation(x=len(p) - 1, y=p["late_cum_pct"].iloc[-1], text="running total",
                   showarrow=False, yshift=16, font=dict(size=12, color=MUTED))
fig.add_annotation(x=0, y=p["late_share_pct"].iloc[0], text="each route's share",
                   showarrow=False, yshift=14, xanchor="left", xshift=-14, font=dict(size=12, color=MUTED))
fig.update_xaxes(title="Route, most late visits first (20 of 219 routes shown)", type="category")
fig.update_yaxes(title="% of all late stop visits", range=[0, 100])
style(fig, "Lateness is concentrated: 10 routes cause over half of all late visits",
      "Bars: each route's share of the 1,186 late stop visits. Line: running total.")
save(fig, "3_pareto_late_routes.png")

# 4. Late % by hour -----------------------------------------------------------------
h = pd.read_csv(DATA / "hourly_summary.csv")
peak = h.loc[h["late_pct"].idxmax()]
in_window = h["hour"].between(15, 20)
fig = go.Figure(go.Bar(x=h["hour"], y=h["late_pct"], marker_line_width=0,
                       marker_color=np.where(in_window, LATE, LATE_TINT)))
fig.add_vrect(x0=14.5, x1=20.5, fillcolor="#f4f4f4", line_width=0, layer="below")
fig.add_annotation(x=17.5, y=peak["late_pct"] + 1.3, text="15:00 to 20:00 window",
                   showarrow=False, font=dict(size=13, color=INK))
fig.add_annotation(x=peak["hour"], y=peak["late_pct"], text=f"Peak {peak['late_pct']:.1f}% at {int(peak['hour'])}:00",
                   showarrow=True, arrowhead=0, ax=55, ay=-25, xanchor="left", font=dict(size=13, color=INK))
fig.add_hline(y=NETWORK_LATE, line=dict(color=INK, width=1, dash="dash"))
fig.add_annotation(x=0, y=NETWORK_LATE, text=f"day average {NETWORK_LATE:.1f}%", showarrow=False,
                   yshift=10, xanchor="left", font=dict(size=12, color=INK))
fig.update_xaxes(title="Hour of day (Edmonton time); 1:00 to 4:00 left out (under 100 visits)",
                 dtick=1, range=[-0.6, 23.6])
fig.update_yaxes(title="Late (more than 5 min), % of stop visits", range=[0, 11])
style(fig, "Late running builds through the afternoon and peaks in the evening",
      "About 1% of stop visits are late before 07:00; late share reaches 4.7 to 8.6% between 15:00 and 20:00.")
save(fig, "4_late_by_hour.png")

# 5. Weekday x hour heatmap -----------------------------------------------------------
heat = pd.read_csv(DATA / "weekday_hour_summary.csv")
pv = (heat.pivot(index="weekday", columns="hour", values="late_pct")
        .reindex(index=WEEKDAYS, columns=range(24)))
text = pv.map(lambda x: "" if pd.isna(x) else f"{x:.0f}")
fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, colorscale=LATE_RAMP, zmin=0,
                           text=text.values, texttemplate="%{text}", textfont=dict(size=11),
                           xgap=2, ygap=2, hoverongaps=False,
                           colorbar=dict(title=dict(text="% late"), thickness=14)))
fig.update_yaxes(autorange="reversed", showgrid=False)
fig.update_xaxes(title="Hour of day (Edmonton time)", dtick=1, range=[-0.5, 23.5], showgrid=False)
style(fig, "Late share by weekday and hour",
      "Cell = % of stop visits more than 5 min late. Blank = under 30 visits "
      "(Wed 15:00-19:00: collector outage). One week only, so single cells are noisy.", height=480)
fig.update_layout(plot_bgcolor="white")
save(fig, "5_weekday_hour_heatmap.png")
