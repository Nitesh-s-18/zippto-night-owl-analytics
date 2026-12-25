"""View 5: City-Wise Profitability & Store-Night Drilldown."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics.core import compute_city_night_vs_day, unit_economics_breakdown
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import CITY_COLORS, PALETTE, fmt_inr, fmt_inr_exact, style_fig


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "City & Store Performance",
        "All 4 cities carry identical night fixed overhead (4 night-enabled stores × 56 nights × ₹2,300 = ₹515,200/city). Order density drives profitability.",
    )

    sl = data["delivered"][data["delivered"]["since_launch"]]
    sn = data["store_nights"]
    c_nvd = compute_city_night_vs_day(sl, sn)
    c_night = c_nvd[c_nvd["hour_band"] == "Night"].sort_values("cm_per_order", ascending=False)

    cols = st.columns(4)
    for i, (_, row) in enumerate(c_night.iterrows()):
        with cols[i]:
            kpi_card(
                f"{row['city']} (Night)",
                fmt_inr_exact(row["cm_per_order"]) + "/ord",
                f"{int(row['orders']):,} ord | Loss {fmt_inr(row['contribution_margin'])}",
                tone="neg",
            )

    col_l, col_r = st.columns(2)
    with col_l:
        # Net GMV ranked
        gmv_rank = sl.groupby("city", as_index=False)["net_gmv"].sum().sort_values("net_gmv", ascending=True)
        fig_g = go.Figure(
            go.Bar(
                y=gmv_rank["city"],
                x=gmv_rank["net_gmv"] / 1e7,
                orientation="h",
                marker_color=[CITY_COLORS[c] for c in gmv_rank["city"]],
                text=[f"₹{v/1e7:.2f} Cr" for v in gmv_rank["net_gmv"]],
                textposition="outside",
            )
        )
        fig_g.update_xaxes(range=[0, gmv_rank["net_gmv"].max() / 1e7 * 1.25])
        style_fig(fig_g, "Total Net GMV by City (Since Launch, ₹ Cr)", height=340, xaxis_title="Net GMV (₹ Cr)")
        st.plotly_chart(fig_g, use_container_width=True)

    with col_r:
        # Orders per store-night vs store alloc per order
        sn_city = sn.groupby("city", as_index=False).agg(orders=("night_orders", "sum"), store_nights=("store_id", "count"))
        sn_city["orders_per_sn"] = sn_city["orders"] / sn_city["store_nights"]
        sn_city = sn_city.sort_values("orders_per_sn", ascending=False)
        fig_d = go.Figure(
            go.Bar(
                x=sn_city["city"],
                y=sn_city["orders_per_sn"],
                marker_color=[CITY_COLORS[c] for c in sn_city["city"]],
                text=[f"{v:.1f}" for v in sn_city["orders_per_sn"]],
                textposition="outside",
            )
        )
        fig_d.update_yaxes(range=[0, sn_city["orders_per_sn"].max() * 1.25])
        style_fig(fig_d, "Night Order Density (Orders / Store-Night)", height=340, yaxis_title="Orders per Store-Night")
        st.plotly_chart(fig_d, use_container_width=True)

    # Interactive City Drill-Down (weekly CM/order)
    st.markdown("<div class='section-title'>Weekly Night CM/Order Trajectory by City</div>", unsafe_allow_html=True)
    wk_city = unit_economics_breakdown(
        sl[sl["is_night"]],
        group_cols=["week_num", "city"],
        store_nights=sn,
        use_full_store_nights_when_grouped_by=["week_num", "city"],
    ).sort_values(["city", "week_num"])
    fig_wc = go.Figure()
    for city in sorted(wk_city["city"].unique()):
        sub = wk_city[wk_city["city"] == city]
        fig_wc.add_trace(
            go.Scatter(x=sub["week_num"], y=sub["cm_per_order"], name=city, mode="lines+markers", line=dict(color=CITY_COLORS[city], width=2.5))
        )
    fig_wc.add_hline(y=0, line_color="#475569", line_width=1)
    style_fig(fig_wc, "Weekly Night Contribution Margin / Order by City (₹)", height=350, xaxis_title="Week", yaxis_title="CM / Order (₹)")
    st.plotly_chart(fig_wc, use_container_width=True)

    # Store-level drilldown
    st.markdown("<div class='section-title'>Night-Enabled Store Drilldown (16 Stores)</div>", unsafe_allow_html=True)
    store_ue = unit_economics_breakdown(
        sl[sl["is_night"]],
        group_cols=["store_id", "city"],
        store_nights=sn,
        use_full_store_nights_when_grouped_by=["store_id"],
    ).sort_values("cm_per_order", ascending=False)
    sn_store = sn.groupby("store_id", as_index=False).agg(store_nights=("order_date", "count"), zero_nights=("is_zero_order_night", "sum"))
    store_ue = store_ue.merge(sn_store, on="store_id", how="left")
    store_ue["orders_per_sn"] = store_ue["orders"] / store_ue["store_nights"]

    disp = store_ue[[
        "store_id", "city", "orders", "store_nights", "zero_nights", "orders_per_sn", "aov",
        "cm_before_store_per_order", "store_cost_per_order", "cm_per_order", "contribution_margin", "on_time_pct",
    ]]
    disp.columns = [
        "Store ID", "City", "Night Orders", "Store-Nights", "Zero-Ord Nights", "Ord / SN", "AOV (₹)",
        "CM Pre-Store (₹)", "Store Alloc (₹)", "CM/Ord (₹)", "Total CM (₹)", "On-Time %",
    ]
    st.dataframe(
        disp.style.format({
            "Night Orders": "{:,.0f}",
            "Ord / SN": "{:.1f}",
            "AOV (₹)": "₹{:,.2f}",
            "CM Pre-Store (₹)": "₹{:,.2f}",
            "Store Alloc (₹)": "₹{:,.2f}",
            "CM/Ord (₹)": "₹{:,.2f}",
            "Total CM (₹)": "₹{:,.0f}",
            "On-Time %": "{:.1f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )
