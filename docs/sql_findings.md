# SQL findings (DuckDB)

The same questions as the Python analysis, answered a second time in SQL. This does two things:

1. **Shows the SQL skills a Business Analyst uses daily:** CTEs (`WITH`), window functions (`RANK`, `LAG`, running `SUM`, rolling `AVG`), `PARTITION BY`, `CASE WHEN`, `HAVING` and `ROLLUP`.
2. **Checks the Python numbers independently.** If two different tools give the same answer, the answer is far less likely to be a coding mistake. This check found one real bug (see "What the cross-check caught" below).

**How to run:** from the project folder, with the virtual environment active:

```bash
python3 sql1.py   # reads data/clean/delays_clean.csv (every raw delay reading)
python3 sql2.py   # reads data/clean/stop_visits.csv (one row per bus per stop: the main analysis table)
```

DuckDB is an in-process SQL database, so it runs straight on CSV files with no server to set up. The data files are not in the repository (they are git-ignored), so the results below are saved here.

Definitions used in every query: **late** = more than 5 minutes (300 s) behind schedule, **early** = more than 1 minute (60 s) ahead, **on time** = everything in between.

---

## Python vs SQL: do they agree?

| Measure | Python (`build_summary.py`) | SQL (`sql2.py`) | Agree? |
|---|---|---|---|
| Stop visits | 28,708 | 28,708 | Yes |
| Late visits | 1,186 | 1,186 | Yes |
| Late / early / on time | 4.1% / 61.5% / 34.4% | 4.1% / 61.5% / 34.4% | Yes |
| Weekday late vs weekend late | 4.4% vs 3.2% | 4.4% vs 3.2% | Yes |
| Top 10 routes by late visits | 052, 002, 915, 700X, 560, 201, 709, 110X, 713, 916 | same 10, same order | Yes |
| Top 10 share of all late visits | 53.5% (after fix; was 54.7%) | 53.5% | Yes, after the fix |
| Daily late share, 19 to 26 Oct | 2.8, 5.6, 3.3, 6.3, 3.6, 4.3, 1.9, 1.6 | same | Yes |

### What the cross-check caught

At first, SQL said the 10 worst routes produce **53.5%** of late visits while Python said **54.7%**.

- **Cause:** 3 routes in the live feed have no name in the static timetable (30 visits, 23 of them late). Python grouped by `route_id` *and* `route_long_name`. pandas `groupby` silently drops rows whose key is blank, so those 23 late visits were missing from the total. SQL `GROUP BY` keeps blank (`NULL`) groups, so its total (1,186) was the correct one.
- **Fix:** `build_summary.py` now fills a missing name with "(name not in static timetable)" before any grouping, and works out the headline share from exact counts (635 / 1,186) instead of adding up rounded percentages.
- **Effect:** only this one number moved (54.7% to 53.5%). The route rankings, the 24 reliably late routes and every other figure are unchanged.

**Lesson:** a second, independent calculation is cheap and catches the quiet bugs that never raise an error.

---

## sql2.py: the main analysis (stop visits)

### Query 1. Which routes cause most of the lateness? (Pareto)

**Business question:** if ETS could fix only a few routes, which ones would remove the most late visits?

**Techniques:** three CTEs in a chain, `CROSS JOIN` to attach the network totals to every row, a running total with `SUM(...) OVER (ORDER BY ... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`, and `RANK()`.

