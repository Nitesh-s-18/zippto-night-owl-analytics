# Final Submission Checklist — Zippto Night Owl

- [x] Original raw dataset (`1797833337810-zippto_night_owl_v1.1.zip` and `data/raw/`) preserved untouched.
- [x] Reproducible cleaning pipeline (`src/cleaning/pipeline.py`) generates cleaned Parquet/CSV outputs & `data_quality_report.json`.
- [x] All planted data-quality issues identified, quantified, and fixed: duplicates (3,702), UTC->IST (102,224), city variants (102,359), test orders (917 raw / 900 unique), refunds linked by `base_order_id` (10,005; prevented 4,303 naive Night/Day shifts), cancellations (8,793), null audits, and FK/discount anomalies.
- [x] Strict night definition `00:00 <= IST hour < 04:00` enforced across Python, SQL, and tests.
- [x] Unit economics use exact `cost_sheet.json` and `cost_rider_by_hour.csv` formulas.
- [x] Complete store-night grid (16 stores × 56 nights × ₹2,300 = ₹2,060,800) guarantees zero-order nights are included.
- [x] All 12 business questions answered with SQL queries, explanations, and exact cross-engine reconciliation.
- [x] Free-delivery A/B experiment evaluated (SRM, balance, ITT conversion/freq/AOV/CM, Welch t-test, chi-square, Mann-Whitney U, bootstrap 95% CIs, weekly novelty-decay test).
- [x] Bonus 1: Cross-day customer cohort analysis on unbiased pre-launch active base (correlation vs causation).
- [x] Bonus 2: 4-week night demand forecast (Weeks 17–20) with 14-day temporal holdout vs seasonal naive baseline & 95% PIs.
- [x] Bonus 3: Grounded Ask-the-Data AI Assistant (Gemini API + zero-hallucination deterministic fallback).
- [x] Enterprise 10-view Streamlit dashboard with working global filters (City, Hour Band, Week, Experiment Group).
- [x] One-page CFO Decision Memo PDF (`reports/cfo_memo.pdf`) generated and verified.
- [x] Full Public Analysis Report PDF (`reports/final_analysis_report.pdf`) generated and verified.
- [x] AI Methodology & Judgment report (`reports/ai_judgment.md`) documenting two real, reproducible catches.
- [x] Automated pytest suite (`tests/test_pipeline.py`) — 13/13 passing.
- [x] No API keys or secrets committed; `.env.example` and `.gitignore` configured.
- [ ] **Manual User Step:** Push repository to public GitHub URL and deploy `dashboard/app.py` on Streamlit Community Cloud (no login required for viewers).
