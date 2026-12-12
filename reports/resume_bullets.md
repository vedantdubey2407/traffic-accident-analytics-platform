# Resume bullets (generated from reports/results.json)

- Built an end-to-end analytics platform integrating **2.1M+ UK road-safety records (514K collisions, 937K vehicles, 653K casualties, 2021-2025)** with **Open-Meteo historical weather** (98.1% of collisions matched) to analyze what drives accident severity.
- Designed a **star-schema data mart in PostgreSQL/PostGIS** and orchestrated **multi-stage ETL (ingestion, cleaning, validation, loading) with Apache Airflow** for automated, idempotent, repeatable reporting.
- Enforced **15 data-quality rules** with a validation report and rejected-record logging, achieving a **99.9989% pass rate** and isolating 53 collisions with invalid geo-coordinates before reporting.
- Built a **Streamlit dashboard with severity KPIs and hotspot maps**; found **late-night crashes (00:00-05:00) are 2.4x more likely to be fatal** than average (3.5% vs 1.5%) and **fog/mist crashes 1.9x** (both p < 0.001)

Tech stack: Python, Pandas, SQL, PostgreSQL, PostGIS, Apache Airflow, Streamlit, Plotly, Pytest, Docker, Git

## Old resume vs rebuilt pipeline

| Claim | Old resume | Rebuilt value |
|---|---|---|
| Total records | 2.1M+ | 2,103,887 |
| Collisions | 513K | 513,801 |
| Vehicles | 937K | 937,265 |
| Casualties | 652K | 652,821 |
| DQ pass rate | 99.99% | 99.9989% |
| Overall fatal rate | 1.5% | 1.47% |
| Late-night fatal rate | 3.5% | 3.48% |
| Late-night ratio | 2.4x | 2.37x |
| Fog/mist ratio | 1.9x | 1.92x |
