"""Deterministic grounded fallback responder for the AI Data Assistant.

Answers business questions solely from verified Python/SQL metrics using
word-boundary regex routing ordered from most-specific intent to generic
fallback, and refuses to fabricate numbers for out-of-scope queries.
"""

import re
from typing import Any, Dict


def deterministic_answer(question: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic grounded responder matching intent without fabricating any numbers."""
    q = question.lower().strip()
    nk = ctx["night_kpi"]
    dk = ctx["day_kpi"]
    cn = ctx["city_night"]
    be = ctx["breakeven"]["overall"]
    exp = ctx["experiment"]
    cross = ctx["cross_day"]
    dq = ctx["dq"]

    # Helper lookup for experiment metric rows
    exp_map = {m["metric"]: m for m in exp["metrics"]}
    m_freq = exp_map.get("Night Orders / Assigned User", {})
    m_conv = exp_map.get("Night Conversion Rate (%)", {})
    m_aov = exp_map.get("Night AOV (₹ / Order)", {})
    m_cm = exp_map.get("Night CM Before Store / User (₹)", {})

    def _has(*terms: str) -> bool:
        return any(re.search(r"\b" + re.escape(t) + r"\b", q) for t in terms)

    # Order matters: match specific intents (city, experiment, hour, cross-day,
    # forecast, DQ, CFO) BEFORE generic "profit"/"margin"/"why" fallback checks!
    if _has("city", "cities", "bengaluru", "mumbai", "gurugram", "hyderabad", "bangalore", "bombay", "gurgaon"):
        best_c = cn[0]
        worst_c = cn[-1]
        lines = "\n".join(
            f"- **{c['city']}**: ₹{c['cm_per_order']:,.2f}/order | {c['orders']:,} orders | Total CM ₹{c['contribution_margin']:,.0f} | Store alloc ₹{c['store_cost_per_order']:,.2f}/order"
            for c in cn
        )
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**City-wise Night Profitability (since launch, fully allocated):**\n\n"
                f"Every city carries **₹515,200** in night store cost (4 stores × 56 nights × ₹2,300). "
                f"**{best_c['city']}** has the *least negative* CM/order (**₹{best_c['cm_per_order']:,.2f}**), while "
                f"**{worst_c['city']}** has the *most negative* (**₹{worst_c['cm_per_order']:,.2f}**) due to lower order density per store-night:\n\n{lines}"
            ),
            "metrics": [
                {"label": f"Least Negative ({best_c['city']})", "value": f"₹{best_c['cm_per_order']:,.2f}/ord"},
                {"label": f"Most Negative ({worst_c['city']})", "value": f"₹{worst_c['cm_per_order']:,.2f}/ord"},
                {"label": "Store Cost / City", "value": "₹515,200"},
            ],
            "methodology": "Source: `unit_economics_breakdown(group_cols=['city', 'hour_band'])` with full `store_nights` grid per city.",
        }

    if _has("free delivery", "experiment", "control", "lift", "waive", "waived", "a/b", "ab test", "novelty"):
        fin = exp["financial_impact"]
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Free-Delivery Experiment Impact (42,000 assigned users, ITT):**\n\n"
                f"- **Night Conversion:** {m_conv.get('free_delivery', 0):.2f}% vs {m_conv.get('control', 0):.2f}% (**{m_conv.get('abs_diff', 0):+.2f} pp**, p={m_conv.get('p_value', 0):.2e})\n"
                f"- **Night Orders / Assigned User:** {m_freq.get('free_delivery', 0):.4f} vs {m_freq.get('control', 0):.4f} (**+{m_freq.get('rel_lift_pct', 0):.2f}% lift**, p={m_freq.get('p_value', 0):.2e})\n"
                f"- **Night AOV:** ₹{m_aov.get('free_delivery', 0):,.2f} vs ₹{m_aov.get('control', 0):,.2f} ({m_aov.get('rel_lift_pct', 0):+.2f}%, p={m_aov.get('p_value', 0):.4f})\n"
                f"- **Variable CM / Assigned User (before store cost):** ₹{m_cm.get('free_delivery', 0):,.2f} vs ₹{m_cm.get('control', 0):,.2f} (**₹{m_cm.get('abs_diff', 0):+.2f}**, p={m_cm.get('p_value', 0):.2e})\n"
                f"- **Total waived delivery fees:** ₹{fin['waived_delivery_fees_inr']:,.0f}; incremental variable CM vs scaled control: **₹{fin['incremental_cm_before_store_inr']:+,.0f}**\n"
                f"- **Novelty check (Weeks 9–16):** {exp['novelty']['verdict']}"
            ),
            "metrics": [
                {"label": "Order Frequency Lift", "value": f"+{m_freq.get('rel_lift_pct', 0):.2f}%"},
                {"label": "Waived Fees (FD Group)", "value": f"₹{fin['waived_delivery_fees_inr']:,.0f}"},
                {"label": "Incremental Var CM", "value": f"₹{fin['incremental_cm_before_store_inr']:+,.0f}"},
            ],
            "methodology": "Intent-to-Treat over all 42,000 assigned users in `experiment_assignment.csv`; Chi-square, Welch's t-test, and 1,500-resample bootstrap 95% CIs.",
        }

    if _has("hour", "hours", "slot", "peak", "midnight", "1 am", "2 am", "3 am", "00:00", "01:00", "02:00", "03:00"):
        bh, wh = ctx["best_hour"], ctx["worst_hour"]
        bnh, wnh = ctx["best_night_hour"], ctx["worst_night_hour"]
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Hourly Contribution Margin (00:00–23:59 IST, since launch):**\n\n"
                f"- **Best overall hour:** **{int(bh['hour_ist']):02d}:00–{int(bh['hour_ist'])+1:02d}:00 IST** ({bh['hour_band']}) — **₹{bh['cm_per_order']:,.2f}/order** ({int(bh['orders']):,} orders)\n"
                f"- **Worst overall hour:** **{int(wh['hour_ist']):02d}:00–{int(wh['hour_ist'])+1:02d}:00 IST** ({wh['hour_band']}) — **₹{wh['cm_per_order']:,.2f}/order** ({int(wh['orders']):,} orders)\n"
                f"- **Best *night* hour:** **{int(bnh['hour_ist']):02d}:00–{int(bnh['hour_ist'])+1:02d}:00 IST** — ₹{bnh['cm_per_order']:,.2f}/order ({int(bnh['orders']):,} orders)\n"
                f"- **Worst *night* hour:** **{int(wnh['hour_ist']):02d}:00–{int(wnh['hour_ist'])+1:02d}:00 IST** — ₹{wnh['cm_per_order']:,.2f}/order ({int(wnh['orders']):,} orders)"
            ),
            "metrics": [
                {"label": f"Best Hour ({int(bh['hour_ist']):02d}:00)", "value": f"₹{bh['cm_per_order']:,.2f}/ord"},
                {"label": f"Best Night ({int(bnh['hour_ist']):02d}:00)", "value": f"₹{bnh['cm_per_order']:,.2f}/ord"},
                {"label": f"Worst Night ({int(wnh['hour_ist']):02d}:00)", "value": f"₹{wnh['cm_per_order']:,.2f}/ord"},
            ],
            "methodology": "Source: `compute_hourly_economics()` using IST-converted timestamps and `cost_rider_by_hour.csv`.",
        }

    if _has("daytime", "cross-day", "cross day", "habit", "habits", "spillover", "cohort", "retention", "repeat"):
        summ = {r["cohort"]: r for r in cross["summary"]}
        na, do = summ["Night-Active"], summ["Day-Only"]
        t = cross["tests"]
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Are night customers more active during daytime? (Cohort + DiD analysis):**\n\n"
                f"- **Post-launch daytime orders / customer:** Night-Active **{na['post_day_orders_per_cust']:.2f}** vs Day-Only **{do['post_day_orders_per_cust']:.2f}** "
                f"(diff: **{t['raw_post_day_orders_diff']:+.2f}**, p={t['raw_post_day_p_value']:.2e})\n"
                f"- **Pre-launch baseline (Weeks 1–8) daytime orders / customer:** Night-Active **{na['pre_day_orders_per_cust']:.2f}** vs Day-Only **{do['pre_day_orders_per_cust']:.2f}** "
                f"(diff: **{t['pre_launch_baseline_diff']:+.2f}**, p={t['pre_launch_p_value']:.2e})\n"
                f"- **Difference-in-Differences (change post − pre):** **{t['did_delta_day_orders_diff']:+.3f} orders/customer** (p={t['did_p_value']:.4f})\n\n"
                f"**Important caveat:** Correlation ≠ causation! "
                f"{'Pre-launch baseline difference detected between cohorts.' if cross['selection_bias_detected'] else 'Pre-launch daytime baselines are virtually identical between Night-Active and non-night customers.'} "
                f"{'A small positive DiD shift remains.' if cross['true_spillover_detected'] else 'After using the unbiased pre-launch active base (no conditioning on post_day_orders >= 1), there is NO statistically significant daytime spillover — and NO daytime cannibalization either.'}"
            ),
            "metrics": [
                {"label": "Pre-Launch Diff", "value": f"{t['pre_launch_baseline_diff']:+.2f} ord"},
                {"label": "Post-Launch Diff", "value": f"{t['raw_post_day_orders_diff']:+.2f} ord"},
                {"label": "DiD (Causal Hint)", "value": f"{t['did_delta_day_orders_diff']:+.3f} ord"},
            ],
            "methodology": "Source: `analyze_cross_day_behaviour()` comparing Weeks 1–8 vs Weeks 9–16 daytime orders across Night-Active vs Day-Only cohorts.",
        }

    if _has("cfo", "recommend", "recommendation", "should", "action", "decision", "continue", "shut", "stop"):
        best_c = cn[0]
        worst_c = cn[-1]
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Recommended CFO Decision — RESTRUCTURE (Do Not Scale As-Is; Do Not Blindly Shut Down):**\n\n"
                f"Zippto loses **₹{abs(nk['contribution_margin']):,.0f}** across 8 weeks of night operations (**₹{nk['cm_per_order']:,.2f}/order**), "
                f"so continuing the current model is financially unsustainable. However, **strong volume demand ({nk['orders']:,} orders, {100*nk['orders']/(nk['orders']+dk['orders']):.1f}% share) "
                f"and positive order-level economics before fixed store cost (₹{nk['cm_before_store_per_order']:,.2f}/order)** show a viable path with targeted restructuring:\n\n"
                f"1. **End blanket free delivery at night** — waiving ₹25 destroys **₹{exp['financial_impact']['waived_delivery_fees_inr']:,.0f}** in fees across the test group. Restore ₹25 fee or require a **minimum basket value** above ~₹{be['breakeven_aov_fully_allocated']:.0f}.\n"
                f"2. **Rationalize store footprint & hours** — consolidate from 4 night-enabled stores per city to the highest-density hubs (saving ₹2,300/store-night) and prioritize peak night hours.\n"
                f"3. **Pause or shrink lowest-density city ({worst_c['city']})** — losing ₹{abs(worst_c['cm_per_order']):,.2f}/order vs ₹{abs(best_c['cm_per_order']):,.2f}/order in {best_c['city']}.\n"
                f"4. **Target high-AOV / repeat segments** via conditional waivers (e.g., free delivery only above ₹650–₹750 basket)."
            ),
            "metrics": [
                {"label": "8-Wk Night Loss", "value": f"-₹{abs(nk['contribution_margin']):,.0f}"},
                {"label": "Break-even Orders/SN", "value": f"{be['breakeven_orders_per_store_night']:.1f}"},
                {"label": "Current Orders/SN", "value": f"{be['orders_per_store_night']:.1f}"},
            ],
            "methodology": "Synthesized from Unit Economics, Free-Delivery Experiment, City P&L, and Cross-Day Cohort results.",
        }

    if _has("forecast", "predict", "prediction", "next 4", "future", "week 17", "demand"):
        fc = ctx["forecast"]
        total_4w = sum(r["forecast_orders"] for r in fc["total_weekly_forecast"])
        lines = "\n".join(
            f"- **Week {int(r['week_num'])}:** {r['forecast_orders']:,.0f} orders (95% PI: {r['lower_95']:,.0f} – {r['upper_95']:,.0f})"
            for r in fc["total_weekly_forecast"]
        )
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**4-Week Night Demand Forecast (Weeks 17–20):**\n\n"
                f"Selected model: **{fc['best_model']}** (chosen via 14-day temporal holdout RMSE vs seasonal naive baseline). "
                f"Total projected night orders: **{total_4w:,.0f}**.\n\n{lines}"
            ),
            "metrics": [
                {"label": "4-Wk Total Forecast", "value": f"{total_4w:,.0f}"},
                {"label": "Best Model", "value": fc["best_model"]},
                {"label": "Holdout RMSE", "value": f"{fc['metrics'][0]['rmse']:.1f}"},
            ],
            "methodology": "Temporal holdout: Train Weeks 9–14 (42 days), Test Weeks 15–16 (14 days).",
        }

    if _has("clean", "cleaned", "cleaning", "quality", "data-quality", "duplicate", "duplicates", "utc", "refund", "refunds", "test"):
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Data Quality Summary:**\n\n"
                f"- Raw rows in `orders.csv`: **{dq['raw_total_rows']:,}**\n"
                f"- Duplicate `order_id` rows removed: **{dq['duplicate_rows_removed']:,}**\n"
                f"- UTC rows (`legacy_pos`) converted to IST: **{dq['raw_utc_rows']:,}**\n"
                f"- City spelling corrections: **{dq['city_corrections']:,}**\n"
                f"- QA test orders removed (post-dedup): **{dq['test_rows_removed']:,}**\n"
                f"- Negative refund rows linked to original orders: **{dq['refund_rows']:,}** (preventing **{dq['refund_band_shifted']:,}** Night/Day misattributions!)\n"
                f"- Final clean delivered orders (16 weeks): **{dq['delivered_orders_clean']:,}**"
            ),
            "metrics": [
                {"label": "Delivered (Clean)", "value": f"{dq['delivered_orders_clean']:,}"},
                {"label": "Duplicates Removed", "value": f"{dq['duplicate_rows_removed']:,}"},
                {"label": "UTC Rows Fixed", "value": f"{dq['raw_utc_rows']:,}"},
            ],
            "methodology": "Source: `data/processed/data_quality_report.json` generated deterministically by `src/cleaning/pipeline.py`.",
        }

    # Generic unit economics / profitability loss explanation (checked after specific intents)
    if _has("lose", "losing", "loss", "losses", "unprofitable", "profit", "profitable", "profitability", "margin", "money", "cost", "costs"):
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": (
                f"**Why night orders are losing money (Weeks 9–16, fully allocated):**\n\n"
                f"Night operations lost **₹{abs(nk['contribution_margin']):,.0f}** in total (**₹{nk['cm_per_order']:,.2f} per order** across {nk['orders']:,} orders), "
                f"compared to **+₹{dk['cm_per_order']:,.2f} per order** during the day.\n\n"
                f"Three structural drivers explain the gap:\n"
                f"1. **Higher night rider cost:** ₹{nk['rider_cost']/nk['orders']:,.2f}/order at night (00:00–04:00) vs ₹{dk['rider_cost']/dk['orders']:,.2f}/order daytime.\n"
                f"2. **Lower night basket size (AOV):** ₹{nk['aov']:,.2f} vs ₹{dk['aov']:,.2f} daytime — producing less 22% gross margin per order (₹{nk['gross_margin_goods']/nk['orders']:,.2f} vs ₹{dk['gross_margin_goods']/dk['orders']:,.2f}).\n"
                f"3. **Fixed store-night overhead:** {dq['total_store_nights']} store-nights × ₹2,300 = **₹{nk['night_store_cost']:,.0f}** (**₹{nk['night_store_cost']/nk['orders']:,.2f}/order**). Even *before* fixed store costs, variable Night CM is only **₹{nk['cm_before_store_per_order']:,.2f}/order**.\n"
                f"4. **Waived delivery fees:** Half of users paid ₹0 instead of ₹25, reducing average fee collected to ₹{nk['delivery_fee']/nk['orders']:,.2f}/order."
            ),
            "metrics": [
                {"label": "Night CM / Order", "value": f"₹{nk['cm_per_order']:,.2f}"},
                {"label": "Night CM Before Store / Order", "value": f"₹{nk['cm_before_store_per_order']:,.2f}"},
                {"label": "Fixed Store Cost / Order", "value": f"₹{nk['night_store_cost']/nk['orders']:,.2f}"},
                {"label": "Break-even AOV (Full)", "value": f"₹{be['breakeven_aov_fully_allocated']:,.0f}"},
            ],
            "methodology": "Source: `delivered_orders_clean` + `store_nights` (16 stores × 56 nights × ₹2,300). Formula: 22%×(GMV−Discount)+Delivery Fee−Rider−₹7−Store Allocation.",
        }

    # Fallback: refuse to fabricate for out-of-scope questions!
    return {
        "mode": "Deterministic Grounded Engine",
        "answer": (
            "I only answer questions grounded in Zippto Night Owl's verified dataset and calculation layer — "
            "and I could not map your question to an available metric without risking fabrication.\n\n"
            "Try asking about:\n"
            "- *Why are night orders losing money?*\n"
            "- *Which city is most or least profitable at night?*\n"
            "- *What is the impact of free delivery?*\n"
            "- *Which hour has the highest contribution margin?*\n"
            "- *Are night customers more active during daytime?*\n"
            "- *What is the 4-week night demand forecast?*\n"
            "- *What data-quality issues were cleaned?*\n"
            "- *What should the CFO do?*"
        ),
        "metrics": [],
        "methodology": "Strict anti-hallucination guardrail: no external or fabricated figures permitted.",
    }
