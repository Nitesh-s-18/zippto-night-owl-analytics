"""End-to-end reproducible pipeline runner: cleans data, builds DB, prints all key verified metrics."""

import json
from src.cleaning.pipeline import run_cleaning_pipeline
from src.database.db import build_database
from src.analytics.core import (
    compute_breakeven_analysis,
    compute_city_night_vs_day,
    compute_hourly_economics,
    compute_kpis,
)
from src.analytics.questions import answer_all_12_questions
from src.analytics.cross_day import analyze_cross_day_behaviour
from src.experiments.analysis import analyze_experiment
from src.forecasting.demand import run_demand_forecast
from src.config import PROCESSED_DIR


def main():
    print("1/4 Running deterministic cleaning pipeline...")
    cleaned = run_cleaning_pipeline(save_outputs=True)

    print("2/4 Building local SQLAlchemy SQLite database...")
    build_database(cleaned)

    print("3/4 Computing canonical metrics, 12 questions, experiment, cross-day & forecast...")
    d = cleaned["delivered"]
    sn = cleaned["store_nights"]
    sl = d[d["since_launch"]]

    q12 = answer_all_12_questions(cleaned)
    with open(PROCESSED_DIR / "answers_12_questions.json", "w", encoding="utf-8") as f:
        json.dump(q12, f, indent=2, default=str)

    exp = analyze_experiment(d, cleaned["customers"], cleaned["experiment"], sn)
    cross = analyze_cross_day_behaviour(d, cleaned["customers"])
    fc = run_demand_forecast(d)
    be = compute_breakeven_analysis(sl, sn, cleaned["cost_sheet"])
    city_nvd = compute_city_night_vs_day(sl, sn)
    hourly = compute_hourly_economics(sl)
    nk = compute_kpis(sl[sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)
    dk = compute_kpis(sl[~sl["is_night"]], store_nights=sn, use_unallocated_store_cost=True)

    print("\n================ ALL 12 BUSINESS QUESTIONS ================")
    for q in q12:
        print(f"Q{q['number']:02d}: {q['answer']}")

    print("\n================ NIGHT VS DAY P&L (SINCE LAUNCH) ================")
    print(f"NIGHT: orders={nk['orders']:,}, GMV=₹{nk['gmv']:,.0f}, disc=₹{nk['discounts']:,.0f}, fee=₹{nk['delivery_fee']:,.0f}, "
          f"net_rev=₹{nk['net_revenue']:,.0f}, rider=₹{nk['rider_cost']:,.0f}, pkg=₹{nk['packaging_cost']:,.0f}, "
          f"cm_bs=₹{nk['cm_before_store']:,.0f} (₹{nk['cm_before_store_per_order']:.2f}/ord), "
          f"store=₹{nk['night_store_cost']:,.0f}, CM=₹{nk['contribution_margin']:,.0f} (₹{nk['cm_per_order']:.2f}/ord)")
    print(f"DAY:   orders={dk['orders']:,}, GMV=₹{dk['gmv']:,.0f}, disc=₹{dk['discounts']:,.0f}, fee=₹{dk['delivery_fee']:,.0f}, "
          f"net_rev=₹{dk['net_revenue']:,.0f}, rider=₹{dk['rider_cost']:,.0f}, pkg=₹{dk['packaging_cost']:,.0f}, "
          f"CM=₹{dk['contribution_margin']:,.0f} (₹{dk['cm_per_order']:.2f}/ord)")

    print("\n================ BREAK-EVEN ANALYSIS ================")
    print(json.dumps(be["overall"], indent=2))
    print("By group:", json.dumps(be["by_experiment_group"], indent=2))

    print("\n================ CITY NIGHT ECONOMICS ================")
    print(city_nvd[city_nvd["hour_band"] == "Night"][["city", "orders", "aov", "cm_before_store_per_order", "store_cost_per_order", "contribution_margin", "cm_per_order", "on_time_pct", "refund_rate_pct"]].to_string(index=False))

    print("\n================ HOURLY NIGHT ECONOMICS ================")
    print(hourly[hourly["hour_band"] == "Night"][["hour_ist", "orders", "aov", "cm_before_store_per_order", "store_cost_per_order", "cm_per_order", "on_time_pct"]].to_string(index=False))

    print("\n================ EXPERIMENT BALANCE & METRICS ================")
    print("Balance:", json.dumps({k: v for k, v in exp["balance_checks"].items() if k != "city_distribution"}, indent=2))
    for m in exp["metrics_table"]:
        print(f"  {m['metric']}: FD={m['free_delivery']:.4f} | CT={m['control']:.4f} | Diff={m['abs_diff']:+.4f} | Lift={m['rel_lift_pct']:+.2f}% | p={m['p_value']:.3e} | CI={m['ci_95']}")
    print("Novelty:", exp["novelty_regression"])
    print("Financial Impact:", exp["financial_impact"])
    print("City Effects:")
    for ce in exp["city_effects"]:
        print(" ", ce)

    print("\n================ CROSS-DAY COHORT ANALYSIS ================")
    print(cross["cohort_summary"][["cohort", "customers", "pre_day_orders_per_cust", "post_day_orders_per_cust", "delta_day_orders_per_cust", "post_day_aov", "post_day_repeat_rate_pct"]].to_string(index=False))
    print("Tests:", json.dumps(cross["tests"], indent=2))

    print("\n================ 4-WEEK DEMAND FORECAST ================")
    print("Best model:", fc["total"]["best_model"])
    print("Holdout metrics:\n", fc["total"]["metrics"].to_string(index=False))
    print("Weekly forecast:\n", fc["total"]["weekly_forecast"].to_string(index=False))
    print("City forecast summary:")
    print(fc["city_weekly_forecast"].groupby("series")["forecast_orders"].sum().to_string())

    print("\n4/4 Pipeline complete!")


if __name__ == "__main__":
    main()
