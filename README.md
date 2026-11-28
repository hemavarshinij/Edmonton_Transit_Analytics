# Edmonton Transit: Turning Real-Time Bus Data into Visual Insights

**Question:** How early or late do Edmonton Transit (ETS) buses run, and where and when does it matter most?

An end-to-end analytics project (live data collection, cleaning, SQL, statistics, dashboard) built from one week of the live ETS GTFS-Realtime feed.

**Live dashboard:** https://edmonton-transit-analytics.streamlit.app  
**One-page summary:** [docs/one_page_summary.md](docs/one_page_summary.md) | **SQL findings:** [docs/sql_findings.md](docs/sql_findings.md)

## Headline numbers (19-26 Oct 2026)

| KPI | Value |
|---|---|
| Stop visits analysed | 28,708 across 219 routes, 286 stops, 8 days |
| Late (more than 5 min behind) | 4.1% |
| Early (more than 1 min ahead) | 61.5% (as reported by the feed) |
| On time | 34.4% |
| Routes ranked (30+ visits) | 143 |
| Routes reliably late (95% interval above the network rate) | 24 |
| Share of all late visits on the 10 worst routes | 53.5% |

![Delay distribution: 61.5% early, 34.4% on time, 4.1% late](docs/charts/1_delay_distribution.png)

## Key findings

1. **Lateness is concentrated.** 10 of 219 routes account for 53.5% of late visits, and 24 routes are reliably worse than the network average, not just unlucky samples (Wilson 95% intervals).
2. **Late running peaks in the afternoon and evening.** About 1% of stop visits are late before 07:00; between 15:00 and 20:00 it is 4.7 to 8.6%, peaking at 8.6% at 19:00.
3. **Weekends are slightly better on lateness** (3.2% vs 4.4% late, p = 0.0001), but this rests on one Saturday and one Sunday.
4. **The feed says buses are mostly early** (61.5% more than 1 minute ahead). This is a feed-reported figure: a GPS check could not confirm or refute it (see Checks).

![Pareto: the 10 worst routes cause 53.5% of late visits](docs/charts/3_pareto_late_routes.png)

![Late share by hour: peak 8.6% at 19:00](docs/charts/4_late_by_hour.png)

All five charts, including the [worst routes with 95% ranges](docs/charts/2_worst_routes_95_ranges.png) and the [weekday x hour heatmap](docs/charts/5_weekday_hour_heatmap.png), are in [docs/charts/](docs/charts/).

## Recommendation (business view)

Start schedule and operations reviews with the 24 reliably late routes, beginning with the 10 that carry over half of all late visits (7 of them start or end at West Edmonton Mall or Century Park), and focus on the 15:00-20:00 window. Separately, ask ETS whether the high early share is real early running or a feature of how the feed predicts arrivals, because early buses make riders miss them.

## How it works

1. `collector.py` saved a snapshot of the live feed every 60 seconds (about 66 seconds apart in practice): 2.38 million bus positions in 8,768 snapshots.
2. `gaps.py` checked collection gaps (live about 96% of the time; one 6-hour outage on Wed 21 Oct).
3. `clean.py` removed duplicates and impossible delays (below -10 min or above +60 min), then built a **stop-visit table**: one row per date + trip + stop. This stops buses waiting at the start of a trip being counted many times: stops 1 to 3 were 25% of raw readings but only 5% of stop visits.
4. `sql1.py` and `sql2.py` answer the key questions again in SQL (DuckDB) as an independent cross-check; see [docs/sql_findings.md](docs/sql_findings.md).
5. `analysis.ipynb` is the step-by-step analysis with plain-language explanations.
6. `build_summary.py` turns the stop-visit table into small summary tables in `data/summary/`.
7. `make_charts.py` makes the five presentation charts in `docs/charts/`.
8. `dashboard/app.py` (Streamlit + Plotly) shows everything in 6 tabs.
9. `check_outliers.py` and `check_early_gps.py` are the robustness checks.

## Definitions

- **delay** = the feed's own predicted delay at the next stop (negative = early)
- **late** > +300 s, **early** < -60 s, **on time** = -60 to +300 s
- Routes need at least 30 visits to be ranked.

## Checks

- **Outliers:** keeping the 138 extreme visits leaves late at 4.1% and moves early from 61.5% to 61.7%; the same 15 of 15 top routes and 24 of 24 reliably late routes.
- **Threshold sensitivity:** with a 3, 5 or 7 minute late threshold, route rankings agree strongly (Spearman 0.92 to 0.99); 11 of 15 top routes appear in all three lists.
- **SQL cross-check:** every KPI matches between pandas and DuckDB. The check caught one bug (pandas `groupby` silently dropped 3 routes with no name in the static timetable), which moved the top-10 share from 54.7% to the correct 53.5%.
- **GPS check of the early finding: inconclusive.** For timetable-matched visits the bus was a median 159 m from the stop at the last reading (100 m when the feed said early), so the delay is attached to the right moment. A stricter test could only be run on 138 visits. It found no impossible arrival times, but that is too few to confirm or refute the 61.5% early share.

