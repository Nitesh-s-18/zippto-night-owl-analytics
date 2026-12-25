"""Mandatory Module 4: Free-Delivery vs Control Experiment Statistical Analysis.

Rigorous Intent-to-Treat (ITT) analysis over ALL 42,000 assigned users:
- Randomization / balance verification (SRM chi-square, city distribution, signup date,
  pre-experiment daytime orders/GMV, missing/duplicate assignments)
- Core 4 metrics: Conversion, Order Frequency, AOV (per-order & user-level), Contribution Margin
- Hypothesis tests: Chi-square, Welch's t-test, Mann-Whitney U, bootstrap 95% CIs
- Novelty effect check across Weeks 9–16
"""

from typing import Any, Dict
import numpy as np
import pandas as pd
from scipy import stats


def _bootstrap_diff_ci(
    a: np.ndarray, b: np.ndarray, n_boot: int = 2000, seed: int = 42, alpha: float = 0.05
) -> Dict[str, float]:
    """Bootstrap 95% CI for mean(a) - mean(b) (handles skewed order/CM distributions)."""
    rng = np.random.default_rng(seed)
    # Vectorized chunked bootstrap for speed
    na, nb = len(a), len(b)
    mean_a, mean_b = float(a.mean()), float(b.mean())
    diffs = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        diffs[i] = a[rng.integers(0, na, na)].mean() - b[rng.integers(0, nb, nb)].mean()
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return {"diff": mean_a - mean_b, "ci_low": float(lo), "ci_high": float(hi)}


