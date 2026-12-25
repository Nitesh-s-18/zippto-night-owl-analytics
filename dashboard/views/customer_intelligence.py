"""View 6: Customer Intelligence & Bonus Module 1 — Cross-Day Behaviour."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics.cross_day import analyze_cross_day_behaviour
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, style_fig


@st.cache_data(show_spinner=False)
def _cached_cross_day(_delivered: pd.DataFrame, _customers: pd.DataFrame):
    return analyze_cross_day_behaviour(_delivered, _customers)


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Customer Intelligence & Cross-Day Behaviour",
        "Repeat purchasing patterns and observational cohort comparison (Pre-Launch Weeks 1–8 vs Post-Launch Weeks 9–16) to test selection bias vs spillover.",
    )

    res = _cached_cross_day(data["delivered"], data["customers"])
    summ = res["cohort_summary"].set_index("cohort")
    t = res["tests"]

    # Night repeat rate (Q8)
    night_sl = data["delivered"][data["delivered"]["since_launch"] & data["delivered"]["is_night"]]
    nc = night_sl.groupby("customer_id").size()
    repeat_pct = 100.0 * (nc >= 2).sum() / len(nc)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Night Repeat Rate", f"{repeat_pct:.2f}%", f"{int((nc>=2).sum()):,} / {len(nc):,} night buyers", tone="pos")
    with c2:
        kpi_card("Pre-Launch Diff (Day Ord)", f"{t['pre_launch_baseline_diff']:+.2f}", f"p = {t['pre_launch_p_value']:.2e}", tone="warn" if res["selection_bias_detected"] else "neutral")
    with c3:
        kpi_card("Post-Launch Diff (Day Ord)", f"{t['raw_post_day_orders_diff']:+.2f}", f"p = {t['raw_post_day_p_value']:.2e}")
    with c4:
        did_tone = "pos" if res["true_spillover_detected"] else "neutral"
        kpi_card("DiD (Post − Pre) Lift", f"{t['did_delta_day_orders_diff']:+.3f} ord", f"p = {t['did_p_value']:.4f}", tone=did_tone)

    box_cls = "success-box" if res["true_spillover_detected"] else "warn-box"
    st.markdown(
        f"""
        <div class="{box_cls}">
            <strong>Correlation vs. Causation Verdict:</strong> {res['caveat']}<br/>
            • <strong>Selection Bias Check (Pre-Launch Weeks 1–8):</strong> {t['pre_launch_baseline_diff']:+.3f} day orders/customer (p = {t['pre_launch_p_value']:.4f}) —
              {'pre-launch baseline difference detected.' if res['selection_bias_detected'] else 'virtually identical pre-launch daytime ordering habits.'}<br/>
            • <strong>Difference-in-Differences (DiD, Post − Pre):</strong> {t['did_delta_day_orders_diff']:+.3f} incremental daytime orders/customer (p = {t['did_p_value']:.4f}) —
              {'statistically significant positive shift post-launch.' if res['true_spillover_detected'] else 'NO evidence of daytime spillover (and NO daytime cannibalization either)! Night-active customers place essentially the same daytime orders as non-night customers.'}
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_l, col_r = st.columns(2)
    with col_l:
        wk = res["weekly_trend"]
        fig_wk = go.Figure()
        for cohort, color in [("Night-Active", PALETTE["night"]), ("Day-Only", PALETTE["slate"])]:
            sub = wk[wk["cohort"] == cohort].sort_values("week_num")
            fig_wk.add_trace(
                go.Scatter(
                    x=sub["week_num"],
                    y=sub["day_orders_per_cust"],
                    name=f"{cohort} Cohort",
                    mode="lines+markers",
                    line=dict(color=color, width=2.8),
                )
            )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color=PALETTE["red"], annotation_text="Night Launch (Wk 9)")
        style_fig(fig_wk, "Daytime Orders / Customer by Cohort (Weeks 1–16)", height=360, xaxis_title="Week", yaxis_title="Day Orders / Customer")
        st.plotly_chart(fig_wk, use_container_width=True)

    with col_r:
        fd = res["night_freq_distribution"]
        fig_f = go.Figure(
            go.Bar(
                x=fd["bucket"] + " orders",
                y=fd["customers"],
                marker_color=PALETTE["blue"],
                text=[f"{int(v):,}" for v in fd["customers"]],
                textposition="outside",
            )
        )
        fig_f.update_yaxes(range=[0, fd["customers"].max() * 1.2])
        style_fig(fig_f, "Night Order Frequency Distribution (Since Launch)", height=360, xaxis_title="Night Orders per Customer", yaxis_title="Customers")
        st.plotly_chart(fig_f, use_container_width=True)

    st.markdown("<div class='section-title'>Cohort Comparison Summary (Pre- vs Post-Launch)</div>", unsafe_allow_html=True)
    disp = res["cohort_summary"][[
        "cohort", "customers", "pre_day_orders_per_cust", "post_day_orders_per_cust",
        "delta_day_orders_per_cust", "post_day_aov", "post_day_repeat_rate_pct", "post_night_orders_per_cust",
    ]].copy()
    disp.columns = [
        "Cohort", "Customers", "Pre-Launch Day Ord/Cust", "Post-Launch Day Ord/Cust",
        "Δ Day Ord/Cust", "Post Day AOV (₹)", "Day Repeat %", "Night Ord/Cust",
    ]
    st.dataframe(
        disp.style.format({
            "Customers": "{:,.0f}",
            "Pre-Launch Day Ord/Cust": "{:.3f}",
            "Post-Launch Day Ord/Cust": "{:.3f}",
            "Δ Day Ord/Cust": "{:+.3f}",
            "Post Day AOV (₹)": "₹{:,.2f}",
            "Day Repeat %": "{:.2f}%",
            "Night Ord/Cust": "{:.3f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("<div class='section-title'>City-Level Cross-Day Cohort Delta</div>", unsafe_allow_html=True)
    cc = res["city_cohort"].pivot(index="city", columns="cohort", values="delta_day_orders_per_cust").reset_index()
    fig_cc = go.Figure()
    for cohort, color in [("Night-Active", PALETTE["night"]), ("Day-Only", PALETTE["slate"])]:
        fig_cc.add_trace(go.Bar(x=cc["city"], y=cc[cohort], name=cohort, marker_color=color))
    fig_cc.update_layout(barmode="group")
    style_fig(fig_cc, "Change in Daytime Orders / Customer (Post − Pre) by City", height=320, yaxis_title="Δ Day Orders / Customer")
    st.plotly_chart(fig_cc, use_container_width=True)
