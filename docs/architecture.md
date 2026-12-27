# System Architecture & Data Lineage — Zippto Night Owl

## High-Level Data Flow

```mermaid
flowchart LR
    subgraph Raw["Raw Layer (Untouched)"]
        A1["orders.csv<br/>(340,249 rows)"]
        A2["customers / stores / riders<br/>experiment_assignment"]
        A3["cost_sheet.json<br/>cost_rider_by_hour.csv"]
    end

    subgraph Clean["Cleaning Pipeline (src/cleaning/pipeline.py)"]
        B1["City Normalization<br/>13 variants → 4 cities"]
        B2["UTC → IST Conversion<br/>legacy_pos → Asia/Kolkata"]
        B3["Deduplication (order_id)<br/>3,702 dups removed"]
        B4["Test Filter + Refund Link<br/>base_order_id (-R, +6h lag)"]
        B5["Full Store-Night Grid<br/>16 × 56 × ₹2,300 = ₹20.61L"]
    end

    subgraph Store["Canonical Analytical Store"]
        C1["data/processed/*.parquet<br/>+ data_quality_report.json"]
        C2["SQLAlchemy DB<br/>(SQLite local / PostgreSQL opt.)"]
    end

    subgraph Analytics["Single Calculation Layer (src/)"]
        D1["core.py<br/>KPIs, P&L, Break-even"]
        D2["questions.py<br/>Q01–Q12 + SQL"]
        D3["experiments/analysis.py<br/>SRM, ITT, Bootstrap, Novelty"]
        D4["cross_day.py<br/>Unbiased DiD Cohorts"]
        D5["forecasting/demand.py<br/>Holt-Winters vs Naive"]
        D6["ai/{assistant,gemini_client,<br/>fallback_engine}.py"]
    end

    subgraph Delivery["Consumption Layer"]
        E1["Streamlit BI App (10 views)<br/>dashboard/app.py"]
        E2["PDF Reports<br/>cfo_memo.pdf & final_report.pdf"]
        E3["GitHub Actions CI<br/>26 pytest + AppTest"]
    end

    A1 & A2 & A3 --> B1 --> B2 --> B3 --> B4 --> B5
    B5 --> C1 & C2
    C1 & C2 --> D1 & D2 & D3 & D4 & D5 & D6
    D1 & D2 & D3 & D4 & D5 & D6 --> E1 & E2 & E3
```

## Design Principles
1. **Single Source of Truth:** All dashboard views, PDF generators, the Grounded AI Assistant, and automated tests import metrics from `src/analytics/core.py` and companion modules — eliminating KPI drift.
2. **Immutable Raw Layer:** Original files in `data/raw/` and the source zip archive are never mutated.
3. **Guaranteed Store-Night Inclusion:** Night store fixed cost (₹2,300/store-night) is constructed via a complete `night_enabled stores × post-launch dates` cross-join (`LEFT JOIN` + `COALESCE`), so zero-order store-nights are never dropped even on sparser datasets.
4. **PostgreSQL Portability + Zero-Config Cloud Startup:** Analytical SQL queries in `sql/` are PostgreSQL-compatible, while the deployed Streamlit dashboard runs directly on tracked Parquet files without requiring a running PostgreSQL server. `src/database/db.py` auto-initializes SQLite locally when `DATABASE_URL` is unset.
5. **Strict AI Grounding:** `src/ai/assistant.py` orchestrates verified JSON metric retrieval *before* delegating to `src/ai/gemini_client.py` (when `GEMINI_API_KEY` is configured via `src/utils/secrets.py`) and automatically falls back to `src/ai/fallback_engine.py`, refusing out-of-scope fabrication.
6. **Shared Validation & Formatting:** `src/cleaning/validation.py` owns post-cleaning invariants shared by the pipeline and the Data Quality view, and `src/utils/formatting.py` centralizes INR display formatting reused by dashboard components.

## Key Runtime Contracts
| Layer | Location | Guarantee |
|---|---|---|
| Raw data | `data/raw/` | Never modified; fallback source for small dimension CSVs |
| Processed runtime | `data/processed/*.parquet` | Fast cold-start (<2s) on Streamlit Community Cloud |
| SQL queries | `sql/*.sql` | Reconciled against Python via `tests/test_cloud_and_ai.py` |
| Secrets | `os.getenv` → `st.secrets` | Optional `GEMINI_API_KEY`, `GEMINI_MODEL`, `DATABASE_URL` |
| CI gate | `.github/workflows/ci.yml` | Python 3.11 & 3.12: `compileall`, 26 `pytest`, 10-page `AppTest` |
