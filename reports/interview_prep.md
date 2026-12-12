# Interview prep (numbers from reports/results.json)

**1. Why a star schema instead of querying the raw CSV tables?**

Analysis questions are 'rate of fatal collisions by X'. One fact table at collision grain (513,748 rows) with small dimensions (date, time, weather, light, road, location) makes every KPI a single join + GROUP BY, keeps labels in one place, and lets the dashboard filter fast.

**2. What is the grain of fact_collisions and why?**

One row per collision. Severity is recorded per collision, so fatal and KSI rates are 'collisions with a fatal outcome / all collisions'. Casualties and vehicles have their own facts that share the same dimension keys.

**3. Why snap coordinates to a grid for weather?**

Calling the API per collision would mean 513,801 calls. Weather varies slowly over tens of km, so I snap to 0.5 deg cells and fetch each cell's full hourly history once: 3 cells, cached to disk, then join on (cell, UTC hour). 98.1% of collisions matched.

**4. How does idempotency work in the DAG?**

Raw, staging and mart tables are dropped-and-rebuilt or truncated-and-reloaded each run, downloads and API responses are cached, and the DQ results are keyed by run id. Running the DAG twice gives identical tables.

**5. How is the pass rate calculated?**

Sum of passed checks over all 15 rules divided by the sum of checks: 9,956,845 / 9,956,951 = 99.9989%. Each rule is evaluated on every record of its dataset.

**6. What happens to bad records?**

Any record failing a rule goes to dq.rejected_records and data/rejected/*.csv with the rule and reason, and is excluded from staging and the mart. 53 collisions were isolated for invalid coordinates.

**7. What does the late-night finding actually mean?**

Of collisions between 00:00 and 04:59, 3.48% were fatal vs 1.47% overall (2.37x; n = 24,387). It is about severity given a crash happened, not crash frequency - fewer crashes happen at night, but they are more often fatal (higher speeds, darkness, fatigue, alcohol are plausible explanations; this data alone does not prove which).

**8. Is the difference statistically significant?**

Two-proportion z-test of the group vs all other collisions: late night z = 26.7, p = 1.5e-157; fog/mist z = 5.2, p = 2.1e-07. A chi-square test on the 2x2 table agrees. Significance is not causation.

**9. Why PostGIS?**

Geometry columns with a GiST index allow spatial hotspot aggregation (ST_SnapToGrid) and fast map queries directly in the database, instead of pulling every point into Python.

**10. What would you improve next?**

Use exposure data (traffic volumes) to estimate risk per vehicle-km, add a logistic regression to separate correlated factors (darkness, speed limit, rural roads), and add incremental loads keyed on collision year.
