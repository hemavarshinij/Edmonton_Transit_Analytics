"""
Edmonton bus punctuality dashboard (Streamlit).

Run from the project folder:
    streamlit run dashboard/app.py

It reads only the small summary tables in data/summary/ (made by build_summary.py),
never the raw feed files.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data" / "summary"
REPO = "https://github.com/hemavarshinij/Edmonton_Transit_Analytics"

# One colour per meaning, used everywhere: early = blue, on time = aqua, late = orange.
EARLY, ONTIME, LATE = "#257de0", "#00b894", "#f47230"
EARLY_TINT, LATE_TINT = "#a9cdf4", "#f9c9ad"            # context bars when one bar is highlighted
LATE_RAMP = [[0.0, "#fdeee4"], [0.25, "#f9b48c"], [0.5, "#f47230"],
             [0.75, "#b84a14"], [1.0, "#6e2a09"]]         # one-hue ramp for "% late"
GRID = "rgba(128,128,128,0.25)"
INK = "rgba(128,128,128,0.9)"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Facts from the collection step (gaps.py and the raw file row counts).
COLLECTION = {
    "positions": "2.38 million",
    "snapshots": "8,768",
    "span": "Mon 19 Oct 08:36 to Mon 26 Oct 06:38, Edmonton time",
    "uptime": "about 96%",
    "gap": "one 6-hour internet outage on Wed 21 Oct (14:09 to 20:11)",
    "delay_rows_raw": "87,010",
    "delay_rows_clean": "67,310",
}

st.set_page_config(page_title="Edmonton bus punctuality", layout="wide")


@st.cache_data
def load(name):
    return pd.read_csv(DATA / name, dtype={"route_id": str, "stop_id": str})


def tidy(fig, height=360):
    """Shared chart styling: no chart title (the heading above carries it), quiet grid."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=10, b=10),
                      legend_title_text="", bargap=0.15)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID)
    return fig


head = load("headline.csv").iloc[0]
routes = load("routes_summary.csv")
pareto = load("pareto_summary.csv")
hourly = load("hourly_summary.csv")
wkend = load("weekday_weekend.csv")
tests = load("weekday_weekend_tests.csv")
heat = load("weekday_hour_summary.csv")
daily = load("daily_summary.csv")
sens = load("sensitivity_summary.csv")
stops = load("stops_summary.csv")
dist = load("delay_distribution.csv")
outl = load("outlier_check.csv")
early_chk = load("early_check.csv")["value"].tolist()   # order set in check_early_gps.py

# ------------------------------------------------------------------ header
st.title("Edmonton bus punctuality")
st.markdown(
    "**How early or late do Edmonton Transit buses run, and where and when does it matter?** "
    f"Based on the live ETS GTFS-Realtime feed, {head['first_date']} to {head['last_date']}: "
    f"**{int(head['stop_visits']):,} stop visits** across **{int(head['routes_seen'])} routes** "
    f"({int(head['routes_analysed'])} routes with at least 30 visits are ranked)."
)

median_s = float(head["median_delay_s"])
k1, k2, k3, k4 = st.columns(4)
k1.metric("Typical stop visit", f"{abs(median_s):.0f} s {'early' if median_s < 0 else 'late'}",
          help="Median delay across all stop visits. Negative delay means ahead of schedule.")
k2.metric("Early (more than 1 min)", f"{head['early_pct']:.1f}%")
k3.metric("On time (1 min early to 5 min late)", f"{head['on_time_pct']:.1f}%")
k4.metric("Late (more than 5 min)", f"{head['late_pct']:.1f}%")

peak = hourly.loc[hourly["late_pct"].idxmax()]
low_early = hourly.loc[hourly["early_pct"].idxmin()]
st.markdown(
    f"- **Buses mostly run early, not late.** {head['early_pct']:.1f}% of stop visits were more than "
    f"1 minute early; only {head['late_pct']:.1f}% were more than 5 minutes late.\n"
    f"- **Lateness is concentrated.** The 10 routes with the most late visits produce "
    f"{head['top10_late_share_pct']:.1f}% of all late visits, and {int(head['reliably_late_routes'])} routes "
    f"are late more often than the network average even after allowing for small samples.\n"
    f"- **Late visits peak in the evening rush.** The late share is highest at "
    f"{int(peak['hour']):02d}:00 ({peak['late_pct']:.1f}%) and about 1% overnight; early running is "
    f"lowest at {int(low_early['hour']):02d}:00 ({low_early['early_pct']:.1f}%)."
)

