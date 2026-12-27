# Zippto Night Owl — AI-Powered Business Intelligence & Profitability Analytics

![CI](https://github.com/Nitesh-s-18/zippto-night-owl-analytics/actions/workflows/ci.yml/badge.svg)
[![Live Dashboard](https://img.shields.io/badge/Streamlit-Live_Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://zippto-night-owl-analytics-47jx6tt2xfj2q2efsrphps.streamlit.app/)

**India AI Open Round 2 — Data Analyst (Gen AI) Submission**

**Live Dashboard:** [zippto-night-owl-analytics-47jx6tt2xfj2q2efsrphps.streamlit.app](https://zippto-night-owl-analytics-47jx6tt2xfj2q2efsrphps.streamlit.app/)

An end-to-end, reproducible analytics, experimentation, forecasting, and decision-support platform evaluating Zippto's midnight-to-4 AM IST grocery delivery rollout across 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad) and its 8-week free-delivery A/B experiment on 42,000 assigned users.

---

## Executive Headline Findings (Verified from Cleaned Data)

| Metric | Night (00:00–04:00 IST) | Day (04:00–23:59 IST) |
|---|---|---|
| Delivered Orders (Since Launch, Wks 9–16) | **29,343** (16.89% share) | **144,383** (83.11% share) |
| Average Order Value (GMV) | **₹475.08** | **₹575.30** |
| On-Time Delivery % | **80.31%** (15-min SLA) | **66.58%** (10-min SLA) |
| Refund Rate (% of GMV, order-linked) | **2.72%** | **1.81%** |
| Contribution Margin Before Store Cost / Ord | **+₹48.71** (Control: +₹61.99) | **+₹97.17** |
| Fully Allocated Contribution Margin / Ord | **−₹21.52** (−₹6.32 L total) | **+₹97.17** (+₹1.40 Cr total) |
| Night Repeat Rate (≥2 orders) | **85.72%** (7,687 / 8,968) | — |

**Executive Verdict — RESTRUCTURE (Do Not Scale As-Is; Do Not Blindly Shut Down):**
- **83.8% of night losses** (−₹5.29 L of −₹6.32 L) originate in **Hyderabad (−₹52.14/ord)** and **Gurugram (−₹50.65/ord)** due to identical fixed store overhead (₹2,300/store-night) spread over lower order density. **Bengaluru** nearly breaks even at **−₹1.77/order**.
- **Free-delivery experiment (Q12):** Overall night orders/user rose **+14.85%** (0.7467 vs 0.6501, p = 1.66e-10), but conversion (p = 0.377) and AOV (p = 0.707) were flat. **Weekly lift decayed at −4.26 pp/week (R² = 0.81, p = 0.0022), collapsing from +36.6% in Week 9 to −0.03% in Week 16** while waiving **₹3,93,850** in fees.
- **Cross-day behaviour:** On the unbiased pre-launch active base, Night-Active and Day-Only users show virtually identical daytime ordering (**3.781 vs 3.783**, p = 0.952; DiD = −0.042, p = 0.221). Neither halo spillover nor cannibalization is observed.

---

## Features Implemented

### Mandatory Modules
1. **Data Quality & Reproducible Cleaning (`src/cleaning/pipeline.py`):** Detects and resolves duplicates (3,702), UTC→IST conversion (102,224 `legacy_pos` rows), 13 city variants → 4 canonical cities (102,359 corrections), QA test orders (917 raw / 900 unique), exact +6h lagged refunds (10,005 linked via `base_order_id`, preventing 4,303 Night/Day misattributions), cancellations (8,793), null audit, and FK/discount validation.
2. **Unit Economics (`src/analytics/core.py`, `sql/unit_economics.sql`):** Exact `cost_sheet.json` formula with complete `stores × dates` store-night grid (`16 × 56 × ₹2,300 = ₹2,060,800`), including zero-order store-nights by design, plus break-even AOV and orders/store-night.
3. **12 Business Questions Answer Center (`src/analytics/questions.py`, `sql/business_questions.sql`):** Every answer matched live across Python and SQL.
4. **Free-Delivery Experiment Analysis (`src/experiments/analysis.py`):** SRM chi-square, city/tenure/pre-experiment balance, ITT conversion/frequency/AOV/CM, Welch t-tests, Mann-Whitney U, 1,500-resample bootstrap 95% CIs, and novelty-decay regression.
5. **Interactive 10-View Enterprise Dashboard (`dashboard/app.py`):** Dark navy sidebar, clean light workspace, Plotly visuals, and synchronized global filters (Time Window, Week Range, City, Hour Band, Experiment Group).
6. **One-Page CFO Decision Memo PDF (`reports/cfo_memo.pdf`)** & **Full Analysis Report PDF (`reports/final_analysis_report.pdf`)**.
7. **AI Methodology & Judgment Report (`reports/ai_judgment.md`):** Documents two real, reproducible analytical traps caught during development (conditioning bias in cross-day cohorts and +6h refund timestamp lag).

### Bonus Modules
- **Bonus 1 — Cross-Day Behaviour (`src/analytics/cross_day.py`):** Pre- vs post-launch cohort comparison & Difference-in-Differences avoiding post-outcome conditioning bias.
- **Bonus 2 — 4-Week Night Demand Forecast (`src/forecasting/demand.py`):** Temporal holdout validation (Train Wks 9–14, Test Wks 15–16) comparing Holt-Winters Damped, 28-Day Seasonal Index, and Trend+DOW OLS against a Seasonal Naive baseline (city-wise + total, 95% PIs).
- **Bonus 3 — Ask the Data Grounded AI Assistant (`src/ai/assistant.py`):** Gemini API grounded in verified JSON metrics with automatic deterministic fallback (zero fabricated numbers, no API key required for visitors).

---

## Project Structure

```text
├── data/
│   ├── raw/                     # Untouched original dataset extracted from v1.1 zip
│   └── processed/               # Reproducible cleaned parquet files & DQ report JSON
├── src/
│   ├── config.py                # Paths, launch timestamp, city map, cost loader
│   ├── ingestion/loader.py      # Explicit-dtype raw loaders
│   ├── cleaning/
│   │   ├── pipeline.py          # Deterministic cleaning & DQ audit generator
│   │   └── validation.py        # Post-cleaning invariants & shared UI gates
│   ├── database/db.py           # SQLAlchemy DB builder (SQLite / PostgreSQL)
│   ├── analytics/
│   │   ├── core.py              # Single source of truth (KPIs, P&L, break-even)
│   │   ├── questions.py         # Q01–Q12 answers & SQL mapping
│   │   └── cross_day.py         # Unbiased cross-day cohort & DiD analysis
│   ├── experiments/analysis.py  # Statistical A/B testing & novelty check
│   ├── forecasting/demand.py    # 4-week demand forecast & holdout validation
│   ├── ai/
│   │   ├── assistant.py         # Context assembly & LLM/fallback orchestrator
│   │   ├── gemini_client.py     # Isolated optional Gemini API client
│   │   └── fallback_engine.py   # Deterministic grounded responder
│   ├── utils/
│   │   ├── secrets.py           # Centralized env / st.secrets lookup
│   │   └── formatting.py        # Shared INR formatting helpers
│   └── reports/generate_pdfs.py # ReportLab + Matplotlib PDF generator
├── dashboard/
│   ├── app.py                   # Streamlit entry point (10 enterprise views)
│   ├── styles/theme.py          # Custom enterprise CSS
│   ├── components/              # Global filters & Plotly styling helpers
│   └── views/                   # Modular page renderers (avoids Streamlit auto-pages conflict)
├── sql/                         # PostgreSQL-compatible SQL (schema, cleaning, UE, exp, Q1–12)
├── notebooks/                   # Reproducible exploratory analysis notebook
├── reports/                     # cfo_memo.pdf, final_analysis_report.pdf, ai_judgment.md
├── scripts/run_all.py           # One-command full pipeline runner
├── tests/test_pipeline.py       # 13 core pipeline & SQL reconciliation tests
├── tests/test_cloud_and_ai.py   # 13 SQL, fresh-cloud, cohort & AI routing tests
├── docs/
│   ├── architecture.md          # Mermaid data-lineage diagram & runtime contracts
│   └── technical_walkthrough.md # Timed 20-minute evaluation script
├── .github/workflows/ci.yml     # Automated CI (Python 3.11 & 3.12, pytest + AppTest)
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── .streamlit/config.toml
```

---

## Documentation & Evaluation Guides
- [System Architecture & Data Lineage](docs/architecture.md)
- [20-Minute Technical Walkthrough Script](docs/technical_walkthrough.md)
- [AI Methodology & Judgment Report](reports/ai_judgment.md)
- [One-Page CFO Decision Memo (PDF)](reports/cfo_memo.pdf)
- [Full Analysis Report (PDF)](reports/final_analysis_report.pdf)

---

## Quick Start

```bash
# 1. Install runtime (and optional dev/test) dependencies
pip install -r requirements.txt -r requirements-dev.txt

# 2. Run the end-to-end data pipeline, DB build, and analytics printout
python -m scripts.run_all

# 3. Regenerate both PDF reports
python -m src.reports.generate_pdfs

# 4. Run automated validation tests (26 tests)
python -m pytest -v

# 5. Launch the interactive dashboard
streamlit run dashboard/app.py
```

## Optional Environment Variables
Copy `.env.example` to `.env` and add `GEMINI_API_KEY` if you want LLM synthesis in the **AI Data Assistant**. Without a key, the built-in **Deterministic Grounded Engine** serves exact, verified answers automatically.

## Deploying to Streamlit Community Cloud

| Setting | Value |
|---|---|
| Platform | Streamlit Community Cloud ([share.streamlit.io](https://share.streamlit.io)) |
| Live URL | [https://zippto-night-owl-analytics-47jx6tt2xfj2q2efsrphps.streamlit.app/](https://zippto-night-owl-analytics-47jx6tt2xfj2q2efsrphps.streamlit.app/) |
| Repository | `Nitesh-s-18/zippto-night-owl-analytics` |
| Branch | `main` |
| Main file path | `dashboard/app.py` |
| Python version | `3.11` or `3.12` (recommended; compatible with 3.11–3.13) |

**Steps:**
1. Open [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app** → **Yup, I have an app**.
3. Select repository `Nitesh-s-18/zippto-night-owl-analytics`, branch `main`, and main file path `dashboard/app.py`.
4. *(Optional)* Under **Advanced settings → Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   GEMINI_MODEL = "gemini-2.0-flash"
   ```
   *(If omitted, the dashboard runs completely normally using the built-in Deterministic Grounded Engine — no API key or database server is required!)*
5. Click **Deploy!** — the app opens publicly without requiring visitors to log in.

---

## Key Limitations
- The post-launch window spans 8 weeks (56 days); multi-quarter retention, annual seasonality, and festival effects cannot be inferred.
- Store-level consolidation in Hyderabad/Gurugram could increase rider travel distance and impact the 15-minute night SLA (monitor closely post-change).
- User-level randomization across shared stores can introduce mild rider-capacity spillovers during peak slots.
