"""
build_summary.py
Turns the stop-visit table (data/clean/stop_visits.csv) into the small summary
tables that the dashboard and the README read. Nothing here changes the
analysis: it repeats, in one script, what analysis.ipynb does cell by cell.

Run from the project folder:
    python3 build_summary.py

Needs only pandas and numpy. Output goes to data/summary/.
"""
import math
import os

import numpy as np
import pandas as pd

SRC = "data/clean/stop_visits.csv"
OUT = "data/summary"

LATE_S = 300        # late = more than 5 minutes after schedule
EARLY_S = -60       # early = more than 1 minute before schedule
Z = 1.959964        # 95% confidence
MIN_ROUTE_VISITS = 30
MIN_HOUR_VISITS = 100
MIN_STOP_VISITS = 20
MIN_CELL_VISITS = 30


def wilson(k, n):
    """Wilson 95% interval for a share k/n (same method as statsmodels 'wilson')."""
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    p = k / n
    centre = (p + Z ** 2 / (2 * n)) / (1 + Z ** 2 / n)
    half = Z * np.sqrt(p * (1 - p) / n + Z ** 2 / (4 * n ** 2)) / (1 + Z ** 2 / n)
    return (centre - half) * 100, (centre + half) * 100


def two_prop_p(k1, n1, k2, n2):
    """Two-sided z-test for two shares with a pooled variance (same as proportions_ztest)."""
    p1, p2 = k1 / n1, k2 / n2
    pool = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pool * (1 - pool) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se
    return math.erfc(abs(z) / math.sqrt(2))


os.makedirs(OUT, exist_ok=True)
v = pd.read_csv(SRC, dtype={"route_id": str, "stop_id": str, "trip_id": str})
# A few live routes have no name in the static timetable. pandas groupby drops
# rows whose group key is blank, which silently removed 23 late visits from the
# Pareto total (found by cross-checking against the DuckDB SQL in sql2.py).
v["route_long_name"] = v["route_long_name"].fillna("(name not in static timetable)")

v["is_late"] = v["delay_sec"] > LATE_S
v["is_early"] = v["delay_sec"] < EARLY_S
v["is_on_time"] = ~(v["is_late"] | v["is_early"])
overall_late = v["is_late"].mean() * 100


def pct(x):
    return (x * 100).round(1)


# 1. Headline numbers -------------------------------------------------------
routes_all = v["route_id"].nunique()

# 2. Route scoreboard with confidence ranges ---------------------------------
routes = (v.groupby(["route_id", "route_long_name"])
            .agg(visits=("delay_sec", "size"),
                 median_delay_s=("delay_sec", "median"),
                 late_n=("is_late", "sum"),
                 early_n=("is_early", "sum"),
                 late_pct=("is_late", "mean"),
                 early_pct=("is_early", "mean"),
                 on_time_pct=("is_on_time", "mean"))
            .reset_index())
for c in ["late_pct", "early_pct", "on_time_pct"]:
    routes[c] = pct(routes[c])
routes["median_delay_s"] = routes["median_delay_s"].round(0)
routes = routes[routes["visits"] >= MIN_ROUTE_VISITS].copy()
lo, hi = wilson(routes["late_n"], routes["visits"])
routes["late_lo"] = np.round(lo, 1)
routes["late_hi"] = np.round(hi, 1)
routes["reliably_late"] = routes["late_lo"] > overall_late
routes = routes.sort_values("on_time_pct").reset_index(drop=True)
routes.to_csv(f"{OUT}/routes_summary.csv", index=False)

# 3. Pareto: how concentrated is lateness? (all routes, not only the 30+ ones)
par = (v.groupby(["route_id", "route_long_name"])["is_late"].sum()
         .rename("late_n").reset_index()
         .sort_values("late_n", ascending=False).reset_index(drop=True))
total_late = par["late_n"].sum()
par["late_share_pct"] = (par["late_n"] / total_late * 100).round(1)
par["late_cum_pct"] = (par["late_n"].cumsum() / total_late * 100).round(1)
par["rank"] = par.index + 1
par.head(30).to_csv(f"{OUT}/pareto_summary.csv", index=False)

# 4. Hour of day -----------------------------------------------------------
by_hour = (v.groupby("hour")
             .agg(visits=("delay_sec", "size"),
                  late_n=("is_late", "sum"),
                  early_n=("is_early", "sum"),
                  late_pct=("is_late", "mean"),
                  early_pct=("is_early", "mean"),
                  median_delay_s=("delay_sec", "median"))
             .reset_index())
by_hour["late_pct"] = pct(by_hour["late_pct"])
by_hour["early_pct"] = pct(by_hour["early_pct"])
by_hour["median_delay_s"] = by_hour["median_delay_s"].round(0)
by_hour = by_hour[by_hour["visits"] >= MIN_HOUR_VISITS]
by_hour.to_csv(f"{OUT}/hourly_summary.csv", index=False)

# 5. Weekday vs weekend ---------------------------------------------------
v["is_weekend"] = v["weekday"].isin(["Saturday", "Sunday"])
g = (v.groupby("is_weekend")
       .agg(visits=("delay_sec", "size"),
            late=("is_late", "sum"),
            early=("is_early", "sum"),
            median_delay_s=("delay_sec", "median")))
g["late_pct"] = (g["late"] / g["visits"] * 100).round(1)
g["early_pct"] = (g["early"] / g["visits"] * 100).round(1)
g.reset_index().to_csv(f"{OUT}/weekday_weekend.csv", index=False)
wk, we = g.loc[False], g.loc[True]
tests = []
for label in ["late", "early"]:
    p = two_prop_p(we[label], we["visits"], wk[label], wk["visits"])
    tests.append({"measure": label,
                  "weekend_pct": we[label + "_pct"],
                  "weekday_pct": wk[label + "_pct"],
                  "gap_points": round(we[label + "_pct"] - wk[label + "_pct"], 1),
                  "p_value": round(p, 4)})
