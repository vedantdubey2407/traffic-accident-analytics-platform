"""Shared helpers for the Streamlit pages: DB access, cached queries and global filters."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config  # noqa: E402

SEVERITY_ORDER = ["Fatal", "Serious", "Slight"]
SEVERITY_COLORS = {"Fatal": "#b2182b", "Serious": "#ef8a62", "Slight": "#67a9cf"}

BASE_FROM = """
    FROM mart.fact_collisions f
    JOIN mart.dim_date d               USING (date_key)
    JOIN mart.dim_time t               USING (time_key)
    JOIN mart.dim_weather_condition w  USING (weather_condition_key)
    JOIN mart.dim_light_condition lc   USING (light_condition_key)
    JOIN mart.dim_road r               USING (road_key)
    JOIN mart.dim_location l           USING (location_key)
"""


@st.cache_resource
def engine():
    return create_engine(config.warehouse_url(), pool_pre_ping=True)


@st.cache_data(ttl=3600, show_spinner=False)
def q(sql: str, params: dict | None = None) -> pd.DataFrame:
    with engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


def setup_page(title: str) -> None:
    st.set_page_config(page_title=f"{title} | Accident Severity", layout="wide")
    st.title(title)


def filters() -> tuple[str, dict]:
    """Render the global sidebar filters; return (WHERE clause, params). Values persist across pages."""
    years = q("SELECT DISTINCT year FROM mart.dim_date d JOIN mart.fact_collisions f USING (date_key) ORDER BY 1")["year"].tolist()
    forces = q("SELECT DISTINCT police_force FROM mart.dim_location ORDER BY 1")["police_force"].tolist()
    st.sidebar.header("Filters")
    sel_years = st.sidebar.multiselect("Year", years, default=st.session_state.get("_years", years))
    sel_sev = st.sidebar.multiselect("Severity", SEVERITY_ORDER, default=st.session_state.get("_sev", SEVERITY_ORDER))
    sel_forces = st.sidebar.multiselect("Region (police force)", forces, default=st.session_state.get("_forces", []),
                                        placeholder="All regions")
    st.session_state["_years"], st.session_state["_sev"], st.session_state["_forces"] = sel_years, sel_sev, sel_forces
    where = ["d.year = ANY(:years)", "f.severity_label = ANY(:sev)"]
    params = {"years": [int(y) for y in (sel_years or years)], "sev": sel_sev or SEVERITY_ORDER}
    if sel_forces:
        where.append("l.police_force = ANY(:forces)")
        params["forces"] = sel_forces
    st.sidebar.caption("Rates are computed on the filtered collisions. Filtering severity changes the rates by design.")
    return "WHERE " + " AND ".join(where), params


def rate_frame(group_expr: str, label: str, where: str, params: dict, order: str | None = None) -> pd.DataFrame:
    sql = f"""
        SELECT {group_expr} AS {label}, count(*) AS collisions,
               avg(f.is_fatal::int)::float AS fatal_rate, avg(f.is_ksi::int)::float AS ksi_rate
        {BASE_FROM} {where}
        GROUP BY 1 ORDER BY {order or '1'}"""
    return q(sql, params)


def rate_bar(df: pd.DataFrame, x: str, title: str, min_n: int = 0, horizontal: bool = False):
    d = df[df["collisions"] >= min_n].copy()
    d["fatal %"] = d["fatal_rate"] * 100
    if horizontal:
        fig = px.bar(d, y=x, x="fatal %", orientation="h", hover_data=["collisions"], title=title)
        fig.update_yaxes(categoryorder="total ascending")
    else:
        fig = px.bar(d, x=x, y="fatal %", hover_data=["collisions"], title=title)
    fig.update_traces(marker_color="#3b6ea5")
    fig.update_layout(margin=dict(t=50, b=10), height=380)
    return fig
