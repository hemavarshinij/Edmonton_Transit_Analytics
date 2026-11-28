# Edmonton Transit Delay Analytics: One-Page Summary

**Business question:** Where and when do Edmonton buses run late, and which routes should operations look at first?

**Data:** Live ETS GTFS-Realtime feed, 19-26 Oct 2026. 2.38 million GPS positions and 87,010 raw delay readings, cleaned to 28,708 unique stop visits (219 routes, 286 stops).

**Method:** Python (pandas, numpy, statsmodels) and SQL (DuckDB: CTEs, window functions, ranking). A stop-visit table counts each bus at each stop once, removing the bias from buses waiting at trip start. Wilson 95% intervals for small samples, a two-proportion z-test, Pareto analysis, sensitivity and outlier checks. Streamlit + Plotly dashboard.

**KPIs:** Late 4.1% | Early 61.5% (feed-reported) | On time 34.4% | 24 routes reliably late | Top 10 routes = 53.5% of late visits.

**Insights**
1. **Lateness is concentrated:** 10 of 219 routes carry 53.5% of late visits; 24 routes are late more often than the network even after allowing for small samples.
2. **It peaks in the afternoon and evening:** 4.7 to 8.6% of stop visits are late between 15:00 and 20:00 (peak 8.6% at 19:00), against about 1% before 07:00.
3. **Weekends are slightly better:** 3.2% vs 4.4% late (p = 0.0001), based on one weekend only.

**Recommendation:** Review schedules and operations for the 24 reliably late routes, starting with the worst 10 (7 of them start or end at West Edmonton Mall or Century Park) and the 15:00-20:00 window. Ask ETS whether the high early share is real early running or a feature of the feed's predictions.

**Robustness:** Conclusions unchanged with outliers kept; route rankings stable across 3, 5 and 7 minute thresholds (rank agreement 0.92 to 0.99). Every KPI reproduced independently in SQL; that cross-check caught and fixed one pandas bug. The "mostly early" share could not be confirmed with GPS (only 138 testable visits) and is reported as feed-based.

**Limits:** 8 days in one season; a sample of next-stop readings; feed predictions, not measured arrivals; a 6-hour collection outage on Wed 21 Oct; patterns are described, not explained.

**Links:** GitHub: https://github.com/hemavarshinij/Edmonton_Transit_Analytics | Dashboard: https://edmonton-transit-analytics.streamlit.app
