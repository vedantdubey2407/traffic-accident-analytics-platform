import streamlit as st

from common import filters, rate_bar, rate_frame, setup_page

setup_page("Conditions and severity")
where, params = filters()
min_n = st.slider("Hide groups with fewer collisions than", 0, 5000, 500, step=100)

c1, c2 = st.columns(2)
with c1:
    df = rate_frame("w.weather_condition", "weather", where, params, "fatal_rate DESC")
    st.plotly_chart(rate_bar(df, "weather", "Weather (police-recorded)", min_n, horizontal=True), width="stretch")
    df = rate_frame("r.road_surface", "surface", where, params, "fatal_rate DESC")
    st.plotly_chart(rate_bar(df, "surface", "Road surface", min_n, horizontal=True), width="stretch")
with c2:
    df = rate_frame("r.road_type", "road_type", where, params, "fatal_rate DESC")
    st.plotly_chart(rate_bar(df, "road_type", "Road type", min_n, horizontal=True), width="stretch")
    df = rate_frame("lc.light_condition", "light", where, params, "fatal_rate DESC")
    st.plotly_chart(rate_bar(df, "light", "Light condition", min_n, horizontal=True), width="stretch")

df = rate_frame("coalesce(r.speed_limit::text, 'Unknown')", "speed_limit", where, params)
st.plotly_chart(rate_bar(df, "speed_limit", "Speed limit (mph)", min_n), width="stretch")
