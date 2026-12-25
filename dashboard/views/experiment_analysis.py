"""View 7: Mandatory Module 4 — Free-Delivery Experiment Analysis."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.experiments.analysis import analyze_experiment
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, fmt_inr, style_fig


@st.cache_data(show_spinner=False)
def _cached_experiment(_delivered, _customers, _experiment, _store_nights):
    return analyze_experiment(_delivered, _customers, _experiment, _store_nights)


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Free-Delivery Experiment Analysis",
        "Randomized controlled trial across 42,000 assigned users (Intent-to-Treat). Evaluates randomization balance, conversion, frequency, AOV, margin impact, and novelty decay.",
    )

    exp = _cached_experiment(data["delivered"], data["customers"], data["experiment"], data["store_nights"])
    bal = exp["balance_checks"]
    fin = exp["financial_impact"]
    nov = exp["novelty_regression"]
    m_map = {m["metric"]: m for m in exp["metrics_table"]}

    # Randomization Balance Gate
    st.markdown("<div class='section-title'>1. Randomization & Sample Balance Verification</div>", unsafe_allow_html=True)
    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        kpi_card("Assigned Users", f"{bal['total_assigned_users']:,}", f"FD: {bal['free_delivery_users']:,} | Ctrl: {bal['control_users']:,}")
    with b2:
        kpi_card("SRM Test (50/50)", "PASS" if bal["srm_pass"] else "FAIL", f"p = {bal['srm_p_value']:.4f}", tone="pos" if bal["srm_pass"] else "neg")
    with b3:
        kpi_card("City Balance", "PASS" if bal["city_pass"] else "FAIL", f"p = {bal['city_p_value']:.4f}", tone="pos" if bal["city_pass"] else "neg")
    with b4:
        kpi_card("Pre-Exp Orders", f"p = {bal['pre_orders_p_value']:.3f}", f"{bal['pre_orders_fd']:.3f} vs {bal['pre_orders_ct']:.3f}", tone="pos" if bal["pre_orders_p_value"] >= 0.05 else "warn")
    with b5:
        kpi_card("Missing / Dup IDs", f"{bal['missing_assignments']} / {bal['duplicate_assignments']}", "100% clean assignment", tone="pos")

    # Core Experiment Metrics
    st.markdown("<div class='section-title'>2. Primary Experiment Outcomes (Intent-to-Treat)</div>", unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4)
    m_conv = m_map["Night Conversion Rate (%)"]
    m_freq = m_map["Night Orders / Assigned User"]
    m_aov = m_map["Night AOV (₹ / Order)"]
    m_cm = m_map["Night CM Before Store / User (₹)"]
    with k1:
        kpi_card("Conversion Lift", f"{m_conv['abs_diff']:+.2f} pp", f"{m_conv['free_delivery']:.2f}% vs {m_conv['control']:.2f}%", tone="pos" if m_conv["abs_diff"] > 0 else "neg")
    with k2:
        kpi_card("Order Freq Lift", f"{m_freq['rel_lift_pct']:+.2f}%", f"{m_freq['free_delivery']:.4f} vs {m_freq['control']:.4f}", tone="pos" if m_freq["rel_lift_pct"] > 0 else "neg")
    with k3:
        kpi_card("AOV Impact", f"₹{m_aov['abs_diff']:+.2f}", f"p = {m_aov['p_value']:.4f}", tone="pos" if m_aov["abs_diff"] > 0 and m_aov["significant"] else "neutral")
    with k4:
        cm_tone = "pos" if m_cm["abs_diff"] > 0 else "neg"
        kpi_card("Var CM / User Impact", f"₹{m_cm['abs_diff']:+.2f}", f"Waived fees: {fmt_inr(fin['waived_delivery_fees_inr'])}", tone=cm_tone)

    mt_df = pd.DataFrame(exp["metrics_table"])[
        ["metric", "level", "free_delivery", "control", "abs_diff", "rel_lift_pct", "ci_95", "test", "p_value", "effect_size", "significant"]
    ]
    mt_df.columns = ["Metric", "Denominator Level", "Free Delivery", "Control", "Diff (T−C)", "Rel Lift %", "95% CI", "Test", "p-value", "Effect Size", "Sig (α=0.05)"]
    st.dataframe(
        mt_df.style.format({
            "Free Delivery": "{:.4f}",
            "Control": "{:.4f}",
            "Diff (T−C)": "{:+.4f}",
            "Rel Lift %": "{:+.2f}%",
            "p-value": "{:.3e}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown(
        f"""
        <div class="{'warn-box' if fin['incremental_cm_before_store_inr'] < 0 else 'success-box'}">
            <strong>Economic Bottom Line of Free Delivery:</strong>
            Waiving the ₹25 night delivery fee cost <strong>₹{fin['waived_delivery_fees_inr']:,.0f}</strong> across {fin['fd_total_night_orders']:,}
            treatment orders. Compared against control (scaled to {bal['free_delivery_users']:,} users),
            the net incremental variable contribution margin (before fixed store cost) is
            <strong>₹{fin['incremental_cm_before_store_inr']:+,.0f}</strong>.
            Daytime spillover check (randomized): <strong>{fin['day_orders_diff']:+.4f}</strong> day orders/user (p = {fin['day_orders_p_value']:.4f}).
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Weekly Novelty Effect & City Heterogeneous Effects
    col_l, col_r = st.columns(2)
    with col_l:
        wl = exp["weekly_lift"]
        fig_n = go.Figure()
        fig_n.add_trace(
            go.Scatter(
                x=wl["week_num"], y=wl["lift_pct"], mode="lines+markers",
                name="Weekly % Lift", line=dict(color=PALETTE["blue"], width=3), marker=dict(size=8),
            )
        )
        # Trend line
        x_vals = wl["week_num"]
        y_trend = nov["intercept"] + nov["slope_pp_per_week"] * x_vals
        fig_n.add_trace(
            go.Scatter(
                x=x_vals, y=y_trend, mode="lines", name=f"Linear Trend ({nov['slope_pp_per_week']:+.2f} pp/wk)",
                line=dict(color=PALETTE["red"], dash="dash", width=2),
            )
        )
        style_fig(fig_n, "Novelty Effect Check: Weekly Night Order Lift (%)", height=350, xaxis_title="Week", yaxis_title="Lift vs Control (%)")
        st.plotly_chart(fig_n, use_container_width=True)
        st.caption(f"**Novelty Test:** {nov['verdict']}")

    with col_r:
        ce = pd.DataFrame(exp["city_effects"])
        fig_ce = go.Figure()
        fig_ce.add_trace(go.Bar(x=ce["city"], y=ce["fd_orders_per_user"], name="Free Delivery", marker_color=PALETTE["blue"]))
        fig_ce.add_trace(go.Bar(x=ce["city"], y=ce["ct_orders_per_user"], name="Control", marker_color=PALETTE["ctrl"]))
        fig_ce.update_layout(barmode="group")
        style_fig(fig_ce, "Night Orders / Assigned User by City", height=350, yaxis_title="Orders / User")
        st.plotly_chart(fig_ce, use_container_width=True)

    st.markdown("<div class='section-title'>3. Experimental Limitations</div>", unsafe_allow_html=True)
    for lim in exp["limitations"]:
        st.markdown(f"- {lim}")