pd.DataFrame(tests).to_csv(f"{OUT}/weekday_weekend_tests.csv", index=False)

# 6. Weekday x hour heat map and daily view -------------------------------
order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
hw = (v.groupby(["weekday", "hour"])
        .agg(visits=("delay_sec", "size"),
             late_pct=("is_late", "mean"),
             early_pct=("is_early", "mean"))
        .reset_index())
hw["late_pct"] = pct(hw["late_pct"])
hw["early_pct"] = pct(hw["early_pct"])
hw = hw[hw["visits"] >= MIN_CELL_VISITS].copy()
hw["weekday"] = pd.Categorical(hw["weekday"], categories=order, ordered=True)
hw.sort_values(["weekday", "hour"]).to_csv(f"{OUT}/weekday_hour_summary.csv", index=False)

daily = (v.groupby(["date", "weekday"])
           .agg(visits=("delay_sec", "size"),
                late_pct=("is_late", "mean"),
                early_pct=("is_early", "mean"),
                median_delay_s=("delay_sec", "median"))
           .reset_index())
daily["late_pct"] = pct(daily["late_pct"])
daily["early_pct"] = pct(daily["early_pct"])
daily["median_delay_s"] = daily["median_delay_s"].round(0)
daily.to_csv(f"{OUT}/daily_summary.csv", index=False)

# 7. Sensitivity: does the 'most late' list depend on the 5-minute rule? -----
thresholds = {"late_3min_pct": 180, "late_5min_pct": 300, "late_7min_pct": 420}
sens = pd.DataFrame({"route_id": routes["route_id"].values,
                     "route_long_name": routes["route_long_name"].values})
for name, t in thresholds.items():
    rate = (v.assign(flag=v["delay_sec"] > t).groupby("route_id")["flag"].mean() * 100)
    sens[name] = sens["route_id"].map(rate).round(1)
tops = {n: set(sens.nlargest(15, n)["route_id"]) for n in thresholds}
common = sorted(set.intersection(*tops.values()))
rho = sens[list(thresholds)].corr(method="spearman")
pd.DataFrame([
    {"measure": "routes in all three top-15 lists (of 15)", "value": len(common)},
    {"measure": "rank agreement 3 min vs 5 min", "value": round(rho.loc["late_3min_pct", "late_5min_pct"], 2)},
    {"measure": "rank agreement 5 min vs 7 min", "value": round(rho.loc["late_5min_pct", "late_7min_pct"], 2)},
    {"measure": "rank agreement 3 min vs 7 min", "value": round(rho.loc["late_3min_pct", "late_7min_pct"], 2)},
]).to_csv(f"{OUT}/sensitivity_summary.csv", index=False)
sens.to_csv(f"{OUT}/sensitivity_routes.csv", index=False)
pd.DataFrame({"route_id": common}).to_csv(f"{OUT}/sensitivity_common_routes.csv", index=False)

# 8. Stop map -----------------------------------------------------------------
stops = (v.dropna(subset=["stop_lat", "stop_lon"])
           .groupby(["stop_id", "stop_name", "stop_lat", "stop_lon"])
           .agg(visits=("delay_sec", "size"),
                late_pct=("is_late", "mean"),
                early_pct=("is_early", "mean"),
                median_delay_s=("delay_sec", "median"))
           .reset_index())
stops["late_pct"] = pct(stops["late_pct"])
stops["early_pct"] = pct(stops["early_pct"])
stops["median_delay_s"] = stops["median_delay_s"].round(0)
stops = stops[stops["visits"] >= MIN_STOP_VISITS]
stops.to_csv(f"{OUT}/stops_summary.csv", index=False)

# 8b. Delay distribution in 30-second buckets (for the overview chart) -----------
clip = v[(v["delay_sec"] >= -600) & (v["delay_sec"] < 1800)]
dist = (np.floor(clip["delay_sec"] / 30) * 30).astype(int).value_counts().sort_index()
(dist.rename_axis("bin_start").reset_index(name="visits")
     .to_csv(f"{OUT}/delay_distribution.csv", index=False))

# 9. Headline ------------------------------------------------------------------
headline = pd.DataFrame([{
    "stop_visits": len(v),
    "routes_analysed": len(routes),
    "routes_seen": routes_all,
    "stops_seen": v["stop_id"].nunique(),
    "days_covered": v["date"].nunique(),
    "first_date": v["date"].min(),
    "last_date": v["date"].max(),
    "median_delay_s": float(v["delay_sec"].median()),
    "late_pct": round(overall_late, 1),
    "early_pct": round(v["is_early"].mean() * 100, 1),
    "on_time_pct": round(v["is_on_time"].mean() * 100, 1),
    "reliably_late_routes": int(routes["reliably_late"].sum()),
    "top10_late_share_pct": round(par.head(10)["late_n"].sum() / total_late * 100, 1),
    "over_30min_n": int((v["delay_sec"] >= 1800).sum()),
}])
headline.to_csv(f"{OUT}/headline.csv", index=False)

print(headline.T.to_string(header=False))
print("\nweekday vs weekend")
print(pd.DataFrame(tests).to_string(index=False))
print("\nsensitivity: common routes", common)
print(rho.round(2).to_string())
print("\nfiles written to", OUT, ":", sorted(os.listdir(OUT)))
