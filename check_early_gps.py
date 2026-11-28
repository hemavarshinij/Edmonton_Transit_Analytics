"""
check_early_gps.py
An independent check of the "buses run early" finding, using GPS.

The headline delay comes from the feed itself (its own predicted delay). If the feed says
a bus reached a stop 3 minutes early, was the bus really that close to the stop by then?

A "bracket" test, for stop visits whose trip is in the downloaded timetable:
  * the feed's implied arrival time = scheduled time (stop_times) + feed delay
  * at the visit's last reading the GPS shows the bus within 100 m of the stop (so it arrives about then)
  * L = the last earlier GPS point where the bus was still more than 400 m from the stop
  * the bus cannot have arrived before L, so a feed arrival time earlier than L is physically impossible

It reports how often the feed's arrival time is impossible (too early), overall and for the
visits the feed called early. GPS points come about every 66 s, so a small margin is allowed.

Run from the project folder:  python3 check_early_gps.py
Needs pandas and numpy only (reads the raw GPS file, about a minute).
Writes data/summary/early_check.csv.
"""
import numpy as np
import pandas as pd

NEAR_M, FAR_M = 100, 400
LOOKBACK_S = 600
MARGIN_S = 30
LAT0 = 53.5
KX, KY = 111320 * np.cos(np.radians(LAT0)), 110574.0

# 1. Stop visits in the timetable, with the stop's location
v = pd.read_csv("data/clean/stop_visits.csv", dtype={"trip_id": str, "stop_id": str})
v = v[v["in_timetable"] & v["stop_lat"].notna()].copy()
v["vid"] = np.arange(len(v))
v["sx"] = v["stop_lon"] * KX
v["sy"] = v["stop_lat"] * KY

# 2. Scheduled time at that stop (service day = reading date, or the day before after midnight)
st = pd.read_csv("data/raw/gtfs_static/stop_times.csv", dtype=str,
                 usecols=["trip_id", "arrival_time", "stop_sequence"])
st = st[st["trip_id"].isin(set(v["trip_id"]))].copy()
hms = st["arrival_time"].str.split(":", expand=True).astype(int)
st["sched_s"] = hms[0] * 3600 + hms[1] * 60 + hms[2]
st["seq"] = st["stop_sequence"].astype(int)
v = v.merge(st[["trip_id", "seq", "sched_s"]], on=["trip_id", "seq"], how="inner")


def midnight(date_str, offset_days=0):
    d = pd.Timestamp(date_str, tz="America/Edmonton") + pd.Timedelta(days=offset_days)
    return d.timestamp()


c0 = v["date"].map(midnight) + v["sched_s"]
c1 = v["date"].map(lambda s: midnight(s, -1)) + v["sched_s"]
use1 = (c1 + v["delay_sec"] - v["ts"]).abs() < (c0 + v["delay_sec"] - v["ts"]).abs()
v["sched_ts"] = np.where(use1, c1, c0)
v["feed_arrival"] = v["sched_ts"] + v["delay_sec"]
n_timetable = len(v)

# 3. GPS points of those trips
p = pd.read_csv("data/raw/vehicle_positions.csv", dtype={"trip_id": str},
                usecols=["ts", "trip_id", "lat", "lon"]).dropna(subset=["trip_id"])
p = p[p["trip_id"].isin(set(v["trip_id"]))].copy()
p["x"] = p["lon"] * KX
p["y"] = p["lat"] * KY
p = p.rename(columns={"ts": "pts"})

m = v[["vid", "trip_id", "ts", "sx", "sy"]].merge(p[["trip_id", "pts", "x", "y"]], on="trip_id")
m = m[(m["pts"] <= m["ts"]) & (m["pts"] >= m["ts"] - LOOKBACK_S)].copy()
m["dist"] = np.hypot(m["sx"] - m["x"], m["sy"] - m["y"])

# distance at the last reading itself (same snapshot)
at_ts = m[m["pts"] == m["ts"]].groupby("vid")["dist"].min().rename("dist_at_last")
# last earlier moment the bus was still far from the stop
far = (m[(m["pts"] < m["ts"]) & (m["dist"] > FAR_M)].groupby("vid")["pts"].max().rename("last_far_ts"))

r_all = v.merge(at_ts, on="vid")
r_all["feed_early"] = r_all["delay_sec"] < -60
r = r_all.merge(far, on="vid", how="left")
r = r[r["dist_at_last"] <= NEAR_M]                 # the bus is at the stop at the last reading
r = r.dropna(subset=["last_far_ts"])               # and we saw it far away just before
r["impossible"] = r["feed_arrival"] < (r["last_far_ts"] - MARGIN_S)
r["feed_early"] = r["delay_sec"] < -60


def pct(mask_true, base):
    return round(float(mask_true.mean() * 100), 1) if len(base) else float("nan")


early = r[r["feed_early"]]
rows = [
    ("stop visits in the timetable with a stop location", n_timetable),
    ("median distance from the stop at the last reading (m), all", float(r_all["dist_at_last"].median())),
    ("median distance from the stop at the last reading (m), feed called early",
     float(r_all.loc[r_all["feed_early"], "dist_at_last"].median())),
    ("median distance from the stop at the last reading (m), feed did not call early",
     float(r_all.loc[~r_all["feed_early"], "dist_at_last"].median())),
    ("share within 100 m of the stop at the last reading (%)", round(float((r_all["dist_at_last"] <= NEAR_M).mean() * 100), 1)),
    ("bus within 100 m of the stop at the last reading, and seen far away just before", len(r)),
    ("of those, feed said early by more than 1 min (%)", pct(r["feed_early"], r)),
    ("feed arrival time physically impossible, all checked visits (%)", pct(r["impossible"], r)),
    ("feed arrival time physically impossible, visits the feed called early (%)", pct(early["impossible"], early)),
    ("feed arrival time physically impossible, visits the feed did not call early (%)",
     pct(r.loc[~r["feed_early"], "impossible"], r[~r["feed_early"]])),
    ("median feed delay, checked visits (s)", float(r["delay_sec"].median())),
    ("median: feed arrival minus last-reading time (s)", float((r["feed_arrival"] - r["ts"]).median())),
]
out = pd.DataFrame(rows, columns=["measure", "value"])
out["value"] = out["value"].round(1)
out.to_csv("data/summary/early_check.csv", index=False)
print(out.to_string(index=False))