```sql
WITH route_stats AS (
    SELECT route_id, route_long_name,
           COUNT(*) AS visits,
           SUM(CASE WHEN delay_sec > 300 THEN 1 ELSE 0 END) AS late_visits
    FROM v
    GROUP BY route_id, route_long_name
),
totals AS (
    SELECT SUM(late_visits) AS total_late,
           100.0 * SUM(late_visits) / SUM(visits) AS sys_pct_late
    FROM route_stats
),
ranked AS (
    SELECT r.*,
           100.0 * r.late_visits / r.visits AS pct_late,
           100.0 * r.late_visits / t.total_late AS share_of_all_late,
           100.0 * SUM(r.late_visits) OVER (
               ORDER BY r.late_visits DESC, r.route_id
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / t.total_late AS cumulative_share,
           (100.0 * r.late_visits / r.visits) / t.sys_pct_late AS late_index
    FROM route_stats r CROSS JOIN totals t
)
SELECT RANK() OVER (ORDER BY late_visits DESC) AS late_rank,
       route_id, route_long_name, visits, late_visits,
       ROUND(pct_late, 1) AS pct_late,
       ROUND(share_of_all_late, 1) AS share_of_all_late,
       ROUND(cumulative_share, 1) AS cumulative_share,
       ROUND(late_index, 1) AS late_index
FROM ranked
ORDER BY late_visits DESC, route_id
LIMIT 10;
```

| Rank | Route | Name | Visits | Late visits | % late | Share of all late | Running total | Late index |
|---|---|---|---|---|---|---|---|---|
| 1 | 052 | Northgate - West Edmonton Mall | 318 | 92 | 28.9 | 7.8 | 7.8 | 7.0 |
| 2 | 002 | West Edmonton Mall - Stadium - Clareview | 558 | 79 | 14.2 | 6.7 | 14.4 | 3.4 |
| 3 | 915 | West Edmonton Mall - Jasper Place | 363 | 72 | 19.8 | 6.1 | 20.5 | 4.8 |
| 4 | 700X | Century Park - Heritage Valley | 252 | 71 | 28.2 | 6.0 | 26.5 | 6.8 |
| 5 | 560 | Spruce Grove - Downtown Edmonton | 217 | 64 | 29.5 | 5.4 | 31.9 | 7.1 |
| 6 | 201 | Downtown Edmonton Loop | 366 | 60 | 16.4 | 5.1 | 36.9 | 4.0 |
| 7 | 709 | Century Park - Southgate | 523 | 58 | 11.1 | 4.9 | 41.8 | 2.7 |
| 8 | 110X | Eaux Claires - Downtown | 280 | 53 | 18.9 | 4.5 | 46.3 | 4.6 |
| 9 | 713 | Century Park - Twin Brooks | 153 | 45 | 29.4 | 3.8 | 50.1 | 7.1 |
| 10 | 916 | West Edmonton Mall - Lewis Farms | 327 | 41 | 12.5 | 3.5 | 53.5 | 3.0 |

**In plain words:** 10 of 219 routes (under 5%) produce **53.5%** of all late visits. The *late index* compares each route with the network: 052 is late 7 times as often as the average route. Seven of the ten start or end at West Edmonton Mall (052, 002, 915, 916) or Century Park (700X, 709, 713), so those two hubs are a natural place to start.

### Query 2. Worst 3 routes in each part of the day

**Business question:** is a route late all day, or only at certain times? That decides whether the fix is the whole timetable or just peak-hour running times.

**Techniques:** `CASE WHEN` to make time bands, `HAVING COUNT(*) >= 30` to drop small samples, and `RANK() OVER (PARTITION BY band ...)` for a separate ranking inside each band. This is the classic "top N per group" pattern.

```sql
WITH banded AS (
    SELECT route_id, route_long_name, delay_sec,
           CASE WHEN hour BETWEEN 6 AND 8 THEN '1 morning peak (6-9)'
                WHEN hour BETWEEN 9 AND 14 THEN '2 midday (9-15)'
                WHEN hour BETWEEN 15 AND 17 THEN '3 afternoon peak (15-18)'
                WHEN hour BETWEEN 18 AND 23 THEN '4 evening (18-24)'
                ELSE '5 night (0-6)' END AS band
    FROM v
),
stats AS (
    SELECT band, route_id, route_long_name,
           COUNT(*) AS visits,
           ROUND(100.0 * AVG(CASE WHEN delay_sec > 300 THEN 1 ELSE 0 END), 1) AS pct_late
    FROM banded
    GROUP BY band, route_id, route_long_name
    HAVING COUNT(*) >= 30
)
SELECT * FROM (
    SELECT band,
           RANK() OVER (PARTITION BY band ORDER BY pct_late DESC) AS rank_in_band,
           route_id, route_long_name, visits, pct_late
    FROM stats
) t
WHERE rank_in_band <= 3
ORDER BY band, rank_in_band;
```

