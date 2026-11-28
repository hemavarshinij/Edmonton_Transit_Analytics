"""
check_outliers.py
Does setting aside extreme delays (under -10 min or over +60 min) change the findings?
Rebuilds the stop-visit table WITHOUT the outlier filter and compares it with the main one.

Run from the project folder:  python3 check_outliers.py
Needs only pandas and numpy. Writes data/summary/outlier_check.csv.
"""
import numpy as np
import pandas as pd

Z = 1.959964


def wilson_low(k, n):
    p = k / n
    centre = (p + Z ** 2 / (2 * n)) / (1 + Z ** 2 / n)
    half = Z * np.sqrt(p * (1 - p) / n + Z ** 2 / (4 * n ** 2)) / (1 + Z ** 2 / n)
    return (centre - half) * 100


def stop_visits(d):
    d = d.copy()
    d["seq"] = pd.to_numeric(d["stop_sequence"], errors="coerce")
    d = d.dropna(subset=["seq"])
    d["ts"] = d["ts"].astype(int)
    d["date"] = (pd.to_datetime(d["ts"], unit="s", utc=True)
                 .dt.tz_convert("America/Edmonton").dt.date)
    return d.sort_values("ts").groupby(["date", "trip_id", "seq"]).tail(1).copy()


def summarise(v, label):
    late = v["delay_sec"] > 300
    early = v["delay_sec"] < -60
    v = v.assign(is_late=late)
    g = (v.groupby("route_id").agg(visits=("delay_sec", "size"), late_n=("is_late", "sum"),
                                   late_pct=("is_late", "mean")))
    g = g[g["visits"] >= 30].copy()
    g["late_pct"] *= 100
    g["late_lo"] = wilson_low(g["late_n"], g["visits"])
    top15 = set(g.nlargest(15, "late_pct").index)
    reliable = set(g[g["late_lo"] > late.mean() * 100].index)
    return {"version": label, "stop_visits": len(v), "median_delay_s": float(v["delay_sec"].median()),
            "late_pct": round(late.mean() * 100, 1), "early_pct": round(early.mean() * 100, 1),
            "on_time_pct": round((~late & ~early).mean() * 100, 1), "routes_ranked": len(g),
            "reliably_late_routes": len(reliable)}, top15, reliable


d = pd.read_csv("data/clean/delays_clean.csv", dtype={"route_id": str, "stop_id": str, "trip_id": str})
main_v = stop_visits(d[~d["outlier"]])
all_v = stop_visits(d)

row_main, top_main, rel_main = summarise(main_v, "main (outliers set aside)")
row_all, top_all, rel_all = summarise(all_v, "with outliers kept")
row_all["outlier_visits_kept"] = int(((all_v["delay_sec"] < -600) | (all_v["delay_sec"] > 3600)).sum())
row_main["outlier_visits_kept"] = 0
row_all["top15_overlap_with_main"] = len(top_main & top_all)
row_main["top15_overlap_with_main"] = 15
row_all["reliably_late_overlap_with_main"] = len(rel_main & rel_all)
row_main["reliably_late_overlap_with_main"] = len(rel_main)

out = pd.DataFrame([row_main, row_all])
out.to_csv("data/summary/outlier_check.csv", index=False)
print(out.T.to_string(header=False))
