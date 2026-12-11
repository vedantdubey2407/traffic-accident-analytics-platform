import plotly.express as px
import streamlit as st

from common import BASE_FROM, SEVERITY_COLORS, filters, q, setup_page

setup_page("Hotspot map")
where, params = filters()

c1, c2 = st.columns([1, 3])
with c1:
    mode = st.radio("Map type", ["Density", "Points"])
    max_pts = st.select_slider("Max points drawn", [10_000, 25_000, 50_000, 100_000], value=50_000)
    cell = st.select_slider("Hotspot cell size (deg)", [0.02, 0.05, 0.1, 0.25], value=0.05)
    min_n = st.number_input("Min collisions per hotspot", 10, 5000, 100, step=10)

pts = q(f"""
    SELECT f.latitude, f.longitude, f.severity_label AS severity
    {BASE_FROM} {where}
    ORDER BY md5(f.collision_index) LIMIT :max_pts""", {**params, "max_pts": max_pts})

with c2:
    center = dict(lat=54.0, lon=-2.5)
    if mode == "Density":
        fn = getattr(px, "density_map", None) or px.density_mapbox
        fig = fn(pts, lat="latitude", lon="longitude", radius=4, zoom=5, center=center, height=650)
    else:
        fn = getattr(px, "scatter_map", None) or px.scatter_mapbox
        fig = fn(pts, lat="latitude", lon="longitude", color="severity", color_discrete_map=SEVERITY_COLORS,
                 zoom=5, center=center, height=650, opacity=0.6)
    if fn.__name__.endswith("mapbox"):
        fig.update_layout(mapbox_style="open-street-map")
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Showing a deterministic sample of {len(pts):,} filtered collisions.")

hot = q(f"""
    SELECT ST_Y(ST_SnapToGrid(f.geom, :cell)) AS lat, ST_X(ST_SnapToGrid(f.geom, :cell)) AS lon,
           count(*) AS collisions, avg(f.is_fatal::int)::float * 100 AS fatal_pct,
           avg(f.is_ksi::int)::float * 100 AS ksi_pct, mode() WITHIN GROUP (ORDER BY l.police_force) AS police_force
    {BASE_FROM} {where}
    GROUP BY ST_SnapToGrid(f.geom, :cell) HAVING count(*) >= :min_n
    ORDER BY collisions DESC LIMIT 25""", {**params, "cell": cell, "min_n": int(min_n)})
st.subheader("Top hotspots (PostGIS grid aggregation)")
st.dataframe(hot.round({"lat": 3, "lon": 3, "fatal_pct": 2, "ksi_pct": 2}), width="stretch", hide_index=True)