| Time band | Rank | Route | Name | Visits | % late |
|---|---|---|---|---|---|
| Morning peak (6-9) | 1 | 700X | Century Park - Heritage Valley | 45 | 57.8 |
| | 2 | 201 | Downtown Edmonton Loop | 65 | 26.2 |
| | 3 | 916 | West Edmonton Mall - Lewis Farms | 70 | 17.1 |
| Midday (9-15) | 1 | 052 | Northgate - West Edmonton Mall | 139 | 27.3 |
| | 2 | 926 | Lewis Farms - Stillwater | 40 | 25.0 |
| | 3 | 414 | Bethel - University Of Alberta | 82 | 22.0 |
| Afternoon peak (15-18) | 1 | 560 | Spruce Grove - Downtown Edmonton | 41 | 80.5 |
| | 2 | 110X | Eaux Claires - Downtown | 53 | 52.8 |
| | 3 | 052 | Northgate - West Edmonton Mall | 66 | 34.8 |
| Evening (18-24) | 1 | 713 | Century Park - Twin Brooks | 38 | 55.3 |
| | 2 | 052 | Northgate - West Edmonton Mall | 69 | 37.7 |
| | 3 | 915 | West Edmonton Mall - Jasper Place | 68 | 32.4 |
| Night (0-6) | 1 | 002 | West Edmonton Mall - Stadium - Clareview | 33 | 3.0 |
| | 2 | 004 | Lewis Farms - University - Capilano | 41 | 2.4 |
| | 3 (tie) | 009, 918A, 008 | | 34 to 56 | 0.0 |

**In plain words:** lateness is a time-of-day problem for most routes. Route 560 (Spruce Grove commuter) is late on 80.5% of afternoon-peak visits, and 700X on 57.8% of morning-peak visits. Route 052 shows up in three bands, so it looks like an all-day problem. Caution: these cells have only 33 to 139 visits each, so treat them as leads to investigate, not final rankings. Note how `RANK()` gives three routes a shared 3rd place at night; `ROW_NUMBER()` would have picked one at random.

### Query 3. Daily trend with change from the day before

**Business question:** is punctuality steady, or are some days unusual?

**Techniques:** a CTE for daily totals, then `LAG()` to read the previous row's value.

```sql
WITH daily AS (
    SELECT "date" AS day,
           COUNT(*) AS visits,
           ROUND(100.0 * AVG(CASE WHEN delay_sec BETWEEN -60 AND 300 THEN 1 ELSE 0 END), 1) AS pct_on_time,
           ROUND(100.0 * AVG(CASE WHEN delay_sec < -60 THEN 1 ELSE 0 END), 1) AS pct_early,
           ROUND(100.0 * AVG(CASE WHEN delay_sec > 300 THEN 1 ELSE 0 END), 1) AS pct_late
    FROM v
    GROUP BY "date"
)
SELECT day, visits, pct_on_time, pct_early, pct_late,
       ROUND(pct_on_time - LAG(pct_on_time) OVER (ORDER BY day), 1) AS change_vs_prev_day
FROM daily
ORDER BY day;
```

