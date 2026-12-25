"""View 3: Mandatory Module 2 — Unit Economics & P&L Waterfall."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics.core import compute_breakeven_analysis, compute_kpis, unit_economics_breakdown
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, fmt_inr, fmt_inr_exact, style_fig


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Unit Economics & Cost Structure",
        "Net Revenue = 22% × (GMV − Discount) + Delivery Fee | CM = Net Revenue − Rider Cost − ₹7 Packaging − Allocated Night Store Cost (₹2,300/store-night).",
    )

    sn = data["store_nights"]
    cs = data["cost_sheet"]
    sl = data["delivered"][data["delivered"]["since_launch"]]

    # Full baseline Night vs Day P&L waterfall
    nk = compute_kpis(sl[sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    dk = compute_kpis(sl[~sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    be = compute_breakeven_analysis(sl, sn, cs)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Night CM Before Store / Ord", fmt_inr_exact(nk["cm_before_store_per_order"]), f"Total: {fmt_inr(nk['cm_before_store'])}", tone="pos" if nk["cm_before_store_per_order"] >= 0 else "neg")
    with c2:
        kpi_card("Night Store Alloc / Ord", fmt_inr_exact(nk["night_store_cost"] / nk["orders"]), f"{len(sn):,} store-nights × ₹2,300", tone="warn")
    with c3:
        kpi_card("Night CM Fully Alloc / Ord", fmt_inr_exact(nk["cm_per_order"]), f"Total Loss: {fmt_inr(nk['contribution_margin'])}", tone="neg")
    with c4:
        kpi_card("Day CM / Order", fmt_inr_exact(dk["cm_per_order"]), f"Total Profit: {fmt_inr(dk['contribution_margin'])}", tone="pos")

    st.markdown(
        f"""
        <div class="insight-box">
            <strong>Order-Level vs. Fully Allocated Economics:</strong>
            Before fixed store overhead, an average night order produces <strong>{fmt_inr_exact(nk['cm_before_store_per_order'])}</strong>
            (net revenue ₹{nk['net_revenue']/nk['orders']:.2f} minus ₹{nk['rider_cost']/nk['orders']:.2f} rider and ₹7.00 packaging).
            Once the <strong>{fmt_inr(nk['night_store_cost'])}</strong> fixed night-store cost (16 night-enabled stores × 56 nights,
            including <strong>{data['dq_summary']['zero_order_store_nights']}</strong> zero-order nights in the full-grid calculation)
            is spread over {nk['orders']:,} night orders (<strong>₹{nk['night_store_cost']/nk['orders']:.2f}/order</strong>),
            fully allocated night CM turns deeply negative at <strong>{fmt_inr_exact(nk['cm_per_order'])}/order</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_l, col_r = st.columns(2)
    with col_l:
        # Per-order Night waterfall
        n_ord = nk["orders"]
        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["relative", "relative", "relative", "relative", "total", "relative", "total"],
                x=["22% Goods<br>Margin", "Delivery<br>Fee", "Rider<br>Cost", "Packaging<br>(₹7)", "CM Pre-<br>Store", "Night Store<br>Alloc", "Full Night<br>CM / Ord"],
                y=[
                    nk["gross_margin_goods"] / n_ord,
                    nk["delivery_fee"] / n_ord,
                    -nk["rider_cost"] / n_ord,
                    -nk["packaging_cost"] / n_ord,
                    0,
                    -nk["night_store_cost"] / n_ord,
                    0,
                ],
                text=[
                    f"+₹{nk['gross_margin_goods']/n_ord:.1f}",
                    f"+₹{nk['delivery_fee']/n_ord:.1f}",
                    f"-₹{nk['rider_cost']/n_ord:.1f}",
                    "-₹7.0",
                    f"₹{nk['cm_before_store_per_order']:.1f}",
                    f"-₹{nk['night_store_cost']/n_ord:.1f}",
                    f"₹{nk['cm_per_order']:.1f}",
                ],
                textposition="outside",
                increasing=dict(marker=dict(color=PALETTE["green"])),
                decreasing=dict(marker=dict(color=PALETTE["red"])),
                totals=dict(marker=dict(color=PALETTE["navy"])),
            )
        )
        style_fig(fig_wf, "Night Order Unit Economics Bridge (₹ / Order)", height=380, yaxis_title="₹ per Order")
        st.plotly_chart(fig_wf, use_container_width=True)

    with col_r:
        # Revenue & Cost Breakdown by Experiment Group (Night Orders)
        exp_ue = unit_economics_breakdown(sl[sl["is_night"]], group_cols=["experiment_group"])
        cats = ["Goods GM (22%)", "Delivery Fee", "Rider Cost", "Packaging", "Store Alloc"]
        fig_grp = go.Figure()
        for grp, color, label in [("control", PALETTE["ctrl"], "Control (₹25 Fee)"), ("free_delivery", PALETTE["blue"], "Free Delivery (₹0)")]:
            row = exp_ue[exp_ue["experiment_group"] == grp].iloc[0]
            fig_grp.add_trace(
                go.Bar(
                    name=label,
                    x=cats,
                    y=[
                        row["gross_margin_goods"] / row["orders"],
                        row["delivery_fee"] / row["orders"],
                        row["rider_cost"] / row["orders"],
                        row["packaging_cost"] / row["orders"],
                        row["store_cost_per_order"],
                    ],
                    marker_color=color,
                )
            )
        fig_grp.update_layout(barmode="group")
        style_fig(fig_grp, "Night Revenue vs Cost Components by Experiment Group (₹/Ord)", height=380, yaxis_title="₹ per Order")
        st.plotly_chart(fig_grp, use_container_width=True)

    # Break-even sensitivity analysis
    st.markdown("<div class='section-title'>Break-Even Analysis & Minimum Basket Thresholds</div>", unsafe_allow_html=True)
    be_o = be["overall"]
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        kpi_card("Current Night AOV", fmt_inr_exact(be_o["avg_gmv"]), f"Break-even (full): ₹{be_o['breakeven_aov_fully_allocated']:,.0f}", tone="warn")
    with b2:
        kpi_card("Current Orders / Store-Night", f"{be_o['orders_per_store_night']:.1f}", f"Break-even: {be_o['breakeven_orders_per_store_night']:.1f} ord/SN", tone="neg")
    with b3:
        fd_be = be["by_experiment_group"]["free_delivery"]["breakeven_aov_fully_allocated"]
        kpi_card("Free-Del Break-Even AOV", f"₹{fd_be:,.0f}", "Includes ₹2,300/SN fixed cost", tone="neg")
    with b4:
        ct_be = be["by_experiment_group"]["control"]["breakeven_aov_fully_allocated"]
        kpi_card("Control Break-Even AOV", f"₹{ct_be:,.0f}", "With ₹25 delivery fee", tone="warn")

    be_city = pd.DataFrame(be["by_city"])[[
        "city", "orders", "store_nights", "orders_per_store_night", "avg_aov",
        "cm_before_store_per_order", "store_cost_per_order", "cm_per_order", "breakeven_aov_full", "breakeven_orders_per_sn",
    ]]
    be_city.columns = [
        "City", "Night Orders", "Store-Nights", "Orders / SN", "Avg AOV (₹)",
        "CM Pre-Store (₹)", "Store Alloc (₹)", "Full CM/Ord (₹)", "BE AOV Full (₹)", "BE Ord / SN",
    ]
    st.dataframe(
        be_city.style.format({
            "Night Orders": "{:,.0f}",
            "Orders / SN": "{:.1f}",
            "Avg AOV (₹)": "₹{:,.2f}",
            "CM Pre-Store (₹)": "₹{:,.2f}",
            "Store Alloc (₹)": "₹{:,.2f}",
            "Full CM/Ord (₹)": "₹{:,.2f}",
            "BE AOV Full (₹)": "₹{:,.0f}",
            "BE Ord / SN": "{:.1f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    # Filtered Hourly Table
    if not df_filt.empty:
        st.markdown("<div class='section-title'>Filtered Hourly Cost & Margin Schedule (IST)</div>", unsafe_allow_html=True)
        hr = unit_economics_breakdown(df_filt, group_cols=["hour_ist", "hour_band"]).sort_values("hour_ist")
        hr_fig = go.Figure()
        hr_fig.add_trace(go.Bar(x=[f"{int(h):02d}:00" for h in hr["hour_ist"]], y=hr["net_revenue_per_order"], name="Net Rev / Ord", marker_color=PALETTE["teal"]))
        hr_fig.add_trace(go.Bar(x=[f"{int(h):02d}:00" for h in hr["hour_ist"]], y=-(hr["rider_cost_per_order"] + hr["packaging_cost_per_order"] + hr["store_cost_per_order"]), name="Total Cost / Ord", marker_color=PALETTE["red"]))
        hr_fig.add_trace(go.Scatter(x=[f"{int(h):02d}:00" for h in hr["hour_ist"]], y=hr["cm_per_order"], name="CM / Ord", mode="lines+markers", line=dict(color=PALETTE["navy"], width=2.5)))
        hr_fig.update_layout(barmode="relative")
        style_fig(hr_fig, "Filtered Net Revenue vs Total Cost per Order by Hour (IST)", height=360, yaxis_title="₹ / Order")
        st.plotly_chart(hr_fig, use_container_width=True)
