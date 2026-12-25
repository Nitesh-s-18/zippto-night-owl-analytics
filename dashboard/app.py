"""Zippto Night Owl — Main Streamlit Enterprise BI Application.

Run with:
    streamlit run dashboard/app.py
"""

import sys
from pathlib import Path

# Ensure project root is on sys.path for Streamlit Cloud & local execution
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
import streamlit as st

load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="Zippto Night Owl | BI & Profitability Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.analytics.core import apply_filters, load_processed_data
from src.cleaning.pipeline import run_cleaning_pipeline
from src.config import PROCESSED_DIR
from dashboard.styles.theme import inject_theme
from dashboard.components.filters import render_global_filters
from dashboard.views import (
    ai_assistant,
    cfo_decision_center,
    city_performance,
    customer_intelligence,
    data_quality,
    demand_forecasting,
    executive_overview,
    experiment_analysis,
    night_vs_day,
    unit_economics,
)

NAV_ITEMS = [
    ("Executive Overview", executive_overview),
    ("Data Quality", data_quality),
    ("Unit Economics", unit_economics),
    ("Night vs Day", night_vs_day),
    ("City Performance", city_performance),
    ("Customer Intelligence", customer_intelligence),
    ("Experiment Analysis", experiment_analysis),
    ("Demand Forecasting", demand_forecasting),
    ("AI Data Assistant", ai_assistant),
    ("CFO Decision Center", cfo_decision_center),
]


@st.cache_data(show_spinner="Loading verified Zippto Night Owl dataset...")
def get_data():
    """Load processed data; auto-run cleaning pipeline on first deploy if parquet files are missing."""
    parquet_file = PROCESSED_DIR / "delivered_orders_clean.parquet"
    if not parquet_file.exists():
        run_cleaning_pipeline(save_outputs=True)
    return load_processed_data(PROCESSED_DIR)


def main():
    inject_theme()

    # Enterprise dark-navy sidebar brand header
    st.sidebar.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">ZIPPTO NIGHT OWL</div>
            <div class="sidebar-brand-sub">BI & Profitability Analytics</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page_name = st.sidebar.radio(
        "Navigation",
        options=[name for name, _ in NAV_ITEMS],
        label_visibility="collapsed",
    )

    data = get_data()
    filters = render_global_filters(data["delivered"])

    df_filt = apply_filters(
        data["delivered"],
        cities=filters["cities"],
        hour_bands=filters["hour_bands"],
        weeks=filters["weeks"],
        experiment_groups=filters["experiment_groups"],
        since_launch_only=filters["since_launch_only"],
    )

    st.sidebar.markdown(
        f"""
        <div style="margin-top:1.1rem;padding:0.65rem 0.75rem;border-radius:8px;
                    background:rgba(30,58,138,0.35);border:1px solid rgba(147,197,253,0.2);font-size:0.74rem;color:#CBD5E1;">
            <div><strong>Active Slice:</strong> {len(df_filt):,} orders</div>
            <div><strong>TZ Basis:</strong> Asia/Kolkata (IST)</div>
            <div><strong>Clean Base:</strong> {data['dq_summary']['delivered_orders_clean']:,} delivered</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    view_map = dict(NAV_ITEMS)
    view_map[page_name].render(data, df_filt, filters)


if __name__ == "__main__":
    main()
