"""Overview page. Run with:  streamlit run dashboard/app.py"""
import plotly.express as px
import streamlit as st

from common import BASE_FROM, SEVERITY_COLORS, SEVERITY_ORDER, filters, q, setup_page

setup_page("Traffic Accident Severity - Overview")
where, params = filters()

kpi = q(f"""
    SELECT count(*) AS collisions, avg(f.is_fatal::int)::float AS fatal_rate,
           avg(f.is_ksi::int)::float AS ksi_rate, coalesce(sum(f.number_of_casualties), 0) AS casualties
    {BASE_FROM} {where}""", params).iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Collisions", f"{int(kpi.collisions):,}")
c2.metric("Fatal %", f"{(kpi.fatal_rate or 0) * 100:.2f}%")
c3.metric("KSI %", f"{(kpi.ksi_rate or 0) * 100:.2f}%", help="Killed or seriously injured")
c4.metric("Casualties", f"{int(kpi.casualties):,}")

left, right = st.columns([2, 1])
with left:
    trend = q(f"""
        SELECT d.month_start, count(*) AS collisions, avg(f.is_fatal::int)::float * 100 AS fatal_pct
        {BASE_FROM} {where} GROUP BY 1 ORDER BY 1""", params)
    fig = px.line(trend, x="month_start", y="collisions", title="Collisions per month")
    fig.update_layout(height=380, margin=dict(t=50, b=10))
    st.plotly_chart(fig, width="stretch")
with right:
    split = q(f"SELECT f.severity_label AS severity, count(*) AS collisions {BASE_FROM} {where} GROUP BY 1", params)
    fig = px.pie(split, names="severity", values="collisions", hole=0.5, title="Severity split",
                 color="severity", color_discrete_map=SEVERITY_COLORS, category_orders={"severity": SEVERITY_ORDER})
    fig.update_layout(height=380, margin=dict(t=50, b=10))
    st.plotly_chart(fig, width="stretch")

fig = px.line(trend, x="month_start", y="fatal_pct", title="Fatal rate per month (%)")
fig.update_traces(line_color="#b2182b")
fig.update_layout(height=300, margin=dict(t=50, b=10))
st.plotly_chart(fig, width="stretch")
st.caption("Source: DfT road safety open data + Open-Meteo. All figures computed live from the PostGIS mart.")