tab_over, tab_routes, tab_time, tab_week, tab_map, tab_method = st.tabs(
    ["Overview", "Routes", "Time of day", "Weekday vs weekend", "Stop map", "Method and limits"])

# ------------------------------------------------------------------ overview
with tab_over:
    st.markdown("##### How far off schedule is a typical stop visit?")
    d = dist.copy()
    d["group"] = np.where(d["bin_start"] < -60, "Early (more than 1 min)",
                          np.where(d["bin_start"] >= 300, "Late (more than 5 min)", "On time"))
    fig = px.bar(d, x="bin_start", y="visits", color="group",
                 color_discrete_map={"Early (more than 1 min)": EARLY, "On time": ONTIME,
                                     "Late (more than 5 min)": LATE},
                 category_orders={"group": ["Early (more than 1 min)", "On time",
                                            "Late (more than 5 min)"]})
    fig.update_xaxes(title="Delay in seconds (negative = early, positive = late); each bar is a 30-second bucket")
    fig.update_yaxes(title="Stop visits")
    st.plotly_chart(tidy(fig, 380), key="dist")
    st.caption(f"Visits more than 10 minutes early were set aside as outliers, and "
               f"{int(head['over_30min_n'])} visits later than 30 minutes are off the right edge of this chart.")

    st.markdown("##### From raw feed to insight")
    flow = pd.DataFrame({
        "Step": ["Vehicle positions collected", "Snapshots of the whole fleet", "Delay readings in the raw file",
                 "After removing blanks and duplicates", "Stop visits analysed (one per bus per stop)"],
        "Count": [COLLECTION["positions"], COLLECTION["snapshots"], COLLECTION["delay_rows_raw"],
                  COLLECTION["delay_rows_clean"], f"{int(head['stop_visits']):,}"],
    })
    st.dataframe(flow, hide_index=True)
    st.caption(f"Collected {COLLECTION['span']}; the collector was live {COLLECTION['uptime']} of the time "
               f"(the only large gap: {COLLECTION['gap']}).")

