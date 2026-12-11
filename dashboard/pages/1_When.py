import plotly.express as px
import streamlit as st

from common import BASE_FROM, filters, q, rate_bar, rate_frame, setup_page

setup_page("When do severe crashes happen?")
where, params = filters()

hm = q(f"""
    SELECT d.iso_weekday, d.weekday_name, t.hour, count(*) AS collisions,
           avg(f.is_fatal::int)::float * 100 AS fatal_pct
    {BASE_FROM} {where} AND t.hour IS NOT NULL
    GROUP BY 1, 2, 3""", params)
metric = st.radio("Heatmap value", ["Fatal rate (%)", "Collisions"], horizontal=True)
col = "fatal_pct" if metric.startswith("Fatal") else "collisions"
pivot = hm.pivot_table(index=["iso_weekday", "weekday_name"], columns="hour", values=col).sort_index()
pivot.index = pivot.index.get_level_values(1)
fig = px.imshow(pivot, aspect="auto", color_continuous_scale="Reds", labels=dict(x="Hour", y="", color=metric),
                title=f"{metric} by weekday and hour")
fig.update_layout(height=380)
st.plotly_chart(fig, width="stretch")

c1, c2 = st.columns(2)
with c1:
    df = rate_frame("t.time_band", "time_band", where, params)
    st.plotly_chart(rate_bar(df, "time_band", "Fatal rate by time band (%)"), width="stretch")
with c2:
    df = rate_frame("t.hour", "hour", where + " AND t.hour IS NOT NULL", params)
    st.plotly_chart(rate_bar(df, "hour", "Fatal rate by hour (%)"), width="stretch")
st.dataframe(rate_frame("t.time_band", "time_band", where, params), width="stretch", hide_index=True)