| Day | Visits | On time % | Early % | Late % | On-time change vs previous day |
|---|---|---|---|---|---|
| Mon 19 Oct | 4,496 | 32.1 | 65.1 | 2.8 | |
| Tue 20 Oct | 4,913 | 35.0 | 59.5 | 5.6 | +2.9 |
| Wed 21 Oct | 3,308 | 37.6 | 59.2 | 3.3 | +2.6 |
| Thu 22 Oct | 4,915 | 34.1 | 59.7 | 6.3 | -3.5 |
| Fri 23 Oct | 5,394 | 33.9 | 62.5 | 3.6 | -0.2 |
| Sat 24 Oct | 2,861 | 36.2 | 59.6 | 4.3 | +2.3 |
| Sun 25 Oct | 2,502 | 31.9 | 66.2 | 1.9 | -4.3 |
| Mon 26 Oct | 319 | 39.5 | 58.9 | 1.6 | +7.6 |

**In plain words:** on-time share stays in a narrow 32 to 38% band each full day. Late share moves more (1.9% to 6.3%), with Tuesday and Thursday the worst. Wednesday has fewer visits because of the 6-hour collection outage, and Monday 26 Oct is only a few early-morning hours, so its +7.6 jump means nothing.

### Query 4. Headline KPIs, overall and weekday vs weekend

**Business question:** the three headline KPIs, with a split by day type, in one query.

**Techniques:** `GROUP BY ROLLUP` adds a grand-total row (shown as `ALL`) on top of the per-group rows, so one query gives both the total and the breakdown.

```sql
WITH flagged AS (
    SELECT CASE WHEN weekday IN ('Saturday', 'Sunday') THEN 'weekend' ELSE 'weekday' END AS day_type,
           CASE WHEN delay_sec > 300 THEN 1 ELSE 0 END AS is_late,
           CASE WHEN delay_sec < -60 THEN 1 ELSE 0 END AS is_early
    FROM v
)
SELECT COALESCE(day_type, 'ALL') AS day_type,
       COUNT(*) AS visits,
       SUM(is_late) AS late_visits,
       ROUND(100.0 * AVG(is_late), 1) AS pct_late,
       ROUND(100.0 * AVG(is_early), 1) AS pct_early,
       ROUND(100.0 * (1 - AVG(is_late) - AVG(is_early)), 1) AS pct_on_time
FROM flagged
GROUP BY ROLLUP (day_type)
ORDER BY day_type NULLS FIRST;
```

| Day type | Visits | Late visits | Late % | Early % | On time % |
|---|---|---|---|---|---|
| ALL | 28,708 | 1,186 | 4.1 | 61.5 | 34.4 |
| Weekday | 23,345 | 1,016 | 4.4 | 61.2 | 34.4 |
| Weekend | 5,363 | 170 | 3.2 | 62.7 | 34.2 |

**In plain words:** these match the Python KPIs exactly. Whether the 1.2-point weekend gap is real (not luck) is a statistics question, answered in the notebook with a two-proportion z-test (p = 0.0001). SQL gives the counts, and the test runs on them.

---

## sql1.py: the raw readings, before the bias fix

`sql1.py` runs on **every raw delay reading** (`delays_clean.csv`, about 67,000 rows), not on stop visits. It is kept because it shows *why* the project switched to stop visits. Please do not quote its percentages as findings.

**Why raw readings mislead:** the feed is polled every ~66 seconds. A bus waiting at its first stops sends the same reading again and again, so it gets counted many times, while a bus moving quickly is counted once per stop. Counting readings over-weights waiting buses.

### Query 3 (sql1). Readings per stop position: the bias in one table

```sql
SELECT CAST(stop_sequence AS INTEGER) AS seq,
       COUNT(*) AS readings,
       ROUND(MEDIAN(delay_sec)) AS median_delay
FROM d
WHERE delay_sec BETWEEN -600 AND 3600
  AND CAST(stop_sequence AS INTEGER) <= 5
GROUP BY seq
ORDER BY seq;
```

| Stop in trip | Readings | Median delay (s) |
|---|---|---|
| 1 | 3,764 | -208 |
| 2 | 11,630 | +109 |
| 3 | 913 | -192 |
| 4 | 379 | -116 |
| 5 | 245 | -120 |

