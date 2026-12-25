"""View 8: Bonus Module 2 — Four-Week Night Demand Forecasting (Weeks 17–20)."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.forecasting.demand import run_demand_forecast
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import CITY_COLORS, PALETTE, style_fig


@st.cache_data(show_spinner=False)
def _cached_forecast(_delivered):
    return run_demand_forecast(_delivered)


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Four-Week Night Demand Forecast (Weeks 17–20)",
        "Temporal holdout validation (Train: Weeks 9–14, Test: Weeks 15–16) comparing Trend+DOW OLS, Seasonal Index, and Holt-Winters against a Seasonal Naive baseline.",
    )

    fc = _cached_forecast(data["delivered"])
    tot = fc["total"]
    wk_fc = tot["weekly_forecast"]
    best_row = tot["metrics"].iloc[0]
    base_row = tot["metrics"][tot["metrics"]["model"].str.contains("Baseline")].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("4-Week Forecast Total", f"{wk_fc['forecast_orders'].sum():,.0f}", "Weeks 17–20 night orders")
    with c2:
        kpi_card("Selected Model", tot["best_model"], f"Beats baseline: {'YES' if best_row['rmse'] < base_row['rmse'] else 'TIE/NO'}", tone="pos" if best_row["rmse"] <= base_row["rmse"] else "warn")
    with c3:
        kpi_card("Holdout RMSE (Wks 15–16)", f"{best_row['rmse']:.1f} ord/day", f"Baseline: {base_row['rmse']:.1f}")
    with c4:
        kpi_card("Holdout MAPE", f"{best_row['mape_pct']:.2f}%", f"Trend: {tot['slope_per_week']:+.1f} ord/wk")

    # Daily History + 28-Day Forecast + 95% PI
    hist = tot["daily_history"]
    df_fc = tot["daily_forecast"]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=hist["date"], y=hist["night_orders"], name="Historical Actuals", mode="lines+markers", line=dict(color=PALETTE["navy"], width=2.2), marker=dict(size=4))
    )
    fig.add_trace(
        go.Scatter(x=df_fc["date"], y=df_fc["upper_95"], name="Upper 95% PI", mode="lines", line=dict(width=0), showlegend=False)
    )
    fig.add_trace(
        go.Scatter(
            x=df_fc["date"], y=df_fc["lower_95"], name="95% Prediction Interval", mode="lines",
            line=dict(width=0), fill="tonexty", fillcolor="rgba(37, 99, 235, 0.16)",
        )
    )
    fig.add_trace(
        go.Scatter(x=df_fc["date"], y=df_fc["forecast_orders"], name=f"Forecast ({tot['best_model']})", mode="lines+markers", line=dict(color=PALETTE["blue"], width=2.6), marker=dict(size=4))
    )
    fig.add_trace(
        go.Scatter(x=df_fc["date"], y=df_fc["baseline_naive"], name="Seasonal Naive Baseline", mode="lines", line=dict(color=PALETTE["slate"], dash="dot", width=1.8))
    )
    style_fig(fig, "Daily Night Orders: Actuals (Wks 9–16) & 4-Week Forecast (Wks 17–20)", height=390, yaxis_title="Night Orders / Day")
    st.plotly_chart(fig, use_container_width=True)

    col_l, col_r = st.columns(2)
    with col_l:
        # Holdout model comparison table
        st.markdown("<div class='section-title'>Temporal Holdout Model Evaluation (Weeks 15–16)</div>", unsafe_allow_html=True)
        m_df = tot["metrics"].copy()
        m_df.columns = ["Model", "MAE (ord/day)", "RMSE (ord/day)", "MAPE (%)"]
        st.dataframe(
            m_df.style.format({"MAE (ord/day)": "{:.2f}", "RMSE (ord/day)": "{:.2f}", "MAPE (%)": "{:.2f}%"}),
            use_container_width=True,
            hide_index=True,
        )

        # Weekly summary
        st.markdown("<div class='section-title'>Weekly Total Forecast (Weeks 17–20)</div>", unsafe_allow_html=True)
        ws = wk_fc[["week_num", "forecast_orders", "lower_95", "upper_95", "baseline_naive"]].copy()
        ws.columns = ["Week", "Forecast Orders", "Lower 95% PI", "Upper 95% PI", "Naive Baseline"]
        st.dataframe(
            ws.style.format({
                "Forecast Orders": "{:,.0f}",
                "Lower 95% PI": "{:,.0f}",
                "Upper 95% PI": "{:,.0f}",
                "Naive Baseline": "{:,.0f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

    with col_r:
        dow = fc["dow_profile"]
        fig_dow = go.Figure(
            go.Bar(
                x=dow["day_of_week"],
                y=dow["avg_night_orders"],
                marker_color=PALETTE["teal"],
                text=[f"{v:.0f}" for v in dow["avg_night_orders"]],
                textposition="outside",
            )
        )
        fig_dow.update_yaxes(range=[0, dow["avg_night_orders"].max() * 1.2])
        style_fig(fig_dow, "Day-of-Week Night Demand Profile", height=320, yaxis_title="Avg Night Orders")
        st.plotly_chart(fig_dow, use_container_width=True)

    # City-wise 4-week forecasts
    st.markdown("<div class='section-title'>City-Wise 4-Week Night Demand Projections</div>", unsafe_allow_html=True)
    cw = fc["city_weekly_forecast"]
    fig_cw = go.Figure()
    for city in sorted(cw["series"].unique()):
        sub = cw[cw["series"] == city].sort_values("week_num")
        fig_cw.add_trace(
            go.Bar(x=[f"Week {int(w)}" for w in sub["week_num"]], y=sub["forecast_orders"], name=city, marker_color=CITY_COLORS[city])
        )
    fig_cw.update_layout(barmode="stack")
    style_fig(fig_cw, "Projected Weekly Night Orders by City (Weeks 17–20)", height=340, yaxis_title="Forecast Orders")
    st.plotly_chart(fig_cw, use_container_width=True)

    st.info(f"**Model Assumptions & Limitations:** {fc['caveat']}")
