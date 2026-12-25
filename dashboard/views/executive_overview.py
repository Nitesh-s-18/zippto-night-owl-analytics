"""View 1: Executive Overview (Landing Experience)."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics.core import compute_kpis, unit_economics_breakdown
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, fmt_inr, fmt_inr_exact, style_fig


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Executive Overview",
        "Zippto Night Owl — Real-time KPIs, Night vs Day Trends, and Profitability Snapshot (Asia/Kolkata IST).",
    )

    sn = data["store_nights"]
    use_full_sn = (
        len(filters["experiment_groups"]) == 2
        and "Night" in filters["hour_bands"]
    )
    k = compute_kpis(
        df_filt,
        store_nights=sn if use_full_sn else None,
        cities=filters["cities"],
        weeks=filters["weeks"],
        use_unallocated_store_cost=use_full_sn,
    )

    # Mandatory KPI Row
    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    with c1:
        kpi_card("Delivered Orders", f"{k['orders']:,}", f"{k['unique_customers']:,} unique buyers")
    with c2:
        kpi_card("Gross GMV", fmt_inr(k["gmv"]), f"Net: {fmt_inr(k['net_gmv'])}")
    with c3:
        kpi_card("AOV (GMV)", fmt_inr_exact(k["aov"]), f"Refund: {k['refund_rate_pct']:.2f}%")
    with c4:
        cm_tone = "pos" if k["contribution_margin"] >= 0 else "neg"
        kpi_card("Contribution Margin", fmt_inr(k["contribution_margin"]), "After store cost", tone=cm_tone)
    with c5:
        cmo_tone = "pos" if k["cm_per_order"] >= 0 else "neg"
        kpi_card("CM / Order", fmt_inr_exact(k["cm_per_order"]), f"Pre-store: {fmt_inr_exact(k['cm_before_store_per_order'])}", tone=cmo_tone)
    with c6:
        kpi_card("Repeat Rate", f"{k['repeat_rate_pct']:.1f}%", f"{k['repeat_customers']:,} repeat buyers")
    with c7:
        ot_tone = "pos" if k["on_time_pct"] >= 80 else "warn"
        kpi_card("On-Time SLA", f"{k['on_time_pct']:.1f}%", f"Avg {k['avg_delivered_minutes']:.1f} min", tone=ot_tone)

    # Context banner (always dynamic from full post-launch night vs day)
    sl = data["delivered"][data["delivered"]["since_launch"]]
    nk = compute_kpis(sl[sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    dk = compute_kpis(sl[~sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    st.markdown(
        f"""
        <div class="warn-box">
            <strong>Executive Takeaway (Full Post-Launch Baseline, Weeks 9–16):</strong>
            Night orders account for <strong>{100*nk['orders']/(nk['orders']+dk['orders']):.1f}%</strong> of volume
            ({nk['orders']:,} orders) but lost <strong>{fmt_inr(abs(nk['contribution_margin']))}</strong>
            (<strong>{fmt_inr_exact(nk['cm_per_order'])}/order</strong>) after allocating all
            {len(sn):,} store-nights ({fmt_inr(nk['night_store_cost'])} fixed store cost), vs.
            <strong>+{fmt_inr_exact(dk['cm_per_order'])}/order</strong> during the day.
            Use the sidebar filters to slice any metric dynamically.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if df_filt.empty:
        st.warning("No orders match the current filter selection. Widen your filters in the sidebar.")
        return

    # Row 1: Orders over time & GMV trends
    col_l, col_r = st.columns(2)
    wk_band = unit_economics_breakdown(
        df_filt,
        group_cols=["week_num", "hour_band"],
        store_nights=sn if use_full_sn else None,
        use_full_store_nights_when_grouped_by=["week_num"] if use_full_sn else None,
    ).sort_values(["week_num", "hour_band"])

    with col_l:
        fig_ord = go.Figure()
        for band, color in [("Day", PALETTE["day"]), ("Night", PALETTE["night"])]:
            sub = wk_band[wk_band["hour_band"] == band]
            if not sub.empty:
                fig_ord.add_trace(
                    go.Bar(x=sub["week_num"], y=sub["orders"], name=band, marker_color=color)
                )
        fig_ord.update_layout(barmode="stack")
        style_fig(fig_ord, "Weekly Delivered Orders (Night vs Day)", height=340, xaxis_title="Week", yaxis_title="Orders")
        st.plotly_chart(fig_ord, use_container_width=True)

    with col_r:
        fig_gmv = go.Figure()
        for band, color in [("Day", PALETTE["day"]), ("Night", PALETTE["night"])]:
            sub = wk_band[wk_band["hour_band"] == band]
            if not sub.empty:
                fig_gmv.add_trace(
                    go.Scatter(
                        x=sub["week_num"],
                        y=sub["gmv"] / 1e5,
                        name=band,
                        mode="lines+markers",
                        line=dict(color=color, width=2.8),
                        marker=dict(size=7),
                    )
                )
        style_fig(fig_gmv, "Weekly Gross GMV Trend (₹ Lakhs)", height=340, xaxis_title="Week", yaxis_title="GMV (₹ Lakhs)")
        st.plotly_chart(fig_gmv, use_container_width=True)

    # Row 2: City CM/order & Hourly CM/order
    col_l2, col_r2 = st.columns(2)
    with col_l2:
        city_ue = unit_economics_breakdown(
            df_filt,
            group_cols=["city", "hour_band"],
            store_nights=sn if use_full_sn else None,
            use_full_store_nights_when_grouped_by=["city"] if use_full_sn else None,
        )
        fig_city = go.Figure()
        for band, color in [("Day", PALETTE["day"]), ("Night", PALETTE["night"])]:
            sub = city_ue[city_ue["hour_band"] == band].sort_values("city")
            if not sub.empty:
                fig_city.add_trace(
                    go.Bar(
                        x=sub["city"],
                        y=sub["cm_per_order"],
                        name=band,
                        marker_color=color,
                        text=[f"₹{v:,.0f}" for v in sub["cm_per_order"]],
                        textposition="outside",
                    )
                )
        fig_city.update_layout(barmode="group")
        fig_city.add_hline(y=0, line_color="#475569", line_width=1)
        style_fig(fig_city, "Contribution Margin / Order by City (₹)", height=340, yaxis_title="CM / Order (₹)")
        st.plotly_chart(fig_city, use_container_width=True)

    with col_r2:
        hr_ue = unit_economics_breakdown(df_filt, group_cols=["hour_ist", "hour_band"]).sort_values("hour_ist")
        colors = [PALETTE["red"] if v < 0 else (PALETTE["night"] if b == "Night" else PALETTE["teal"]) for v, b in zip(hr_ue["cm_per_order"], hr_ue["hour_band"])]
        fig_hr = go.Figure(
            go.Bar(
                x=[f"{int(h):02d}:00" for h in hr_ue["hour_ist"]],
                y=hr_ue["cm_per_order"],
                marker_color=colors,
                name="CM / Order",
                hovertemplate="%{x} IST<br>CM/Order: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_hr.add_hline(y=0, line_color="#475569", line_width=1)
        style_fig(fig_hr, "Hourly Contribution Margin / Order (IST)", height=340, xaxis_title="Hour of Day (IST)", yaxis_title="CM / Order (₹)")
        st.plotly_chart(fig_hr, use_container_width=True)

    # Navigation guide cards
    st.markdown("<div class='section-title'>Filtered Summary Table (City × Hour Band)</div>", unsafe_allow_html=True)
    disp = city_ue[[
        "city", "hour_band", "orders", "gmv", "aov", "net_revenue", "rider_cost",
        "night_store_cost", "contribution_margin", "cm_per_order", "on_time_pct", "refund_rate_pct",
    ]].copy()
    disp.columns = [
        "City", "Band", "Orders", "GMV (₹)", "AOV (₹)", "Net Rev (₹)", "Rider Cost (₹)",
        "Store Cost (₹)", "Total CM (₹)", "CM/Order (₹)", "On-Time %", "Refund %",
    ]
    st.dataframe(
        disp.style.format({
            "Orders": "{:,.0f}",
            "GMV (₹)": "₹{:,.0f}",
            "AOV (₹)": "₹{:,.2f}",
            "Net Rev (₹)": "₹{:,.0f}",
            "Rider Cost (₹)": "₹{:,.0f}",
            "Store Cost (₹)": "₹{:,.0f}",
            "Total CM (₹)": "₹{:,.0f}",
            "CM/Order (₹)": "₹{:,.2f}",
            "On-Time %": "{:.2f}%",
            "Refund %": "{:.2f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )
