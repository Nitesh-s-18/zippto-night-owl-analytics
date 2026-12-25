# 20-Minute Technical Walkthrough Guide — Zippto Night Owl

A structured presenter script for the India AI Open Round 2 technical evaluation, linking every talking point to exact code, SQL, and verified results.

---

## Minutes 0–2 · Business Problem & Executive Verdict
- **Setup:** Zippto launched midnight–4 AM IST delivery across 4 cities (16 of 28 stores) in Week 9 (Sep 28, 2026) and randomly waived the ₹25 night fee for half of 42,000 assigned users.
- **Tension:** CFO argues night operations lose money; Growth argues night operations build customer habits and daytime purchasing.
- **Bottom line:** **RESTRUCTURE.** Both sides have half the truth:
  - Night lost **₹6.32 L (−₹21.52/order)** fully allocated over 8 weeks.
  - Yet **variable CM before fixed store cost is positive (+₹48.71/order; +₹61.99 in Control)**.
  - **83.8%** of losses come from Hyderabad (−₹52.14/ord) and Gurugram (−₹50.65/ord), where identical ₹5.15 L fixed store costs sit on half the order density of Bengaluru (−₹1.77/ord).
- *Show:* **Executive Overview** view & [cfo_memo.pdf](../reports/cfo_memo.pdf).

## Minutes 2–6 · Data Engineering & Hidden Data-Quality Traps
- *Code:* `src/cleaning/pipeline.py` and `sql/cleaning.sql`.
- Walk through the cleaning waterfall (`340,249` raw → `316,981` clean delivered):
  1. **3,702 duplicates** (`order_id`, preferring `app` over `legacy_pos`; **0 mismatches** after IST + city normalization). Note transparency: removing test orders first leaves 3,685 non-test dups.
  2. **102,224 UTC timestamps** (`source_system = 'legacy_pos'`, trailing `Z`) converted to `Asia/Kolkata` without double-shifting `app` rows.
  3. **102,359 city corrections** (13 variants → 4 canonical cities, 0 mismatches vs dimension tables).
  4. **917 raw / 900 unique QA test orders** (`C_TEST_QA`, GMV = ₹1, explaining all 160 raw `discount > gmv` anomalies).
  5. **The +6h Refund Timestamp Trap (standout catch):** Every one of 10,005 refund rows (`-R`) is stamped **exactly +6 hours** after the original order. Naive classification on refund posting timestamps misattributes **4,303 refunds** across Night/Day and **33** across pre/post launch!
- *Show:* **Data Quality** view + post-cleaning verification gates.

## Minutes 6–9 · Unit Economics & Complete Store-Night Allocation
- *Code:* `src/analytics/core.py` and `sql/unit_economics.sql`.
- Exact `cost_sheet.json` formula: `Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`; `CM = Net Revenue − Rider Cost − ₹7 − Store Allocation`.
- Emphasize why we build a **complete `stores × dates` cross-join** (`16 × 56 × ₹2,300 = ₹2,060,800`) even though all 896 store-nights happen to have ≥1 order — proven by synthetic unit test `test_zero_order_store_nights_included_in_kpi`.
- Break-even levers: current **32.7 ord/SN** vs **47.2 ord/SN** required overall (**37.1** with ₹25 fee, **61.7** with free delivery); or basket ≥ **₹573** overall (**₹512** Control, **₹625** Free Delivery).
- *Show:* **Unit Economics** waterfall bridge & **City Performance** store drilldown.

## Minutes 9–12 · All 12 Business Questions & SQL Reconciliation
- *Code:* `src/analytics/questions.py`, `sql/business_questions.sql`, and `tests/test_cloud_and_ai.py`.
- Show how `tests/test_cloud_and_ai.py` reconciles Python metrics against live SQL queries inside SQLAlchemy for Q1–Q9 and Q12.
- *Show:* **CFO Decision Center → 12 Questions Answer Center** tab.

## Minutes 12–15 · Free-Delivery Experiment & Novelty Decay
- *Code:* `src/experiments/analysis.py` and `sql/experiment_analysis.sql`.
- Randomization gates: SRM **p = 0.339**, City **p = 0.492**, Pre-exp orders **p = 0.826**, Pre-exp GMV **p = 0.534** *(tenure differs by 2.95 days, p = 0.0088 — great example of statistical vs. practical significance at N = 42,000!)*.
- Intent-to-Treat outcomes:
  - Orders/assigned user: **0.7467 vs 0.6501 (+14.85%, p = 1.66×10⁻¹⁰, bootstrap 95% CI [+0.0672, +0.1263])**.
  - Conversion: **21.53% vs 21.18% (+0.35 pp, p = 0.377, NOT significant)**.
  - AOV: **₹475.54 vs ₹474.54 (+₹0.99, p = 0.707, NOT significant)**.
  - Variable CM/user: **₹27.82 vs ₹40.30 (−₹12.48, −31.0%, p = 5.5×10⁻⁴⁸)**.
- **Killer finding — Novelty Decay:** Linear trend **−4.26 pp/week** (R² = 0.81, p = 0.0022). Weekly lift collapsed from **+36.6% (Week 9)** to **−0.03% (Week 16)** — while waiving **₹3,93,850** in fees!
- *Show:* **Experiment Analysis** view.

## Minutes 15–17 · Bonus Modules (Cross-Day, Forecasting, Grounded AI)
1. **Cross-Day Cohorts (`src/analytics/cross_day.py`):** Unbiased pre-launch active base shows **3.781 vs 3.783** daytime orders/cust (p = 0.952; DiD = −0.042, p = 0.221). Neither halo spillover nor cannibalization.
2. **4-Week Demand Forecast (`src/forecasting/demand.py`):** 14-day temporal holdout (`Wks 15–16`). `Holt-Winters Damped` beats seasonal naive baseline (**RMSE 20.27 vs 27.33**, **MAPE 3.12%**), projecting ~3,536–3,544 orders/week.
3. **Grounded AI Assistant (`src/ai/assistant.py`):** Pre-retrieves verified JSON metrics before any LLM call; safely checks `os.getenv` and `st.secrets`; deterministic fallback refuses out-of-scope questions.

## Minutes 17–19 · AI Judgment & Self-Correction Story
- *Doc:* `reports/ai_judgment.md`.
- Walk through the **real conditioning bias bug** caught during development: the initial AI-generated cross-day script excluded post-launch zeroes from `Day-Only` while keeping **1,228 night-only customers** inside `Night-Active`, producing a false **−0.53 day-order drop (p = 6×10⁻⁴⁷)**! Catching the contradiction against the randomized experiment's daytime check led to switching to the unbiased pre-launch active base (**−0.0024, p = 0.952**).

## Minutes 19–20 · Engineering Rigor & Live Q&A
- Modular separation, zero hardcoded KPIs, `.github/workflows/ci.yml` running Python 3.11 & 3.12 checks, **26 automated pytest tests**, and headless Streamlit `AppTest` across all 10 views + global filters.
- Highlight honest limitations: 8-week post-launch window (no annual seasonality), potential SLA distance impact when consolidating HYD/GUR stores, and mild rider-capacity interference under user-level randomization.