# ------------------------------------------------------------------ routes
with tab_routes:
    st.markdown("##### Which routes are early or late most often?")
    left, right = st.columns([1, 3])
    with left:
        metric = st.radio("Rank routes by", ["Late %", "Early %", "On-time %"])
        min_v = st.slider("Minimum stop visits per route", 30, 200, 30, step=10)
        top_n = st.slider("Routes to show", 5, 30, 15)
        only_reliable = st.checkbox("Only routes that are reliably late", value=False,
                                    help="Routes whose whole 95% range is above the network late rate.")
    col = {"Late %": "late_pct", "Early %": "early_pct", "On-time %": "on_time_pct"}[metric]
    colour = {"Late %": LATE, "Early %": EARLY, "On-time %": ONTIME}[metric]
    sel = routes[routes["visits"] >= min_v]
    if only_reliable:
        sel = sel[sel["reliably_late"]]
    sel = sel.sort_values(col, ascending=False).head(top_n).sort_values(col)
    with right:
        if sel.empty:
            st.info("No routes match these filters.")
        else:
            sel = sel.assign(label=sel["route_id"] + "  " + sel["route_long_name"].str.slice(0, 34))
            fig = go.Figure(go.Bar(
                x=sel[col], y=sel["label"], orientation="h", marker_color=colour,
                customdata=sel[["visits", "median_delay_s", "late_lo", "late_hi"]].to_numpy(),
                hovertemplate=("%{y}<br>" + metric + ": %{x:.1f}%<br>%{customdata[0]:.0f} visits"
                               "<br>median delay %{customdata[1]:.0f} s<extra></extra>"),
                text=sel[col].round(1).astype(str) + "%", textposition="outside", cliponaxis=False))
            if col == "late_pct":
                fig.update_traces(error_x=dict(type="data", symmetric=False,
                                               array=sel["late_hi"] - sel["late_pct"],
                                               arrayminus=sel["late_pct"] - sel["late_lo"],
                                               thickness=1.5, color=INK))
            fig.update_xaxes(title=metric.replace(" %", " (% of stop visits)") +
                             (", with 95% range" if col == "late_pct" else ""))
            st.plotly_chart(tidy(fig, max(320, 26 * len(sel) + 90)), key="route_bars")
    st.caption("The thin line on each late-% bar is the 95% range. Routes with few visits have wide ranges, "
               "so two routes with overlapping ranges cannot be ranked against each other.")

    st.markdown("##### How concentrated is lateness?")
    p = pareto.head(15)
    fig = go.Figure()
    fig.add_bar(x=p["route_id"], y=p["late_share_pct"], marker_color=LATE, name="Share of all late visits",
                customdata=p["route_long_name"],
                hovertemplate="%{customdata}<br>%{y:.1f}% of all late visits<extra></extra>")
    fig.add_scatter(x=p["route_id"], y=p["late_cum_pct"], mode="lines+markers", name="Running total",
                    line=dict(color=INK, width=2), marker=dict(size=8),
                    hovertemplate="Top %{x} routes: %{y:.1f}% cumulative<extra></extra>")
    fig.update_xaxes(title="Route (most late visits first)", type="category")
    fig.update_yaxes(title="% of all late stop visits", range=[0, 100])
    st.plotly_chart(tidy(fig, 360), key="pareto")

    st.markdown("##### All ranked routes")
    show = routes.assign(reliably_late=np.where(routes["reliably_late"], "yes", "")).rename(columns={
        "route_id": "Route", "route_long_name": "Name", "visits": "Stop visits",
        "median_delay_s": "Median delay (s)", "late_pct": "Late %", "late_lo": "Late % low",
        "late_hi": "Late % high", "early_pct": "Early %", "on_time_pct": "On-time %",
        "reliably_late": "Reliably late"})
    st.dataframe(show[["Route", "Name", "Stop visits", "Median delay (s)", "Early %", "On-time %",
                       "Late %", "Late % low", "Late % high", "Reliably late"]], hide_index=True)

