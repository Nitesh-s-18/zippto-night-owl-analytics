"""Reusable global filter sidebar widget."""

from typing import Dict, List
import pandas as pd
import streamlit as st

from src.config import CANONICAL_CITIES


def render_global_filters(delivered: pd.DataFrame) -> Dict:
    """Render synchronized global filters in the sidebar and return selections."""
    st.sidebar.markdown(
        "<div style='font-size:0.72rem;text-transform:uppercase;letter-spacing:0.08em;"
        "color:#93C5FD;font-weight:700;margin:0.9rem 0 0.35rem 0;'>Global Filters</div>",
        unsafe_allow_html=True,
    )

    period_mode = st.sidebar.radio(
        "Time Window",
        options=["Since Launch (Wks 9–16)", "All 16 Weeks (Wks 1–16)"],
        index=0,
        help="Night delivery launched Monday, Sep 28, 2026 00:00 IST (Week 9).",
    )
    since_launch_only = period_mode.startswith("Since Launch")

    available_weeks = (
        sorted(delivered.loc[delivered["since_launch"], "week_num"].unique().tolist())
        if since_launch_only
        else sorted(delivered["week_num"].unique().tolist())
    )
    week_range = st.sidebar.select_slider(
        "Week Range",
        options=available_weeks,
        value=(available_weeks[0], available_weeks[-1]),
    )
    selected_weeks = list(range(week_range[0], week_range[1] + 1))

    selected_cities = st.sidebar.multiselect(
        "City",
        options=CANONICAL_CITIES,
        default=CANONICAL_CITIES,
    )
    if not selected_cities:
        selected_cities = CANONICAL_CITIES

    selected_bands = st.sidebar.multiselect(
        "Hour Band (IST)",
        options=["Night", "Day"],
        default=["Night", "Day"],
        help="Night = 00:00 to <04:00 IST. Day = 04:00 to 23:59 IST.",
    )
    if not selected_bands:
        selected_bands = ["Night", "Day"]

    selected_groups = st.sidebar.multiselect(
        "Experiment Group",
        options=["free_delivery", "control"],
        default=["free_delivery", "control"],
        format_func=lambda x: "Free Delivery" if x == "free_delivery" else "Control (₹25 night fee)",
    )
    if not selected_groups:
        selected_groups = ["free_delivery", "control"]

    return {
        "since_launch_only": since_launch_only,
        "weeks": selected_weeks,
        "cities": selected_cities,
        "hour_bands": selected_bands,
        "experiment_groups": selected_groups,
    }
