# AI Methodology & Judgment Report — Zippto Night Owl

## 1. Where AI Assisted Development & Analysis
AI tooling accelerated software engineering scaffolding and analytical iteration across the project:
- **Pipeline & SQL scaffolding:** Drafting modular Python (`pandas`, `SQLAlchemy`, `SciPy`, `statsmodels`) and PostgreSQL-compatible SQL queries for schema creation, deduplication, UTC-to-IST conversion, unit economics, and all 12 business questions.
- **Dashboard engineering:** Rapidly building the multi-view Streamlit + Plotly enterprise interface with custom CSS, synchronized global filters, and downloadable reports.
- **Statistical test design:** Implementing Chi-square, Welch's t-test, Mann-Whitney U, 1,500-resample bootstrap confidence intervals, linear novelty-decay regression, and temporal holdout forecasting comparisons.
- **Documentation & reporting:** Structuring the CFO memo, full PDF report generator, and grounded AI assistant prompt/guardrail layer.

## 2. How AI-Generated Code and Results Were Validated
Every analytical claim passed three independent validation gates before inclusion:
1. **Cross-engine SQL vs. Python reconciliation:** Automated assertions in `tests/test_pipeline.py` and `tests/test_cloud_and_ai.py` verify that Python calculations match raw SQL queries executed against the SQLAlchemy database (`delivered_orders`, `refunds`, `store_nights`, `experiment_assignment`) across Q1–Q9 and Q12.
2. **Domain-invariant & regression unit tests (26 automated tests):** Verified UTC/IST boundary conversion (`18:30Z` -> `00:00 IST` next day, no double-shift on `app` timestamps), strict `00:00 <= hour < 04:00` night window, zero duplicates/test orders in delivered data, negative refund linkage, contribution margin formula accuracy, synthetic **zero-order store-night** inclusion, fresh-cloud loading without gitignored CSVs, unbiased cross-day cohorts, and grounded AI assistant intent routing & out-of-scope refusal.
3. **Manual sanity auditing on edge cases:** Inspecting raw row slices, timestamp deltas, cross-table foreign keys, and cohort definitions whenever a statistical output looked suspiciously extreme.

## 3. Real AI Mistakes Caught and Corrected During Development
Rather than inventing a hypothetical error, below are **two genuine, reproducible analytical mistakes** generated during this project's own development — both caught through skeptical output inspection and fixed in the final codebase:

### Mistake A (Primary): Conditioning Bias in the Cross-Day Cohort Comparison
- **What the first AI-generated draft did:** In the initial version of `src/analytics/cross_day.py`, the script defined `Day-Only` customers as users with `post_night_orders == 0 AND post_day_orders >= 1`, while defining `Night-Active` customers as users with `post_night_orders >= 1` (regardless of whether they ordered during the day).
- **The misleading result it produced:** It reported that Night-Active customers placed **3.44** daytime orders post-launch vs. **3.97** for Day-Only customers (**−0.53 orders/customer, p = 5.98 × 10⁻⁴⁷**), and a Difference-in-Differences drop of **−0.25 orders/customer (p = 2.49 × 10⁻¹⁵)** — falsely suggesting that night delivery *cannibalized* daytime shopping!
- **How it was caught:** The massive `t = −14.44` drop contradicted the randomized experiment's daytime spillover check (`+0.0326` day orders/user, `p = 0.2752`). Inspecting the cohort construction immediately revealed **1,228 night-only customers with `post_day_orders == 0`** sitting inside `Night-Active`, whereas zeroes had been excluded from `Day-Only` — classic post-outcome conditioning bias.
- **How it was corrected:** We redefined the primary cohort evaluation on the **unbiased pre-launch active base** (`pre_day_orders >= 1`, Weeks 1–8), so neither group is conditioned on post-launch daytime activity.
- **Verified corrected result:** Night-Active (`n = 7,775`) vs. Day-Only (`n = 28,469`) now show virtually identical daytime ordering: **3.781 vs. 3.783** post-launch daytime orders/customer (**diff = −0.0024, p = 0.9523**) and **DiD = −0.0424 (p = 0.2208)**. There is neither daytime halo spillover *nor* cannibalization.

### Mistake B (Secondary Audit Catch): The +6 Hour Refund Timestamp Trap
- **What a naive pipeline would assume:** Classifying every row in `orders.csv` (including `REFUNDED` negative rows) by its own `created_at` IST timestamp to compute Night vs. Day refund rates (Q9) and post-launch Net GMV (Q2).
- **Why that fails on this dataset:** Every single one of the **10,005** unique refund rows (`-R` suffix) is stamped **exactly +6 hours (0 days 06:00:00)** after its original delivered order. Evening day orders (18:00–21:59 IST) post refunds between 00:00–03:59 IST, while night orders post refunds in the morning!
- **Quantified impact:** Naive timestamp classification misattributes **4,303 refunds** across Night/Day (**43.0%** of all refunds!) and **33 refunds** across the pre/post-launch boundary.
- **Fix applied:** `src/cleaning/pipeline.py` strips `-R` to join every refund row back to its originating delivered order via `base_order_id`, preserving exact attribution for Q2, Q6, and Q9.

## 4. Analytical Decisions Made Independently
- **Operation ordering transparency:** Documented duplicate removal both *before* excluding test orders (**3,702** rows — matching raw `COUNT(*) - COUNT(DISTINCT order_id)`) and *after* (**3,685** non-test duplicate rows).
- **Distinguishing statistical vs. practical significance:** Flagged that user tenure differed statistically between experiment arms (`253.6` vs. `256.6` days, `p = 0.0088`) purely due to `N = 42,000` sample power — a 2.95-day gap is practically irrelevant.
- **Restructure over binary continue/shut-down:** Synthesized the *pre-store* variable CM (`+₹48.71/order` overall, `+₹61.99/order` in Control), the `83.8%` loss concentration in Gurugram + Hyderabad, and the Week 16 collapse of free-delivery lift (`−0.03%`) into a concrete phased restructuring plan rather than a blunt yes/no recommendation.
- **Zero-fabrication AI guardrail:** Restricted the Ask-the-Data assistant to verified JSON metrics retrieved before LLM invocation, with a deterministic grounded fallback when no API key is present.