def analyze_experiment(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
    store_nights: pd.DataFrame,
) -> Dict[str, Any]:
    """Execute complete experiment evaluation including balance checks and novelty analysis."""
    # 1. Integrity & randomization checks
    dup_assignments = int(experiment.duplicated(subset=["customer_id"]).sum())
    missing_assignments = int((~customers["customer_id"].isin(experiment["customer_id"])).sum())
    extra_assignments = int((~experiment["customer_id"].isin(customers["customer_id"])).sum())
    null_groups = int(experiment["experiment_group"].isna().sum())

    base = experiment.merge(customers, on="customer_id", how="left")
    base["signup_ts"] = pd.to_datetime(base["signup_date"])
    base["tenure_days"] = (pd.Timestamp("2026-09-28") - base["signup_ts"]).dt.days

    # Pre-experiment activity (Weeks 1–8)
    pre = (
        delivered[~delivered["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
    )
    # Post-launch NIGHT activity (primary experiment target)
    post_night = (
        delivered[delivered["since_launch"] & delivered["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_cm_before_store=("cm_before_store", "sum"),
            night_cm_allocated=("contribution_margin", "sum"),
            night_store_alloc=("allocated_night_store_cost", "sum"),
        )
    )
    # Post-launch DAY activity (check for cannibalization or spillover!)
    post_day = (
        delivered[delivered["since_launch"] & (~delivered["is_night"])]
        .groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_cm=("contribution_margin", "sum"),
        )
    )

    users = base.merge(pre, on="customer_id", how="left").merge(post_night, on="customer_id", how="left").merge(post_day, on="customer_id", how="left")
    fill_cols = [
        "pre_orders", "pre_gmv", "night_orders", "night_gmv", "night_delivery_fee",
        "night_cm_before_store", "night_cm_allocated", "night_store_alloc",
        "day_orders", "day_gmv", "day_cm",
    ]
    users[fill_cols] = users[fill_cols].fillna(0.0)
    users["converted_night"] = (users["night_orders"] > 0).astype(int)
    users["total_post_orders"] = users["night_orders"] + users["day_orders"]
    users["total_post_cm_before_store"] = users["night_cm_before_store"] + users["day_cm"]

    fd = users[users["experiment_group"] == "free_delivery"]
    ct = users[users["experiment_group"] == "control"]

    # Sample Ratio Mismatch (SRM) test (50/50 split)
    srm_chi2, srm_p = stats.chisquare([len(fd), len(ct)])

    # City balance chi-square
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # Tenure & pre-experiment balance Welch t-tests
    tenure_t, tenure_p = stats.ttest_ind(fd["tenure_days"], ct["tenure_days"], equal_var=False)
    pre_ord_t, pre_ord_p = stats.ttest_ind(fd["pre_orders"], ct["pre_orders"], equal_var=False)
    pre_gmv_t, pre_gmv_p = stats.ttest_ind(fd["pre_gmv"], ct["pre_gmv"], equal_var=False)

    balance_checks = {
        "total_assigned_users": int(len(users)),
        "free_delivery_users": int(len(fd)),
        "control_users": int(len(ct)),
        "duplicate_assignments": dup_assignments,
        "missing_assignments": missing_assignments,
        "extra_assignments": extra_assignments,
        "null_groups": null_groups,
        "srm_chi2": float(srm_chi2),
        "srm_p_value": float(srm_p),
        "srm_pass": bool(srm_p >= 0.01),
        "city_distribution": city_ct.reset_index().to_dict(orient="records"),
        "city_chi2": float(city_chi2),
        "city_p_value": float(city_p),
        "city_pass": bool(city_p >= 0.05),
        "tenure_days_fd": float(fd["tenure_days"].mean()),
        "tenure_days_ct": float(ct["tenure_days"].mean()),
        "tenure_p_value": float(tenure_p),
        "pre_orders_fd": float(fd["pre_orders"].mean()),
        "pre_orders_ct": float(ct["pre_orders"].mean()),
        "pre_orders_p_value": float(pre_ord_p),
        "pre_gmv_fd": float(fd["pre_gmv"].mean()),
        "pre_gmv_ct": float(ct["pre_gmv"].mean()),
        "pre_gmv_p_value": float(pre_gmv_p),
    }

    # 2. Core 4 Metrics
    # Metric 1: Night Conversion (assigned users denominator)
    conv_ct_table = pd.crosstab(users["experiment_group"], users["converted_night"])
    conv_chi2, conv_p, _, _ = stats.chi2_contingency(conv_ct_table, correction=False)
    p1 = float(fd["converted_night"].mean())
    p2 = float(ct["converted_night"].mean())
    se_diff = np.sqrt(p1 * (1 - p1) / len(fd) + p2 * (1 - p2) / len(ct))
    conv_ci_low = (p1 - p2) - 1.96 * se_diff
    conv_ci_high = (p1 - p2) + 1.96 * se_diff

    # Metric 2: Night Order Frequency (orders per assigned user)
    freq_t, freq_p = stats.ttest_ind(fd["night_orders"], ct["night_orders"], equal_var=False)
    freq_mw_u, freq_mw_p = stats.mannwhitneyu(fd["night_orders"], ct["night_orders"], alternative="two-sided")
    freq_boot = _bootstrap_diff_ci(fd["night_orders"].to_numpy(), ct["night_orders"].to_numpy(), n_boot=1500)

    # Metric 3: Night AOV (per-order level AND per-user GMV level)
    night_orders_df = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    fd_ord = night_orders_df[night_orders_df["experiment_group"] == "free_delivery"]
    ct_ord = night_orders_df[night_orders_df["experiment_group"] == "control"]
    aov_t, aov_p = stats.ttest_ind(fd_ord["gmv"], ct_ord["gmv"], equal_var=False)
    aov_boot = _bootstrap_diff_ci(fd_ord["gmv"].to_numpy(), ct_ord["gmv"].to_numpy(), n_boot=1500)

    gmv_u_t, gmv_u_p = stats.ttest_ind(fd["night_gmv"], ct["night_gmv"], equal_var=False)
    gmv_u_boot = _bootstrap_diff_ci(fd["night_gmv"].to_numpy(), ct["night_gmv"].to_numpy(), n_boot=1500)

    # Metric 4: Contribution Margin (both before store cost & fully allocated!)
    # Per assigned user
    cm_bs_u_t, cm_bs_u_p = stats.ttest_ind(fd["night_cm_before_store"], ct["night_cm_before_store"], equal_var=False)
    cm_bs_u_boot = _bootstrap_diff_ci(fd["night_cm_before_store"].to_numpy(), ct["night_cm_before_store"].to_numpy(), n_boot=1500)
    cm_full_u_t, cm_full_u_p = stats.ttest_ind(fd["night_cm_allocated"], ct["night_cm_allocated"], equal_var=False)
    cm_full_u_boot = _bootstrap_diff_ci(fd["night_cm_allocated"].to_numpy(), ct["night_cm_allocated"].to_numpy(), n_boot=1500)

    # Per order
    cm_bs_o_t, cm_bs_o_p = stats.ttest_ind(fd_ord["cm_before_store"], ct_ord["cm_before_store"], equal_var=False)
    cm_full_o_t, cm_full_o_p = stats.ttest_ind(fd_ord["contribution_margin"], ct_ord["contribution_margin"], equal_var=False)

    # Daytime cannibalization / spillover check (randomized!)
    day_ord_t, day_ord_p = stats.ttest_ind(fd["day_orders"], ct["day_orders"], equal_var=False)
    day_cm_t, day_cm_p = stats.ttest_ind(fd["day_cm"], ct["day_cm"], equal_var=False)

    # Effect sizes
    def _cohens_d(a, b):
        va, vb = np.var(a, ddof=1), np.var(b, ddof=1)
        pooled = np.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / (len(a) + len(b) - 2))
        return float((np.mean(a) - np.mean(b)) / pooled) if pooled > 0 else 0.0

    # Summary table of key metrics
    metrics_table = [
        {
            "metric": "Night Conversion Rate (%)",
            "level": "Assigned User (ITT)",
            "free_delivery": 100 * p1,
            "control": 100 * p2,
            "abs_diff": 100 * (p1 - p2),
            "rel_lift_pct": 100 * (p1 / p2 - 1),
            "ci_95": f"[{100*conv_ci_low:+.2f} pp, {100*conv_ci_high:+.2f} pp]",
            "test": "Chi-square (two-prop)",
            "p_value": float(conv_p),
            "significant": bool(conv_p < 0.05),
            "effect_size": f"{100*(p1-p2):+.2f} pp",
        },
        {
            "metric": "Night Orders / Assigned User",
            "level": "Assigned User (ITT)",
            "free_delivery": float(fd["night_orders"].mean()),
            "control": float(ct["night_orders"].mean()),
            "abs_diff": float(fd["night_orders"].mean() - ct["night_orders"].mean()),
            "rel_lift_pct": 100 * (fd["night_orders"].mean() / ct["night_orders"].mean() - 1),
            "ci_95": f"[{freq_boot['ci_low']:+.4f}, {freq_boot['ci_high']:+.4f}]",
            "test": "Welch t-test + Bootstrap",
            "p_value": float(freq_p),
            "significant": bool(freq_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd['night_orders'], ct['night_orders']):+.4f}",
        },
        {
            "metric": "Night GMV / Assigned User (₹)",
            "level": "Assigned User (ITT)",
            "free_delivery": float(fd["night_gmv"].mean()),
            "control": float(ct["night_gmv"].mean()),
            "abs_diff": float(fd["night_gmv"].mean() - ct["night_gmv"].mean()),
            "rel_lift_pct": 100 * (fd["night_gmv"].mean() / ct["night_gmv"].mean() - 1),
            "ci_95": f"[₹{gmv_u_boot['ci_low']:+.2f}, ₹{gmv_u_boot['ci_high']:+.2f}]",
            "test": "Welch t-test + Bootstrap",
            "p_value": float(gmv_u_p),
            "significant": bool(gmv_u_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd['night_gmv'], ct['night_gmv']):+.4f}",
        },
        {
            "metric": "Night AOV (₹ / Order)",
            "level": "Delivered Night Order",
            "free_delivery": float(fd_ord["gmv"].mean()),
            "control": float(ct_ord["gmv"].mean()),
            "abs_diff": float(fd_ord["gmv"].mean() - ct_ord["gmv"].mean()),
            "rel_lift_pct": 100 * (fd_ord["gmv"].mean() / ct_ord["gmv"].mean() - 1),
            "ci_95": f"[₹{aov_boot['ci_low']:+.2f}, ₹{aov_boot['ci_high']:+.2f}]",
            "test": "Welch t-test + Bootstrap",
            "p_value": float(aov_p),
            "significant": bool(aov_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd_ord['gmv'], ct_ord['gmv']):+.4f}",
        },
        {
            "metric": "Night CM Before Store / User (₹)",
            "level": "Assigned User (ITT)",
            "free_delivery": float(fd["night_cm_before_store"].mean()),
            "control": float(ct["night_cm_before_store"].mean()),
            "abs_diff": float(fd["night_cm_before_store"].mean() - ct["night_cm_before_store"].mean()),
            "rel_lift_pct": (
                100 * ((fd["night_cm_before_store"].mean() - ct["night_cm_before_store"].mean()) / abs(ct["night_cm_before_store"].mean()))
            ),
            "ci_95": f"[₹{cm_bs_u_boot['ci_low']:+.2f}, ₹{cm_bs_u_boot['ci_high']:+.2f}]",
            "test": "Welch t-test + Bootstrap",
            "p_value": float(cm_bs_u_p),
            "significant": bool(cm_bs_u_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd['night_cm_before_store'], ct['night_cm_before_store']):+.4f}",
        },
        {
            "metric": "Night CM Fully Allocated / User (₹)",
            "level": "Assigned User (ITT)",
            "free_delivery": float(fd["night_cm_allocated"].mean()),
            "control": float(ct["night_cm_allocated"].mean()),
            "abs_diff": float(fd["night_cm_allocated"].mean() - ct["night_cm_allocated"].mean()),
            "rel_lift_pct": (
                100 * ((fd["night_cm_allocated"].mean() - ct["night_cm_allocated"].mean()) / abs(ct["night_cm_allocated"].mean()))
            ),
            "ci_95": f"[₹{cm_full_u_boot['ci_low']:+.2f}, ₹{cm_full_u_boot['ci_high']:+.2f}]",
            "test": "Welch t-test + Bootstrap",
            "p_value": float(cm_full_u_p),
            "significant": bool(cm_full_u_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd['night_cm_allocated'], ct['night_cm_allocated']):+.4f}",
        },
        {
            "metric": "Night CM Before Store / Order (₹)",
            "level": "Delivered Night Order",
            "free_delivery": float(fd_ord["cm_before_store"].mean()),
            "control": float(ct_ord["cm_before_store"].mean()),
            "abs_diff": float(fd_ord["cm_before_store"].mean() - ct_ord["cm_before_store"].mean()),
            "rel_lift_pct": (
                100 * ((fd_ord["cm_before_store"].mean() - ct_ord["cm_before_store"].mean()) / abs(ct_ord["cm_before_store"].mean()))
            ),
            "ci_95": "See order-level table",
            "test": "Welch t-test",
            "p_value": float(cm_bs_o_p),
            "significant": bool(cm_bs_o_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd_ord['cm_before_store'], ct_ord['cm_before_store']):+.4f}",
        },
        {
            "metric": "Day Orders / Assigned User (Spillover)",
            "level": "Assigned User (ITT)",
            "free_delivery": float(fd["day_orders"].mean()),
            "control": float(ct["day_orders"].mean()),
            "abs_diff": float(fd["day_orders"].mean() - ct["day_orders"].mean()),
            "rel_lift_pct": 100 * (fd["day_orders"].mean() / ct["day_orders"].mean() - 1),
            "ci_95": "See test",
            "test": "Welch t-test",
            "p_value": float(day_ord_p),
            "significant": bool(day_ord_p < 0.05),
            "effect_size": f"d = {_cohens_d(fd['day_orders'], ct['day_orders']):+.4f}",
        },
    ]

    # 3. Weekly novelty check (Weeks 9–16)
    n_fd, n_ct = len(fd), len(ct)
    wk = (
        night_orders_df.groupby(["week_num", "experiment_group"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            cm_before_store=("cm_before_store", "sum"),
            cm_allocated=("contribution_margin", "sum"),
            unique_buyers=("customer_id", "nunique"),
        )
    )
    wk["assigned_users"] = np.where(wk["experiment_group"] == "free_delivery", n_fd, n_ct)
    wk["orders_per_user"] = wk["night_orders"] / wk["assigned_users"]
    wk["conv_rate_pct"] = 100.0 * wk["unique_buyers"] / wk["assigned_users"]
    wk["aov"] = wk["night_gmv"] / wk["night_orders"]
    wk["cm_before_store_per_user"] = wk["cm_before_store"] / wk["assigned_users"]
    wk["cm_before_store_per_order"] = wk["cm_before_store"] / wk["night_orders"]

    wk_piv = wk.pivot(index="week_num", columns="experiment_group", values="orders_per_user").reset_index()
    wk_piv["lift_pct"] = 100.0 * (wk_piv["free_delivery"] / wk_piv["control"] - 1.0)
    wk_piv["abs_diff"] = wk_piv["free_delivery"] - wk_piv["control"]

    # Linear trend test on weekly % lift
    slope, intercept, r_val, trend_p, std_err = stats.linregress(wk_piv["week_num"], wk_piv["lift_pct"])
    if trend_p < 0.05 and slope < 0:
        novelty_verdict = f"Declining trend ({slope:+.2f} pp/week, p={trend_p:.4f}) — consistent with a novelty effect."
    elif trend_p < 0.05 and slope > 0:
        novelty_verdict = f"Increasing trend ({slope:+.2f} pp/week, p={trend_p:.4f}) — growing habit formation."
    else:
        novelty_verdict = f"Stable lift ({slope:+.2f} pp/week, p={trend_p:.4f}) — no statistically significant novelty decay across Weeks 9–16."

    # 4. City-level experiment heterogeneous effects
    city_exp_rows = []
    for city in sorted(users["city"].unique()):
        c_fd = fd[fd["city"] == city]
        c_ct = ct[ct["city"] == city]
        fd_opu = float(c_fd["night_orders"].mean())
        ct_opu = float(c_ct["night_orders"].mean())
        t_c, p_c = stats.ttest_ind(c_fd["night_orders"], c_ct["night_orders"], equal_var=False)
        city_exp_rows.append({
            "city": city,
            "fd_users": int(len(c_fd)),
            "ct_users": int(len(c_ct)),
            "fd_orders_per_user": fd_opu,
            "ct_orders_per_user": ct_opu,
            "lift_pct": 100.0 * (fd_opu / ct_opu - 1.0),
            "p_value": float(p_c),
            "fd_cm_bs_per_user": float(c_fd["night_cm_before_store"].mean()),
            "ct_cm_bs_per_user": float(c_ct["night_cm_before_store"].mean()),
            "cm_bs_diff_per_user": float(c_fd["night_cm_before_store"].mean() - c_ct["night_cm_before_store"].mean()),
        })

    # Total financial impact of waiving delivery fees
    total_fee_waived = float(len(fd_ord) * 25.0)
    total_cm_bs_fd = float(fd["night_cm_before_store"].sum())
    total_cm_bs_ct = float(ct["night_cm_before_store"].sum())
    # Scale control to free_delivery sample size for apples-to-apples INR comparison
    ct_cm_bs_scaled = total_cm_bs_ct * (len(fd) / len(ct))
    incremental_cm_bs_inr = total_cm_bs_fd - ct_cm_bs_scaled

    return {
        "balance_checks": balance_checks,
        "metrics_table": metrics_table,
        "weekly_detail": wk,
        "weekly_lift": wk_piv,
        "novelty_regression": {
            "slope_pp_per_week": float(slope),
            "intercept": float(intercept),
            "r_squared": float(r_val ** 2),
            "p_value": float(trend_p),
            "verdict": novelty_verdict,
        },
        "city_effects": city_exp_rows,
        "financial_impact": {
            "waived_delivery_fees_inr": total_fee_waived,
            "fd_total_cm_before_store": total_cm_bs_fd,
            "ct_total_cm_before_store_scaled": ct_cm_bs_scaled,
            "incremental_cm_before_store_inr": incremental_cm_bs_inr,
            "fd_total_night_orders": int(len(fd_ord)),
            "ct_total_night_orders": int(len(ct_ord)),
            "day_orders_diff": float(fd["day_orders"].mean() - ct["day_orders"].mean()),
            "day_orders_p_value": float(day_ord_p),
            "day_cm_diff": float(fd["day_cm"].mean() - ct["day_cm"].mean()),
            "day_cm_p_value": float(day_cm_p),
        },
        "mann_whitney_freq_p": float(freq_mw_p),
        "limitations": [
            "Experiment covers 8 post-launch weeks (Weeks 9–16); longer-term retention beyond 2 months is unobserved.",
            "Randomization was user-level across the same 16 stores, so subtle rider-capacity spillovers between treatment and control could occur during peak night slots.",
            "Waiving ₹25 affects ALL night orders of free_delivery users (both incremental and baseline), creating subsidy cannibalization.",
            "Fixed store costs (₹2,300/store-night) are shared across both groups, so per-user CM before store cost is the cleanest measure of incremental fee-waiver economics.",
        ],
    }
