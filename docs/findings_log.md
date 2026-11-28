# Findings Log (final, 19-26 Oct 2026)

- Stop visits: 28,708 (219 routes seen, 143 ranked with 30+ visits, 286 stops, 8 days).
- Median delay -88 s. Late 4.1%, early 61.5%, on time 34.4%.
- 24 routes reliably late (Wilson lower bound above 4.1%). Worst: 924 (38.8%, only 49 visits), 560 (29.5%), 713 (29.4%), 052 (28.9%), 700X (28.2%).
- Top 10 routes = 53.5% of late visits. 42 visits over 30 minutes late.
- Hour of day: late about 1% before 07:00; peaks 8.6% at 19:00, 7.2% at 17:00, 7.0% at 15:00. Morning blip 6.2% at 08:00.
- Weekend vs weekday: late 3.2% vs 4.4% (p = 0.0001); early 62.7% vs 61.2% (p = 0.053). One Saturday and one Sunday only.
- Threshold sensitivity (3/5/7 min): rank agreement 0.92-0.99; 11 of 15 top routes in all lists.
- Outlier check: keeping 138 outlier visits changes nothing material (late 4.1 / 4.1, early 61.5 / 61.7, top-15 15/15, reliably-late 24/24).
- GPS check of "early": inconclusive. Median bus-to-stop distance at the last reading 159 m (100 m for early visits); strict test possible on 138 visits only, no impossible arrivals found. Earlier prototype matching gave only 228 matches and was discarded as unreliable.
- Observation: for timetable-matched visits, feed arrival minus reading time has a median of only 9.5 s, so predictions are close to the reading moment.
- Correction (28 Nov, SQL cross-check): the top-10 share was first reported as 54.7%. DuckDB (sql2.py) gave 53.5%. Cause: pandas `groupby` on route name silently dropped 3 routes with no name in the static timetable (30 visits, 23 of them late). Fixed in build_summary.py by filling the blank names; the top-10 share is now 635 of 1,186 late visits = 53.5% in both Python and SQL. No other number changed.
