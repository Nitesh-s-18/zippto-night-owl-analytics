"""View 4: Night vs Day Performance & Delivery SLA Analysis."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics.core import compute_kpis, unit_economics_breakdown
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, fmt_inr_exact, style_fig


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Night vs Day Performance",
        "Operational comparison of 00:00–04:00 IST (15-min SLA promise) vs Daytime 04:00–23:59 IST (10-min SLA promise).",
    )

    sl = data["delivered"][data["delivered"]["since_launch"]]
    sn = data["store_nights"]
    nk = compute_kpis(sl[sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    dk = compute_kpis(sl[~sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Night Order Share", f"{100*nk['orders']/(nk['orders']+dk['orders']):.2f}%", f"{nk['orders']:,} / {nk['orders']+dk['orders']:,} orders")
    with c2:
        kpi_card("AOV Gap (Night − Day)", fmt_inr_exact(nk["aov"] - dk["aov"]), f"Night ₹{nk['aov']:,.0f} vs Day ₹{dk['aov']:,.0f}", tone="neg")
    with c3:
        kpi_card("On-Time SLA (Night vs Day)", f"{nk['on_time_pct']:.1f}% vs {dk['on_time_pct']:.1f}%", "15-min vs 10-min promise!")
    with c4:
        kpi_card("Refund Rate (Night vs Day)", f"{nk['refund_rate_pct']:.2f}% vs {dk['refund_rate_pct']:.2f}%", "Linked to original order ID")

    # Side-by-side comparison table
    st.markdown("<div class='section-title'>Head-to-Head Scorecard (Since Launch, Weeks 9–16)</div>", unsafe_allow_html=True)
    comp = pd.DataFrame([
        ("Delivered Orders", f"{nk['orders']:,}", f"{dk['orders']:,}"),
        ("Unique Customers", f"{nk['unique_customers']:,}", f"{dk['unique_customers']:,}"),
        ("Repeat Rate (≥2 orders)", f"{nk['repeat_rate_pct']:.2f}%", f"{dk['repeat_rate_pct']:.2f}%"),
        ("Gross GMV (₹)", f"₹{nk['gmv']:,.0f}", f"₹{dk['gmv']:,.0f}"),
        ("Net GMV (₹)", f"₹{nk['net_gmv']:,.0f}", f"₹{dk['net_gmv']:,.0f}"),
        ("Average Order Value (₹)", f"₹{nk['aov']:,.2f}", f"₹{dk['aov']:,.2f}"),
        ("Promised Delivery SLA", "15 min", "10 min"),
        ("Avg Actual Delivery Time", f"{nk['avg_delivered_minutes']:.2f} min", f"{dk['avg_delivered_minutes']:.2f} min"),
        ("On-Time Delivery %", f"{nk['on_time_pct']:.2f}%", f"{dk['on_time_pct']:.2f}%"),
        ("Refund Rate (% of GMV)", f"{nk['refund_rate_pct']:.2f}%", f"{dk['refund_rate_pct']:.2f}%"),
        ("Rider Cost / Order (₹)", f"₹{nk['rider_cost']/nk['orders']:.2f}", f"₹{dk['rider_cost']/dk['orders']:.2f}"),
        ("CM Before Store Cost / Ord (₹)", f"₹{nk['cm_before_store_per_order']:.2f}", f"₹{dk['cm_before_store_per_order']:.2f}"),
        ("Full Contribution Margin / Ord (₹)", f"₹{nk['cm_per_order']:.2f}", f"₹{dk['cm_per_order']:.2f}"),
    ], columns=["Metric", "Night (00:00–04:00 IST)", "Day (04:00–23:59 IST)"])
    st.dataframe(comp, use_container_width=True, hide_index=True)

    # Delivery time distribution & Hourly SLA
    col_l, col_r = st.columns(2)
    src = df_filt if not df_filt.empty else sl
    with col_l:
        fig_dt = go.Figure()
        for band, color in [("Day", PALETTE["day"]), ("Night", PALETTE["night"])]:
            sub = src[src["hour_band"] == band]
            if not sub.empty:
                fig_dt.add_trace(
                    go.Histogram(x=sub["delivered_minutes"], name=band, histnorm="percent", opacity=0.68, marker_color=color, xbins=dict(size=1))
                )
        fig_dt.update_layout(barmode="overlay")
        fig_dt.add_vline(x=10, line_dash="dash", line_color=PALETTE["day"], annotation_text="Day 10m")
        fig_dt.add_vline(x=15, line_dash="dash", line_color=PALETTE["night"], annotation_text="Night 15m")
        style_fig(fig_dt, "Delivery Time Distribution (Minutes)", height=360, xaxis_title="Delivered Minutes", yaxis_title="% of Orders")
        st.plotly_chart(fig_dt, use_container_width=True)

    with col_r:
        hr = unit_economics_breakdown(src, group_cols=["hour_ist", "hour_band"]).sort_values("hour_ist")
        fig_sla = go.Figure()
        fig_sla.add_trace(
            go.Scatter(
                x=[f"{int(h):02d}:00" for h in hr["hour_ist"]],
                y=hr["on_time_pct"],
                mode="lines+markers",
                name="On-Time %",
                line=dict(color=PALETTE["teal"], width=2.8),
                marker=dict(size=7),
            )
        )
        fig_sla.add_trace(
            go.Bar(
                x=[f"{int(h):02d}:00" for h in hr["hour_ist"]],
                y=hr["refund_rate_pct"] * 10,
                name="Refund % (×10 scale)",
                marker_color=PALETTE["red"],
                opacity=0.25,
            )
        )
        style_fig(fig_sla, "Hourly On-Time SLA % & Refund Rate (IST)", height=360, yaxis_title="Percentage (%)")
        st.plotly_chart(fig_sla, use_container_width=True)

    # Weekly trend of night share and CM
    wk = unit_economics_breakdown(
        data["delivered"][data["delivered"]["since_launch"]],
        group_cols=["week_num", "hour_band"],
        store_nights=sn,
        use_full_store_nights_when_grouped_by=["week_num"],
    ).sort_values(["week_num", "hour_band"])
    fig_wk = go.Figure()
    for band, color in [("Day", PALETTE["day"]), ("Night", PALETTE["night"])]:
        sub = wk[wk["hour_band"] == band]
        fig_wk.add_trace(
            go.Scatter(x=sub["week_num"], y=sub["cm_per_order"], name=f"{band} CM/Ord", mode="lines+markers", line=dict(color=color, width=3))
        )
    fig_wk.add_hline(y=0, line_color="#475569", line_width=1)
    style_fig(fig_wk, "Weekly Contribution Margin per Order: Night vs Day (₹)", height=340, xaxis_title="Week", yaxis_title="CM / Order (₹)")
    st.plotly_chart(fig_wk, use_container_width=True)
