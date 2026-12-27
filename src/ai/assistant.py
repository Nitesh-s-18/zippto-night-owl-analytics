"""Bonus Module 3: Grounded AI Data Assistant Orchestrator.

Coordinates:
1. Retrieving verified metrics from `src/analytics/`, `src/experiments/`, and `src/forecasting/`.
2. Querying Gemini API via `src/ai/gemini_client.py` when `GEMINI_API_KEY` is configured.
3. Falling back deterministically via `src/ai/fallback_engine.py` when no key is available
   or when the external API fails — preventing fabricated metrics.
"""

from typing import Any, Dict, Optional

from src.analytics.core import (
    compute_breakeven_analysis,
    compute_city_night_vs_day,
    compute_hourly_economics,
    compute_kpis,
)
from src.analytics.cross_day import analyze_cross_day_behaviour
from src.analytics.questions import answer_all_12_questions
from src.ai.fallback_engine import deterministic_answer
from src.ai.gemini_client import query_gemini
from src.experiments.analysis import analyze_experiment
from src.forecasting.demand import run_demand_forecast
from src.utils.secrets import get_config_value

# Backwards-compatible alias for any callers referencing the previous helper name.
_get_config_value = get_config_value


def build_grounded_context(data: Dict[str, Any]) -> Dict[str, Any]:
    """Assemble the complete, verified factual context from the live analytical layer."""
    delivered = data["delivered"]
    store_nights = data["store_nights"]
    dq = data["dq_summary"]
    cost_sheet = data["cost_sheet"]

    sl = delivered[delivered["since_launch"]]
    night_sl = sl[sl["is_night"]]
    day_sl = sl[~sl["is_night"]]

    night_kpi = compute_kpis(night_sl, store_nights=store_nights, use_unallocated_store_cost=True)
    day_kpi = compute_kpis(day_sl, store_nights=store_nights, use_unallocated_store_cost=True)
    city_nvd = compute_city_night_vs_day(sl, store_nights)
    city_night = city_nvd[city_nvd["hour_band"] == "Night"].sort_values("cm_per_order", ascending=False)
    city_day = city_nvd[city_nvd["hour_band"] == "Day"].sort_values("cm_per_order", ascending=False)
    hourly = compute_hourly_economics(sl)
    be = compute_breakeven_analysis(sl, store_nights, cost_sheet)
    q12 = answer_all_12_questions(data)
    exp = analyze_experiment(delivered, data["customers"], data["experiment"], store_nights)
    cross = analyze_cross_day_behaviour(delivered, data["customers"])
    fc = run_demand_forecast(delivered)

    best_hour = hourly.sort_values("cm_per_order", ascending=False).iloc[0]
    worst_hour = hourly.sort_values("cm_per_order", ascending=True).iloc[0]
    best_night_hour = hourly[hourly["hour_band"] == "Night"].sort_values("cm_per_order", ascending=False).iloc[0]
    worst_night_hour = hourly[hourly["hour_band"] == "Night"].sort_values("cm_per_order", ascending=True).iloc[0]

    return {
        "night_kpi": night_kpi,
        "day_kpi": day_kpi,
        "city_night": city_night.to_dict(orient="records"),
        "city_day": city_day.to_dict(orient="records"),
        "best_hour": best_hour.to_dict(),
        "worst_hour": worst_hour.to_dict(),
        "best_night_hour": best_night_hour.to_dict(),
        "worst_night_hour": worst_night_hour.to_dict(),
        "hourly_night": hourly[hourly["hour_band"] == "Night"].to_dict(orient="records"),
        "breakeven": be,
        "questions": q12,
        "experiment": {
            "balance": exp["balance_checks"],
            "metrics": exp["metrics_table"],
            "novelty": exp["novelty_regression"],
            "financial_impact": exp["financial_impact"],
            "city_effects": exp["city_effects"],
        },
        "cross_day": {
            "summary": cross["cohort_summary"].to_dict(orient="records"),
            "tests": cross["tests"],
            "selection_bias_detected": cross["selection_bias_detected"],
            "true_spillover_detected": cross["true_spillover_detected"],
        },
        "forecast": {
            "best_model": fc["total"]["best_model"],
            "total_weekly_forecast": fc["total"]["weekly_forecast"].to_dict(orient="records"),
            "metrics": fc["total"]["metrics"].to_dict(orient="records"),
        },
        "dq": {
            "raw_total_rows": dq["raw_total_rows"],
            "duplicate_rows_removed": dq["duplicate_rows_removed"],
            "raw_utc_rows": dq["raw_utc_rows"],
            "test_rows_removed": dq["test_rows_removed_after_dedup"],
            "city_corrections": dq["city_spelling_corrections"],
            "refund_rows": dq["refund_rows_clean"],
            "refund_band_shifted": dq["refund_band_shifted_if_naive"],
            "delivered_orders_clean": dq["delivered_orders_clean"],
            "zero_order_store_nights": dq["zero_order_store_nights"],
            "total_store_nights": dq["total_store_nights"],
        },
    }


def ask_data_assistant(
    question: str,
    grounded_context: Dict[str, Any],
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Answer user question using Gemini API (if key present) grounded in verified JSON facts,
    with automatic deterministic fallback."""
    if not question or not str(question).strip():
        return {
            "mode": "Deterministic Grounded Engine",
            "answer": "Please enter a non-empty question about Zippto Night Owl metrics, profitability, cities, or the free-delivery experiment.",
            "metrics": [],
            "methodology": "Input validation guard.",
        }

    key = api_key.strip() if api_key is not None else get_config_value("GEMINI_API_KEY", "")
    if not key:
        return deterministic_answer(question, grounded_context)

    try:
        llm_response = query_gemini(question, grounded_context, api_key=key)
        return llm_response if llm_response is not None else deterministic_answer(question, grounded_context)
    except Exception as exc:
        fb = deterministic_answer(question, grounded_context)
        fb["mode"] = f"Fallback Grounded Engine (API unavailable: {type(exc).__name__})"
        return fb