Stop 2 alone has 11,630 readings, 30 times as many as stop 4. Those are buses sitting at the start of a trip, and their delay looks *late* (+109 s), because the feed predicts lateness while the bus waits to leave.

### Query 2 (sql1). Late share by hour, with a 3-hour rolling average

```sql
WITH hourly AS (
    SELECT hour,
           COUNT(*) AS readings,
           100.0 * AVG(CASE WHEN delay_sec > 300 THEN 1 ELSE 0 END) AS pct_late,
           100.0 * AVG(CASE WHEN delay_sec < -60 THEN 1 ELSE 0 END) AS pct_early
    FROM d
    WHERE delay_sec BETWEEN -600 AND 3600
    GROUP BY hour
)
SELECT hour, readings,
       ROUND(pct_late, 1) AS pct_late,
       ROUND(pct_early, 1) AS pct_early,
       ROUND(AVG(pct_late) OVER (ORDER BY hour ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING), 1) AS late_3h_avg
FROM hourly
ORDER BY hour;
```

Selected hours, compared with the stop-visit result:

| Hour | Late %, raw readings (sql1) | Late %, stop visits (main result) |
|---|---|---|
| 08:00 | 10.5 | 6.2 |
| 15:00 | 7.5 | 7.0 |
| 17:00 | 13.7 | 7.2 |
| 19:00 | 24.1 | 8.6 |

The *shape* is the same (lateness builds through the afternoon and peaks at 19:00), but raw readings almost triple the size of the problem at the peak. The 3-hour rolling average (`AVG(...) OVER (ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING)`) smooths out single noisy hours. This is the same window idea as a 7-day moving average on a sales dashboard.

### Query 1 (sql1). Worst routes by raw readings

| Rank | Route | Trips | Readings | % late (readings) |
|---|---|---|---|---|
| 1 | 052 | 188 | 1,424 | 37.2 |
| 2 | 924 | 35 | 65 | 36.9 |
| 3 | 414 | 93 | 3,542 | 32.9 |
| 4 | 700X | 110 | 2,203 | 32.5 |
| 4 | 926 | 67 | 231 | 32.5 |

The same routes appear as in the stop-visit analysis (052, 924, 700X, 713, 560, 002, 915), so the bias changes the *size* of the numbers more than the *order*. Route 414, though, has 3,542 readings from only 93 trips (38 per trip), a sign of buses waiting a long time at one stop. It drops from 3rd (32.9% late) to 9th (15.9%) once each bus-stop pair is counted once. Note also `RANK()` giving 700X and 926 a shared 4th place, with no 5th.

---

## SQL concepts used, in one line each

| Concept | Where | What it does |
|---|---|---|
| CTE (`WITH ... AS`) | every query | Names a step so a long query reads top to bottom like a recipe |
| `CASE WHEN` inside `AVG` | every query | Turns "is it late?" into 1/0, so the average is the late share |
| `HAVING` | sql1 Q1, sql2 Q2 | Filters groups *after* counting (e.g. only routes with 30+ visits) |
| `RANK()` | sql1 Q1, sql2 Q1-2 | Ranks rows; ties share a rank and the next rank is skipped |
| `PARTITION BY` | sql2 Q2 | Restarts the ranking for each group (top N per group) |
| Running `SUM() OVER` | sql2 Q1 | Cumulative total, the basis of a Pareto chart |
| `LAG()` | sql2 Q3 | Reads the previous row, for day-over-day change |
| Rolling `AVG() OVER (ROWS ...)` | sql1 Q2 | Moving average to smooth noise |
| `CROSS JOIN` to a 1-row CTE | sql2 Q1 | Attaches network totals to every route row |
| `GROUP BY ROLLUP` | sql2 Q4 | Adds a grand-total row to a grouped result |
