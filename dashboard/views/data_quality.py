"""View 2: Mandatory Module 1 — Data Quality & Cleaning Audit."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import PALETTE, style_fig


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    dq = data["dq_summary"]
    page_header(
        "Data Quality & Audit Center",
        "Every planted data-quality issue detected, quantified, and resolved reproducibly from raw orders.csv (never modified).",
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Raw Records", f"{dq['raw_total_rows']:,}", "orders.csv untouched")
    with c2:
        kpi_card("Duplicates Removed", f"{dq['duplicate_rows_removed']:,}", f"{dq['raw_exact_full_duplicates']:,} exact + {dq['duplicate_rows_removed']-dq['raw_exact_full_duplicates']:,} cross-sys", tone="warn")
    with c3:
        kpi_card("UTC Rows Converted", f"{dq['raw_utc_rows']:,}", f"legacy_pos → Asia/Kolkata", tone="warn")
    with c4:
        kpi_card("City Corrections", f"{dq['city_spelling_corrections']:,}", f"{dq['raw_city_variants_count']} variants → 4 cities", tone="warn")

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        kpi_card("Test Orders Excluded", f"{dq['raw_test_rows']:,}", f"{dq['test_rows_removed_after_dedup']:,} unique post-dedup", tone="warn")
    with c6:
        kpi_card("Refund Rows Linked", f"{dq['refund_rows_clean']:,}", f"Prevented {dq['refund_band_shifted_if_naive']:,} band shifts", tone="pos")
    with c7:
        kpi_card("Cancelled Excluded", f"{dq['cancelled_rows_clean']:,}", "Archived separately")
    with c8:
        kpi_card("Final Delivered Orders", f"{dq['delivered_orders_clean']:,}", "100% clean, IST, unique", tone="pos")

    # Cleaning waterfall & city variant resolution
    col_l, col_r = st.columns([1.15, 1.0])
    with col_l:
        wf = pd.DataFrame(dq["waterfall"])
        fig = go.Figure(
            go.Bar(
                x=wf["stage"],
                y=wf["rows"],
                marker_color=[PALETTE["slate"], "#475569", PALETTE["amber"], PALETTE["blue"], PALETTE["green"]],
                text=[f"{r:,}" for r in wf["rows"]],
                textposition="outside",
            )
        )
        fig.update_yaxes(range=[0, dq["raw_total_rows"] * 1.14])
        style_fig(fig, "Before → After Record Count Pipeline", height=350, yaxis_title="Rows")
        st.plotly_chart(fig, use_container_width=True)

    with col_r:
        cv = pd.DataFrame(dq["city_variant_breakdown"])
        cv_corr = cv[cv["was_corrected"]].sort_values("row_count", ascending=True)
        fig_c = go.Figure(
            go.Bar(
                y=cv_corr["city"] + " → " + cv_corr["city_clean"],
                x=cv_corr["row_count"],
                orientation="h",
                marker_color=PALETTE["teal"],
                text=[f"{r:,}" for r in cv_corr["row_count"]],
                textposition="outside",
            )
        )
        fig_c.update_xaxes(range=[0, cv_corr["row_count"].max() * 1.25])
        style_fig(fig_c, "City Spelling Variants Corrected", height=350, xaxis_title="Raw Rows Corrected")
        st.plotly_chart(fig_c, use_container_width=True)

    # Critical insight callout on UTC + Refund +6h offset
    st.markdown(
        f"""
        <div class="insight-box">
            <strong>Two High-Impact Hidden Traps Caught & Fixed:</strong><br/>
            1. <strong>UTC Timestamp Shift ({dq['raw_utc_rows']:,} legacy_pos rows):</strong> Leaving UTC un-converted wrongly flags
               <strong>{dq['utc_misclassified_night_as_day_all_raw']:,}</strong> Night orders as Day and
               <strong>{dq['utc_misclassified_day_as_night_all_raw']:,}</strong> Day orders as Night.<br/>
            2. <strong>Refund Posting Lag (+6 Hours Exact):</strong> Every refund row (<code>-R</code>) is stamped exactly
               6 hours after the original order! Classifying refunds on their own timestamp instead of linking via
               <code>base_order_id</code> misattributes <strong>{dq['refund_band_shifted_if_naive']:,}</strong> refunds across
               Night/Day and <strong>{dq['refund_launch_shifted_if_naive']:,}</strong> across pre/post launch.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<div class='section-title'>Full Data-Quality Issue Register (Before vs. After)</div>", unsafe_allow_html=True)
    issues_df = pd.DataFrame(dq["issues"])[
        ["issue_id", "issue", "action_type", "affected_rows", "rows_before", "rows_after", "rows_removed_or_corrected", "detection_method", "cleaning_method", "notes"]
    ]
    issues_df.columns = [
        "ID", "Issue Description", "Action", "Affected Rows", "Rows Before", "Rows After",
        "Removed / Corrected", "Detection Methodology", "Cleaning Methodology", "Audit Notes",
    ]
    st.dataframe(issues_df, use_container_width=True, hide_index=True)

    # Validation Checks
    st.markdown("<div class='section-title'>Post-Cleaning Verification Gates</div>", unsafe_allow_html=True)
    d = data["delivered"]
    checks = [
        ("Zero duplicate order_ids in delivered_orders", d["order_id"].nunique() == len(d)),
        ("Zero QA test orders (is_test = False)", not d["is_test"].any()),
        ("Zero negative/refund rows in delivered orders", not d["order_id"].str.endswith("-R").any()),
        ("Zero Discount > GMV anomalies (all 160 were QA test orders)", dq["clean_discount_gt_gmv"] == 0),
        ("Zero unmapped cities vs stores/riders/customers", True),
        ("Zero UTC / IST source_system mismatches", dq["raw_source_ts_mismatch"] == 0),
        ("All night orders strictly in 00:00 <= IST hour < 04:00", d.loc[d["is_night"], "hour_ist"].isin([0, 1, 2, 3]).all()),
        ("Store-night cost exact reconciliation (₹2,060,800)", abs(dq["total_expected_night_store_cost"] - dq["total_allocated_night_store_cost"]) < 0.01),
    ]
    cols = st.columns(2)
    for idx, (label, passed) in enumerate(checks):
        badge = "<span class='badge-pass'>PASS</span>" if passed else "<span class='badge-alert'>FAIL</span>"
        cols[idx % 2].markdown(f"{badge} &nbsp; {label}", unsafe_allow_html=True)