# ------------------------------------------------------------------ time of day
with tab_time:
    st.markdown("##### When do buses run late or early?")
    a, b = st.columns(2)
    hl = hourly.copy()
    hl["late_colour"] = np.where(hl["late_pct"] == hl["late_pct"].max(), LATE, LATE_TINT)
    hl["early_colour"] = np.where(hl["early_pct"] == hl["early_pct"].min(), EARLY, EARLY_TINT)
    with a:
        fig = go.Figure(go.Bar(x=hl["hour"], y=hl["late_pct"], marker_color=hl["late_colour"],
                               customdata=hl["visits"],
                               hovertemplate="%{x}:00 to %{x}:59<br>%{y:.1f}% late (%{customdata} visits)<extra></extra>"))
        fig.update_xaxes(title="Hour of day (Edmonton time)", dtick=2)
        fig.update_yaxes(title="Late (more than 5 min), % of visits")
        st.markdown("**Late share by hour** (peak highlighted)")
        st.plotly_chart(tidy(fig, 320), key="late_hour")
    with b:
        fig = go.Figure(go.Bar(x=hl["hour"], y=hl["early_pct"], marker_color=hl["early_colour"],
                               customdata=hl["visits"],
                               hovertemplate="%{x}:00 to %{x}:59<br>%{y:.1f}% early (%{customdata} visits)<extra></extra>"))
        fig.update_xaxes(title="Hour of day (Edmonton time)", dtick=2)
        fig.update_yaxes(title="Early (more than 1 min), % of visits")
        st.markdown("**Early share by hour** (lowest highlighted)")
        st.plotly_chart(tidy(fig, 320), key="early_hour")
    st.caption("Hours 1 to 4 are left out because buses barely run then (fewer than 100 stop visits). "
               "Overnight rates rest on small counts.")

    st.markdown("##### Late share by weekday and hour")
    pivot = (heat.pivot(index="weekday", columns="hour", values="late_pct")
             .reindex(index=WEEKDAYS, columns=range(24)))
    fig = go.Figure(go.Heatmap(z=pivot.values, x=pivot.columns, y=pivot.index, colorscale=LATE_RAMP,
                               zmin=0, hoverongaps=False, colorbar=dict(title="% late"),
                               hovertemplate="%{y} %{x}:00<br>%{z:.1f}% late<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="Hour of day (Edmonton time)", dtick=2, range=[-0.5, 23.5])
    st.plotly_chart(tidy(fig, 340), key="heat")
    st.caption("Empty cells have fewer than 30 stop visits. Wednesday 15:00 to 19:00 is blank because of the collection outage.")

# ------------------------------------------------------------------ weekday vs weekend
with tab_week:
    st.markdown("##### Do weekends look different?")
    t = tests.set_index("measure")
    w1, w2 = st.columns(2)
    for box, name, label in [(w1, "late", "Late (more than 5 min)"), (w2, "early", "Early (more than 1 min)")]:
        r = t.loc[name]
        verdict = "clear difference" if r["p_value"] < 0.05 else "no clear difference"
        box.metric(label + ": weekend", f"{r['weekend_pct']:.1f}%",
                   delta=f"{r['gap_points']:+.1f} points vs weekday ({r['weekday_pct']:.1f}%)",
                   delta_color="off")
        box.caption(f"p-value {r['p_value']:.4f}: {verdict}.")
    st.caption("A small p-value (below 0.05) means luck alone rarely produces a gap this big. It does not "
               "say the gap is large: weekend lateness is only about a point lower. Only one Saturday and "
               "one Sunday were observed, and visits on the same trip are not fully independent, so treat "
               "this as indicative.")

    st.markdown("##### Day by day")
    dd = daily.assign(day=pd.to_datetime(daily["date"]).dt.strftime("%a %d %b"))
    c, d_ = st.columns(2)
    with c:
        fig = go.Figure(go.Bar(x=dd["day"], y=dd["late_pct"], marker_color=LATE, customdata=dd["visits"],
                               hovertemplate="%{x}<br>%{y:.1f}% late (%{customdata} visits)<extra></extra>"))
        fig.update_yaxes(title="Late, % of visits")
        st.markdown("**Late share**")
        st.plotly_chart(tidy(fig, 300), key="late_day")
    with d_:
        fig = go.Figure(go.Bar(x=dd["day"], y=dd["early_pct"], marker_color=EARLY, customdata=dd["visits"],
                               hovertemplate="%{x}<br>%{y:.1f}% early (%{customdata} visits)<extra></extra>"))
        fig.update_yaxes(title="Early, % of visits")
        st.markdown("**Early share**")
        st.plotly_chart(tidy(fig, 300), key="early_day")
    st.caption("Wed 21 Oct has fewer visits because of the 6-hour internet outage. Mon 26 Oct is only "
               "the early morning before collection stopped.")

# ------------------------------------------------------------------ map
with tab_map:
    st.markdown("##### Where do late visits happen?")
    st.caption(f"{len(stops)} stops with at least 20 stop visits. Colour = share of visits more than "
               "5 minutes late; size = number of visits.")
    try:
        fig = px.scatter_map(stops, lat="stop_lat", lon="stop_lon", color="late_pct", size="visits",
                             size_max=16, color_continuous_scale=[c[1] for c in LATE_RAMP],
                             hover_name="stop_name",
                             hover_data={"visits": True, "late_pct": ":.1f", "early_pct": ":.1f",
                                         "median_delay_s": ":.0f", "stop_lat": False, "stop_lon": False},
                             labels={"late_pct": "% late"}, zoom=9.6,
                             center={"lat": 53.54, "lon": -113.49}, map_style="open-street-map")
        fig.update_layout(height=560, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, key="stop_map")
    except Exception:
        st.map(stops.rename(columns={"stop_lat": "latitude", "stop_lon": "longitude"}),
               latitude="latitude", longitude="longitude", size="visits")

# ------------------------------------------------------------------ method
with tab_method:
    st.markdown("##### What was measured")
    st.markdown(
        "- **Source:** City of Edmonton Open Data, Edmonton Transit Service GTFS-Realtime (trip updates and "
        "vehicle positions), polled about every 66 seconds (collector set to 60 s plus download time), joined to the static GTFS routes and stops.\n"
        "- **Delay:** the feed's own predicted delay at the bus's next stop. Negative means ahead of schedule. "
        "It is not a GPS-verified arrival time.\n"
        "- **Unit of analysis:** one row per bus per stop (the last reading before the bus reached it). Counting "
        "every reading would over-weight buses waiting at the start of a trip: stops 1 to 3 were 25% of readings "
        "but 5% of stop visits.\n"
        "- **Definitions:** on time = 1 minute early to 5 minutes late; early = more than 1 minute early; "
        "late = more than 5 minutes late. Delays under -10 minutes or over +60 minutes were set aside as outliers.")
    st.markdown("##### How the findings were checked")
    n_common = int(sens.loc[0, "value"])
    rho_lo = float(sens.loc[1:, "value"].min())
    st.markdown(
        f"- **Does the 5-minute rule drive the result?** No. {n_common} of the 15 most-late routes appear under "
        f"3-, 5- and 7-minute definitions of late (rank agreement {rho_lo:.2f} to "
        f"{float(sens.loc[1:, 'value'].max()):.2f}).\n"
        "- **Small samples:** routes need at least 30 visits to be ranked, and late shares carry 95% (Wilson) ranges.\n"
        "- **Weekday vs weekend:** two-proportion z-test, one Saturday and one Sunday only.")
    main_row, kept_row = outl.iloc[0], outl.iloc[1]
    st.markdown(
        f"- **Do the extreme delays matter?** No. Keeping the {int(kept_row['outlier_visits_kept'])} extreme "
        f"stop visits instead of setting them aside gives late {kept_row['late_pct']:.1f}% (was "
        f"{main_row['late_pct']:.1f}%), early {kept_row['early_pct']:.1f}% (was {main_row['early_pct']:.1f}%), "
        f"the same {int(kept_row['top15_overlap_with_main'])} of 15 most-late routes, and "
        f"{int(kept_row['reliably_late_overlap_with_main'])} of {int(main_row['reliably_late_routes'])} "
        "reliably late routes unchanged.\n"
        f"- **Is the early share real? Not confirmed.** Against the buses' GPS for the "
        f"{int(early_chk[0]):,} visits that are in the timetable, the bus was a median {early_chk[1]:.0f} m "
        f"from the stop at the last reading ({early_chk[2]:.0f} m when the feed said early), so the feed's delay "
        f"is attached to the right moment. A stricter physical test (could the feed's arrival time have "
        f"happened at all?) could run on only {int(early_chk[5])} visits, found none impossible, but those are "
        "too few and too unrepresentative to confirm or refute the early share. It stays a feed-reported finding.")
    st.markdown("##### Limits to keep in mind")
    st.markdown(
        "- One week of data in one season (Mon 19 to Mon 26 Oct 2026), so no seasonal or long-run claims.\n"
        "- A 6-hour collection outage on Wed 21 Oct; the collector was live about 96% of the time.\n"
        "- The feed's delay is a prediction. The very high early share is reported as measured and is a "
        "question for follow-up, not a verified fact about driver behaviour.\n"
        "- The collector saved each trip's next-stop arrival delay only (about 9 trip rows per snapshot), so "
        "the data is a sample of stop visits, not every stop of every trip.\n"
        "- Only about 38% of stop visits matched the downloaded static timetable, so timetable-based "
        "measures were not used; the delay itself comes from the live feed.\n"
        "- Each trip appears at roughly one stop, so how delay builds up along a trip cannot be studied.\n"
        "- Patterns by hour or route are described, not explained: no causes (traffic, weather, scheduling) "
        "were tested.")

st.divider()
st.caption(f"Built by Hemavarshini Jayaraman. Data: City of Edmonton Open Data (ETS GTFS and GTFS-Realtime). "
           f"Code and method: {REPO}")
