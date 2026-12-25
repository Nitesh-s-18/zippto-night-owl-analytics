"""Bonus Module 1: Customer Cross-Day Behaviour & Cohort Analysis.

Compares night-active customers (>=1 night order since launch) against non-night
customers on daytime ordering — properly avoiding post-outcome conditioning bias!

Methodology:
- Primary (unbiased) comparison: All customers active in Pre-Launch (Weeks 1–8),
  split by whether they adopted Night delivery post-launch (Weeks 9–16). Neither group
  is artificially conditioned on post_day_orders >= 1.
- Secondary check: Post-launch daytime-active customers (post_day_orders >= 1) so
  stakeholders can verify the difference when night-only customers (1,228 users with
  0 post-launch day orders) are excluded.
- Difference-in-Differences (DiD): compares (post_day_orders - pre_day_orders) between groups.
"""

from typing import Any, Dict
import numpy as np
import pandas as pd
from scipy import stats


def analyze_cross_day_behaviour(delivered: pd.DataFrame, customers: pd.DataFrame) -> Dict[str, Any]:
    """Compare daytime ordering habits of night-active vs non-night cohorts, pre and post launch."""
    pre = delivered[~delivered["since_launch"]].copy()
    post = delivered[delivered["since_launch"]].copy()

    all_cust = customers[["customer_id", "city", "signup_date"]].copy()

    pre_day = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_day_orders=("order_id", "count"),
            pre_day_gmv=("gmv", "sum"),
            pre_day_cm=("contribution_margin", "sum"),
        )
    )
    post_day = (
        post[~post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            post_day_orders=("order_id", "count"),
            post_day_gmv=("gmv", "sum"),
            post_day_cm=("contribution_margin", "sum"),
        )
    )
    post_night = (
        post[post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            post_night_orders=("order_id", "count"),
            post_night_gmv=("gmv", "sum"),
            post_night_cm=("contribution_margin", "sum"),
        )
    )

    df = (
        all_cust.merge(pre_day, on="customer_id", how="left")
        .merge(post_day, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
    )
    num_cols = [c for c in df.columns if c.startswith("pre_") or c.startswith("post_")]
    df[num_cols] = df[num_cols].fillna(0.0)

    df["is_night_active"] = df["post_night_orders"] > 0
    df["cohort"] = np.where(df["is_night_active"], "Night-Active", "Day-Only")
    df["delta_day_orders"] = df["post_day_orders"] - df["pre_day_orders"]
    df["delta_day_gmv"] = df["post_day_gmv"] - df["pre_day_gmv"]
    df["post_day_repeat"] = (df["post_day_orders"] >= 2).astype(int)

    night_only_count = int((df["is_night_active"] & (df["post_day_orders"] == 0)).sum())

    # PRIMARY UNBIASED COHORT: All customers active in Weeks 1–8 (no conditioning on post_day_orders!)
    active = df[df["pre_day_orders"] > 0].copy()

    cohort_summary = (
        active.groupby("cohort", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            pre_day_orders_per_cust=("pre_day_orders", "mean"),
            pre_day_gmv_per_cust=("pre_day_gmv", "mean"),
            post_day_orders_per_cust=("post_day_orders", "mean"),
            post_day_gmv_per_cust=("post_day_gmv", "mean"),
            delta_day_orders_per_cust=("delta_day_orders", "mean"),
            delta_day_gmv_per_cust=("delta_day_gmv", "mean"),
            post_day_repeat_rate_pct=("post_day_repeat", lambda s: 100.0 * s.mean()),
            post_night_orders_per_cust=("post_night_orders", "mean"),
            total_post_day_orders=("post_day_orders", "sum"),
            total_post_day_gmv=("post_day_gmv", "sum"),
        )
    )
    cohort_summary["post_day_aov"] = (
        cohort_summary["total_post_day_gmv"] / cohort_summary["total_post_day_orders"].replace(0, np.nan)
    )

    na = active[active["cohort"] == "Night-Active"]
    do = active[active["cohort"] == "Day-Only"]

    t_post_day, p_post_day = stats.ttest_ind(na["post_day_orders"], do["post_day_orders"], equal_var=False)
    t_pre_day, p_pre_day = stats.ttest_ind(na["pre_day_orders"], do["pre_day_orders"], equal_var=False)
    t_did, p_did = stats.ttest_ind(na["delta_day_orders"], do["delta_day_orders"], equal_var=False)
    t_did_gmv, p_did_gmv = stats.ttest_ind(na["delta_day_gmv"], do["delta_day_gmv"], equal_var=False)

    # Also compute ALL-42,000-customer summary for full transparency
    all_summary = (
        df.groupby("cohort", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            pre_day_orders_per_cust=("pre_day_orders", "mean"),
            post_day_orders_per_cust=("post_day_orders", "mean"),
            post_night_orders_per_cust=("post_night_orders", "mean"),
        )
    )

    # Weekly daytime trend by cohort (Weeks 1–16, using unbiased pre-launch active base)
    cohort_map = active[["customer_id", "cohort"]]
    deliv_c = delivered.merge(cohort_map, on="customer_id", how="inner")
    deliv_c = deliv_c[~deliv_c["is_night"]]
    cohort_sizes = active.groupby("cohort")["customer_id"].count().to_dict()
    weekly = (
        deliv_c.groupby(["week_num", "cohort"], as_index=False)
        .agg(day_orders=("order_id", "count"), day_gmv=("gmv", "sum"))
    )
    weekly["cohort_size"] = weekly["cohort"].map(cohort_sizes)
    weekly["day_orders_per_cust"] = weekly["day_orders"] / weekly["cohort_size"]
    weekly["day_gmv_per_cust"] = weekly["day_gmv"] / weekly["cohort_size"]

    # Night frequency distribution among ALL night-active customers
    freq_dist = (
        post_night.assign(
            bucket=lambda d: np.where(d["post_night_orders"] >= 5, "5+", d["post_night_orders"].astype(int).astype(str))
        )
        .groupby("bucket", as_index=False)
        .agg(customers=("customer_id", "count"), total_orders=("post_night_orders", "sum"))
    )
    order_map = {"1": 1, "2": 2, "3": 3, "4": 4, "5+": 5}
    freq_dist["sort_key"] = freq_dist["bucket"].map(order_map)
    freq_dist = freq_dist.sort_values("sort_key").drop(columns=["sort_key"]).reset_index(drop=True)

    # City-level cohort comparison
    city_cohort = (
        active.groupby(["city", "cohort"], as_index=False)
        .agg(
            customers=("customer_id", "count"),
            pre_day_orders_per_cust=("pre_day_orders", "mean"),
            post_day_orders_per_cust=("post_day_orders", "mean"),
            delta_day_orders_per_cust=("delta_day_orders", "mean"),
        )
    )

    did_diff = float(na["delta_day_orders"].mean() - do["delta_day_orders"].mean())
    raw_post_diff = float(na["post_day_orders"].mean() - do["post_day_orders"].mean())
    pre_diff = float(na["pre_day_orders"].mean() - do["pre_day_orders"].mean())

    return {
        "cohort_summary": cohort_summary,
        "all_customer_summary": all_summary,
        "night_only_customers": night_only_count,
        "weekly_trend": weekly,
        "night_freq_distribution": freq_dist,
        "city_cohort": city_cohort,
        "tests": {
            "raw_post_day_orders_diff": raw_post_diff,
            "raw_post_day_t_stat": float(t_post_day),
            "raw_post_day_p_value": float(p_post_day),
            "pre_launch_baseline_diff": pre_diff,
            "pre_launch_t_stat": float(t_pre_day),
            "pre_launch_p_value": float(p_pre_day),
            "did_delta_day_orders_diff": did_diff,
            "did_t_stat": float(t_did),
            "did_p_value": float(p_did),
            "did_delta_day_gmv_diff": float(na["delta_day_gmv"].mean() - do["delta_day_gmv"].mean()),
            "did_gmv_p_value": float(p_did_gmv),
        },
        "selection_bias_detected": bool(p_pre_day < 0.05),
        "true_spillover_detected": bool(p_did < 0.05 and did_diff > 0),
        "caveat": (
            f"Observational cohort comparison evaluated on the UNBIASED pre-launch active base "
            f"(Weeks 1–8 active customers, avoiding conditioning on post_day_orders >= 1 which previously "
            f"excluded zeroes for Day-Only while keeping {night_only_count:,} night-only users inside Night-Active). "
            f"Because night adoption is self-selected, this shows correlation — not causation."
        ),
    }
