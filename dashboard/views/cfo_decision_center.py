"""View 10: CFO Decision Center (CFO Memo, 12 Questions Answer Center & AI Judgment)."""

from pathlib import Path
import pandas as pd
import streamlit as st

from src.analytics.core import compute_breakeven_analysis, compute_city_night_vs_day, compute_kpis
from src.analytics.questions import answer_all_12_questions
from src.config import REPORTS_DIR, SQL_DIR
from src.experiments.analysis import analyze_experiment
from dashboard.styles.theme import kpi_card, page_header
from dashboard.components.charts import fmt_inr, fmt_inr_exact


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "CFO Decision Center & Answer Hub",
        "Evidence-based executive recommendation, downloadable PDF reports, complete 12-question SQL answer center, and AI Judgment methodology.",
    )

    tab_memo, tab_q12, tab_ai, tab_dl = st.tabs([
        "📋 CFO Decision Memo",
        "❓ 12 Questions Answer Center",
        "🧠 AI Judgment Report",
        "📥 Download Reports & SQL",
    ])

    sl = data["delivered"][data["delivered"]["since_launch"]]
    sn = data["store_nights"]
    nk = compute_kpis(sl[sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    dk = compute_kpis(sl[~sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    be = compute_breakeven_analysis(sl, sn, data["cost_sheet"])
    c_night = compute_city_night_vs_day(sl, sn)
    c_night = c_night[c_night["hour_band"] == "Night"].sort_values("cm_per_order", ascending=True)
    exp = analyze_experiment(data["delivered"], data["customers"], data["experiment"], sn)
    fin = exp["financial_impact"]
    nov = exp["novelty_regression"]

    with tab_memo:
        st.markdown(
            """
            <div class="warn-box">
                <strong style="font-size:1.05rem;">EXECUTIVE DECISION: RESTRUCTURE — DO NOT CONTINUE AS-IS, DO NOT BLINDLY SHUT DOWN</strong><br/>
                Both the CFO and Growth team are partially right. Night operations lost money overall (−₹6.32 L over 8 weeks),
                <strong>driven by fixed store overhead (₹2,300/store-night) in low-density cities and blanket waived delivery fees</strong> —
                not by broken order-level demand. With targeted restructuring, Bengaluru and Mumbai can reach profitability quickly
                while protecting Zippto's 16.9% night order share.
            </div>
            """,
            unsafe_allow_html=True,
        )

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            kpi_card("8-Week Night Loss", fmt_inr(nk["contribution_margin"]), f"{fmt_inr_exact(nk['cm_per_order'])}/order", tone="neg")
        with m2:
            kpi_card("Pre-Store Var CM", fmt_inr_exact(nk["cm_before_store_per_order"]) + "/ord", f"Control: ₹61.99 | FD: ₹37.26", tone="pos")
        with m3:
            kpi_card("Waived Fee Leakage", fmt_inr(fin["waived_delivery_fees_inr"]), f"Wk 16 lift: ~0% (novelty decay)", tone="neg")
        with m4:
            kpi_card("Night Loss (GUR + HYD)", "83.8%", "₹5.29 L of ₹6.32 L total loss", tone="warn")

        st.markdown("<div class='section-title'>Three Strongest Pieces of Evidence</div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            1. **Fixed store overhead — not demand — creates the loss:** Across {nk['orders']:,} night orders, variable CM *before* store cost is
               **+₹{nk['cm_before_store_per_order']:.2f}/order** (+₹61.99/order when charging the ₹25 fee). However, all 4 cities carry identical
               ₹515,200 fixed store cost (4 stores × 56 nights × ₹2,300). **Bengaluru** (45.0 ord/store-night) loses only **−₹1.77/order**, while
               **Hyderabad** (22.6 ord/SN) loses **−₹52.14/order** and **Gurugram** (23.4 ord/SN) loses **−₹50.65/order** — accounting for **83.8%** of total losses.
            2. **Blanket free delivery destroyed margin and faded to zero lift by Week 16:** While overall night orders/user rose **+14.85%**
               (0.7467 vs 0.6501, p = 1.66e-10), conversion rate did **not** move significantly (21.53% vs 21.18%, p = 0.377) and AOV was flat (+₹0.99, p = 0.707).
               Weekly lift decayed at **{nov['slope_pp_per_week']:+.2f} pp/week** (R² = {nov['r_squared']:.2f}, p = {nov['p_value']:.4f}), collapsing from **+36.6% in Week 9 to −0.03% in Week 16** —
               while costing **₹{fin['waived_delivery_fees_inr']:,.0f}** in waived fees (**₹{fin['incremental_cm_before_store_inr']:+,.0f}** incremental variable CM vs scaled control).
            3. **No measurable daytime habit spillover:** Using the unbiased pre-launch active customer base, Night-Active and non-night customers have
               virtually identical daytime ordering post-launch (~3.78 vs ~3.78 orders/cust). The randomized experiment confirms no daytime lift
               (+0.033 day orders/user, p = 0.275). Night delivery adds volume via night repeat (85.72%), *not* via daytime halo effects.
            """
        )

        st.markdown("<div class='section-title'>Recommended Action Plan (90-Day Roadmap)</div>", unsafe_allow_html=True)
        actions = pd.DataFrame([
            ("P1 · Immediate", "End blanket free night delivery", "Restore ₹25 fee; offer free delivery ONLY above ₹600–₹650 basket value", "+₹3.9–4.5 L / 8 wks"),
            ("P1 · Immediate", "Consolidate night stores in HYD & GUR", "Cut from 4 → 2 hub stores per city (saves 4 × 56 × ₹2,300 = ₹5.15 L / 8 wks)", "+₹5.15 L / 8 wks"),
            ("P2 · Next 30 Days", "Keep 4 stores in BLR & optimize MUM", "BLR is at −₹1.77/ord; consolidating 1 low-density MUM store turns both positive", "+₹1.3–2.0 L / 8 wks"),
            ("P2 · Next 30 Days", "Introduce minimum basket & tier promos", "Replace flat NIGHT15 with 'Free delivery on orders ≥ ₹625' (full break-even threshold)", "Margin uplift"),
            ("P3 · Next 60 Days", "Re-test profitability by hour (00:00–04:00)", "Evaluate closing 02:00–04:00 in tier-2 stores where order count drops 76% vs midnight", "Cost flexibility"),
        ], columns=["Priority", "Action", "Execution Detail", "Est. 8-Week Impact"])
        st.dataframe(actions, width='stretch', hide_index=True)

    with tab_q12:
        st.markdown("<div class='section-title'>All 12 Mandatory Business Questions (Reproducible SQL + Explanations)</div>", unsafe_allow_html=True)
        qs = answer_all_12_questions(data)
        summary_rows = [{"#": f"Q{q['number']:02d}", "Business Question": q["question"], "Verified Answer": q["answer"]} for q in qs]
        st.dataframe(pd.DataFrame(summary_rows), width='stretch', hide_index=True)

        st.markdown("---")
        for q in qs:
            with st.expander(f"**Q{q['number']:02d}.** {q['question']}  →  `{q['answer']}`"):
                st.markdown(f"**Explanation:** {q['explanation']}")
                st.markdown(f"**Interpretation:** {q['interpretation']}")
                st.code(q["sql"], language="sql")

    with tab_ai:
        ai_path = REPORTS_DIR / "ai_judgment.md"
        if ai_path.exists():
            st.markdown(ai_path.read_text(encoding="utf-8"))
        else:
            st.info("`reports/ai_judgment.md` will appear once generated.")

    with tab_dl:
        st.markdown("<div class='section-title'>Download Official Submission Deliverables</div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        cfo_pdf = REPORTS_DIR / "cfo_memo.pdf"
        full_pdf = REPORTS_DIR / "final_analysis_report.pdf"
        with c1:
            if cfo_pdf.exists():
                st.download_button(
                    "📄 Download One-Page CFO Decision Memo (PDF)",
                    data=cfo_pdf.read_bytes(),
                    file_name="zippto_night_owl_cfo_memo.pdf",
                    mime="application/pdf",
                    width='stretch',
                )
        with c2:
            if full_pdf.exists():
                st.download_button(
                    "📘 Download Full Analysis Report (PDF)",
                    data=full_pdf.read_bytes(),
                    file_name="zippto_night_owl_final_report.pdf",
                    mime="application/pdf",
                    width='stretch',
                )

        st.markdown("<div class='section-title'>PostgreSQL-Compatible SQL Repository</div>", unsafe_allow_html=True)
        if SQL_DIR.exists():
            sql_files = sorted(SQL_DIR.glob("*.sql"))
            if sql_files:
                sel_sql = st.selectbox("Inspect SQL File", options=[f.name for f in sql_files])
                if sel_sql:
                    st.code((SQL_DIR / sel_sql).read_text(encoding="utf-8"), language="sql")
            else:
                st.warning("No SQL files found in `sql/`.")
        else:
            st.warning("`sql/` directory is missing from the deployment.")