## Statistics used and why

| Method | Question it answers | Result |
|---|---|---|
| **Wilson 95% interval** on each route's late % | How precise is a route's late share, given how few visits it has? | 24 of 143 routes have their whole interval above the 4.1% network rate. Route 924 (49 visits) has a range of 26 to 53%; route 002 (558 visits) has 11.5 to 17.3%. |
| **Two-proportion z-test**, weekend vs weekday | Is the weekend gap real, or could it be luck? | Late: 3.2% vs 4.4%, p = 0.0001 (real but small). Early: 62.7% vs 61.2%, p = 0.053 (no clear difference). |
| **Sensitivity test** (late = 3, 5 or 7 min) with Spearman rank correlation | Does the arbitrary 5-minute cut-off decide which routes look worst? | No: rank agreement 0.92 to 0.99, and 11 of 15 top routes appear under all three definitions. |
| **Outlier check** (extreme delays kept vs set aside) | Does removing delays under -10 min or over +60 min change the story? | No: late 4.1% both ways, early 61.5% vs 61.7%, same top 15 and same 24 reliably late routes. |
| **SQL cross-check** (DuckDB vs pandas) | Are the numbers free of coding mistakes? | Every KPI matches. The check caught one pandas bug, now fixed; see [docs/sql_findings.md](docs/sql_findings.md). |

Why Wilson and not the simple "p ± 1.96 × standard error" range: the simple range breaks down for small samples and shares near 0% (it can even go below zero). Wilson stays inside 0 to 100% and is accurate for routes with only 30 to 50 visits. All four checks are in `analysis.ipynb` (the "how sure are we?" cell) and `build_summary.py`.

## Concepts you can explain

**1. The stop-visit bias fix.** The feed is read about once a minute. A bus sitting at the start of its trip for 10 minutes sends about 10 identical readings, while a moving bus sends one per stop. Counting readings therefore over-weights waiting buses: stops 1 to 3 were 25% of readings but only 5% of real stop visits, and at 19:00 raw readings showed 24% late against 8.6% for stop visits. The fix keeps only the **last reading before the bus reached each stop**, so every bus-stop pair counts exactly once. *Analogy: counting customers by how long they stand in the shop instead of by how many walked in.*

**2. Wilson intervals.** A route late on 19 of 49 visits (38.8%) could easily be 26% or 53% with more data; a route with 558 visits is pinned down to within about 6 points. The Wilson interval is the honest range around a share. A route counts as "reliably late" only if its **whole** range sits above the 4.1% network rate. This stops small routes topping the list by luck.

**3. Pareto (80/20) analysis.** Sort routes by number of late visits and add up a running total. Here 10 of 219 routes (under 5%) produce 53.5% of lateness. Business meaning: fixing a few routes removes most of the problem, so resources can be prioritised.

**4. Sensitivity test.** "Late = more than 5 minutes" is a choice. If a 3- or 7-minute rule gave different worst routes, the finding would depend on that choice. It doesn't: 11 of 15 top routes appear under all three rules and rankings agree at 0.92 to 0.99. The outlier check applies the same idea to the data-cleaning rule.

**5. GTFS static vs GTFS-Realtime.** **GTFS static** is the published timetable: routes, stops, trips and scheduled times, downloaded once as a zip of CSV files. **GTFS-Realtime** is a live feed, updated every few seconds, with each bus's GPS position and predicted delay at its next stop. This project uses the realtime delay as the measure and the static files to name routes and place stops on the map. Only about 38% of stop visits matched the static timetable, so the analysis relies on the feed's own delay rather than recomputing it from the timetable.

## Limits (be honest about these)

- Only 8 days (one weekend) in one season, so weekday/weekend and seasonal claims are tentative.
- The collector saved only the next-stop delay per trip (about 9 trip rows per snapshot): a sample of visits, not every stop of every trip.
- Only about 38% of visits match the downloaded static timetable.
- The delay is the feed's prediction, not a measured arrival. The share of early buses may partly reflect how ETS produces predictions.
- A 6-hour collector outage on Wed 21 Oct (14:09-20:11) leaves a gap.
- Patterns are described, not explained: causes such as traffic, weather or scheduling were not tested.

## Run it yourself

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 build_summary.py          # needs data/clean/stop_visits.csv (not in the repo)
python3 make_charts.py            # optional: rebuild the PNG charts (needs kaleido + Chrome)
streamlit run dashboard/app.py
```

The dashboard only needs the small files in `data/summary/`, so it runs without the raw data.

Data: City of Edmonton Open Data (GTFS static) and the ETS GTFS-Realtime feed.
