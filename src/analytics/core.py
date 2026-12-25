"""Single source of truth calculation layer for Zippto Night Owl.

Both the Streamlit dashboard, SQL reconciliation, automated tests, PDF reports,
and AI Data Assistant import metrics from this module so numbers never drift.
"""

from typing import Dict, Iterable, List, Optional, Tuple, Any
import json
import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR, RAW_DIR, load_cost_sheet


def _load_dim_csv(processed_dir, processed_name: str, raw_name: str) -> pd.DataFrame:
    """Load dimension CSV from processed/ if present, otherwise from tracked raw/ directory.

    This guarantees cloud deployments work immediately even when regenerable
    `data/processed/*.csv` exports are gitignored.
    """
    p_path = processed_dir / processed_name
    if p_path.exists():
        return pd.read_csv(p_path)
    r_path = RAW_DIR / raw_name
    if r_path.exists():
        return pd.read_csv(r_path)
    raise FileNotFoundError(
        f"Missing required dimension file: checked '{p_path}' and '{r_path}'."
    )


def load_processed_data(processed_dir=PROCESSED_DIR) -> Dict[str, Any]:
    """Load cleaned parquet/CSV tables and DQ summary JSON."""
    required_processed = [
        "delivered_orders_clean.parquet",
        "refunds_clean.parquet",
        "cancelled_orders_clean.parquet",
        "store_nights.parquet",
        "data_quality_report.json",
    ]
    missing = [f for f in required_processed if not (processed_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing processed runtime files in '{processed_dir}': {', '.join(missing)}. "
            "Run `python -m src.cleaning.pipeline` to regenerate them."
        )

    delivered = pd.read_parquet(processed_dir / "delivered_orders_clean.parquet")
    refunds = pd.read_parquet(processed_dir / "refunds_clean.parquet")
    cancelled = pd.read_parquet(processed_dir / "cancelled_orders_clean.parquet")
    store_nights = pd.read_parquet(processed_dir / "store_nights.parquet")
    customers = _load_dim_csv(processed_dir, "customers_clean.csv", "customers.csv")
    stores = _load_dim_csv(processed_dir, "stores_clean.csv", "stores.csv")
    riders = _load_dim_csv(processed_dir, "riders_clean.csv", "riders.csv")
    experiment = _load_dim_csv(processed_dir, "experiment_assignment_clean.csv", "experiment_assignment.csv")
    rider_costs = _load_dim_csv(processed_dir, "cost_rider_by_hour.csv", "cost_rider_by_hour.csv")
    with open(processed_dir / "data_quality_report.json", "r", encoding="utf-8") as f:
        dq_summary = json.load(f)
    cost_sheet = load_cost_sheet()

    return {
        "delivered": delivered,
        "refunds": refunds,
        "cancelled": cancelled,
        "store_nights": store_nights,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment": experiment,
        "rider_costs": rider_costs,
        "dq_summary": dq_summary,
        "cost_sheet": cost_sheet,
    }


def apply_filters(
    delivered: pd.DataFrame,
    cities: Optional[Iterable[str]] = None,
    hour_bands: Optional[Iterable[str]] = None,
    weeks: Optional[Iterable[int]] = None,
    experiment_groups: Optional[Iterable[str]] = None,
    since_launch_only: bool = False,
) -> pd.DataFrame:
    """Apply consistent global filters across all dashboard pages."""
    df = delivered
    if since_launch_only:
        df = df[df["since_launch"]]
    if cities is not None:
        cities = list(cities)
        if cities:
            df = df[df["city"].isin(cities)]
    if hour_bands is not None:
        hour_bands = list(hour_bands)
        if hour_bands:
            df = df[df["hour_band"].isin(hour_bands)]
    if weeks is not None:
        weeks = list(weeks)
        if weeks:
            df = df[df["week_num"].isin(weeks)]
    if experiment_groups is not None:
        experiment_groups = list(experiment_groups)
        if experiment_groups:
            df = df[df["experiment_group"].isin(experiment_groups)]
    return df


def compute_kpis(
    df: pd.DataFrame,
    store_nights: Optional[pd.DataFrame] = None,
    cities: Optional[Iterable[str]] = None,
    weeks: Optional[Iterable[int]] = None,
    use_unallocated_store_cost: bool = False,
) -> Dict[str, float]:
    """Compute canonical KPIs for any slice of delivered_orders.

    When computing full night economics across whole cities/weeks (e.g., Q6, Q7,
    city/night tables), pass `store_nights` with `use_unallocated_store_cost=True`
    so zero-order store-nights are ALWAYS guaranteed to be included in fixed store cost.
    """
    n_orders = int(len(df))
    if n_orders == 0:
        return {
            "orders": 0,
            "unique_customers": 0,
            "repeat_customers": 0,
            "repeat_rate_pct": 0.0,
            "gmv": 0.0,
            "discounts": 0.0,
            "delivery_fee": 0.0,
            "refund_amount": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "gross_margin_goods": 0.0,
            "net_revenue": 0.0,
            "rider_cost": 0.0,
            "packaging_cost": 0.0,
            "cm_before_store": 0.0,
            "cm_before_store_per_order": 0.0,
            "night_store_cost": 0.0,
            "contribution_margin": 0.0,
            "cm_per_order": 0.0,
            "on_time_orders": 0,
            "on_time_pct": 0.0,
            "refund_rate_pct": 0.0,
            "avg_delivered_minutes": 0.0,
            "avg_promised_minutes": 0.0,
        }

    cust_counts = df.groupby("customer_id").size()
    unique_customers = int(len(cust_counts))
    repeat_customers = int((cust_counts >= 2).sum())
    repeat_rate_pct = 100.0 * repeat_customers / unique_customers if unique_customers else 0.0

    gmv = float(df["gmv"].sum())
    discounts = float(df["discount"].sum())
    delivery_fee = float(df["delivery_fee"].sum())
    refund_amount = float(df["refund_amount"].sum())
    net_gmv = float(df["net_gmv"].sum())
    aov = gmv / n_orders
    gross_margin_goods = float(df["gross_margin_goods"].sum())
    net_revenue = float(df["net_revenue"].sum())
    rider_cost = float(df["rider_cost"].sum())
    packaging_cost = float(df["packaging_cost"].sum())
    cm_before_store = float(df["cm_before_store"].sum())

    if use_unallocated_store_cost and store_nights is not None and (df["hour_band"] == "Night").any():
        sn = store_nights.copy()
        if cities is not None:
            cities_list = list(cities)
            if cities_list:
                sn = sn[sn["city"].isin(cities_list)]
        if weeks is not None:
            weeks_list = list(weeks)
            if weeks_list:
                sn = sn[sn["week_num"].isin(weeks_list)]
        night_store_cost = float(sn["store_night_cost"].sum())
    else:
        night_store_cost = float(df["allocated_night_store_cost"].sum())

    contribution_margin = cm_before_store - night_store_cost
    cm_per_order = contribution_margin / n_orders
    cm_before_store_per_order = cm_before_store / n_orders
    on_time_orders = int(df["is_on_time"].sum())
    on_time_pct = 100.0 * on_time_orders / n_orders
    refund_rate_pct = 100.0 * refund_amount / gmv if gmv > 0 else 0.0

    return {
        "orders": n_orders,
        "unique_customers": unique_customers,
        "repeat_customers": repeat_customers,
        "repeat_rate_pct": repeat_rate_pct,
        "gmv": gmv,
        "discounts": discounts,
        "delivery_fee": delivery_fee,
        "refund_amount": refund_amount,
        "net_gmv": net_gmv,
        "aov": aov,
        "gross_margin_goods": gross_margin_goods,
        "net_revenue": net_revenue,
        "rider_cost": rider_cost,
        "packaging_cost": packaging_cost,
        "cm_before_store": cm_before_store,
        "cm_before_store_per_order": cm_before_store_per_order,
        "night_store_cost": night_store_cost,
        "contribution_margin": contribution_margin,
        "cm_per_order": cm_per_order,
        "on_time_orders": on_time_orders,
        "on_time_pct": on_time_pct,
        "refund_rate_pct": refund_rate_pct,
        "avg_delivered_minutes": float(df["delivered_minutes"].mean()),
        "avg_promised_minutes": float(df["promised_minutes"].mean()),
    }


def unit_economics_breakdown(
    df: pd.DataFrame,
    group_cols: List[str],
    store_nights: Optional[pd.DataFrame] = None,
    use_full_store_nights_when_grouped_by: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Aggregate full P&L unit economics by arbitrary grouping columns."""
    if df.empty:
        return pd.DataFrame()

    agg = (
        df.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            unique_customers=("customer_id", "nunique"),
            gmv=("gmv", "sum"),
            discounts=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            gross_margin_goods=("gross_margin_goods", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            cm_before_store=("cm_before_store", "sum"),
            night_store_cost=("allocated_night_store_cost", "sum"),
            on_time_orders=("is_on_time", "sum"),
            avg_delivered_minutes=("delivered_minutes", "mean"),
        )
    )

    # Optionally override night_store_cost using full store_nights table (includes zero-order nights)
    if store_nights is not None and use_full_store_nights_when_grouped_by:
        sn_cols = [c for c in use_full_store_nights_when_grouped_by if c in store_nights.columns]
        if sn_cols:
            sn_agg = store_nights.groupby(sn_cols, as_index=False)["store_night_cost"].sum()
            agg = agg.merge(sn_agg, on=sn_cols, how="left")
            if "hour_band" in agg.columns:
                agg["night_store_cost"] = np.where(
                    agg["hour_band"] == "Night",
                    agg["store_night_cost"].fillna(agg["night_store_cost"]),
                    0.0,
                )
            else:
                agg["night_store_cost"] = agg["store_night_cost"].fillna(agg["night_store_cost"])
            agg = agg.drop(columns=["store_night_cost"])

    agg["aov"] = agg["gmv"] / agg["orders"]
    agg["discount_per_order"] = agg["discounts"] / agg["orders"]
    agg["delivery_fee_per_order"] = agg["delivery_fee"] / agg["orders"]
    agg["net_revenue_per_order"] = agg["net_revenue"] / agg["orders"]
    agg["rider_cost_per_order"] = agg["rider_cost"] / agg["orders"]
    agg["packaging_cost_per_order"] = agg["packaging_cost"] / agg["orders"]
    agg["store_cost_per_order"] = agg["night_store_cost"] / agg["orders"]
    agg["cm_before_store_per_order"] = agg["cm_before_store"] / agg["orders"]
    agg["contribution_margin"] = agg["cm_before_store"] - agg["night_store_cost"]
    agg["cm_per_order"] = agg["contribution_margin"] / agg["orders"]
    agg["on_time_pct"] = 100.0 * agg["on_time_orders"] / agg["orders"]
    agg["refund_rate_pct"] = np.where(agg["gmv"] > 0, 100.0 * agg["refund_amount"] / agg["gmv"], 0.0)
    return agg


def compute_weekly_summary(delivered: pd.DataFrame, store_nights: pd.DataFrame) -> pd.DataFrame:
    """Weekly metrics across all 16 weeks (split by Night/Day)."""
    return unit_economics_breakdown(
        delivered,
        group_cols=["week_num", "hour_band"],
        store_nights=store_nights,
        use_full_store_nights_when_grouped_by=["week_num"],
    ).sort_values(["week_num", "hour_band"])


def compute_city_night_vs_day(delivered_sl: pd.DataFrame, store_nights: pd.DataFrame) -> pd.DataFrame:
    """City-level Night vs Day unit economics since launch (guaranteed full store-night cost)."""
    return unit_economics_breakdown(
        delivered_sl,
        group_cols=["city", "hour_band"],
        store_nights=store_nights,
        use_full_store_nights_when_grouped_by=["city"],
    ).sort_values(["city", "hour_band"])


def compute_hourly_economics(delivered_sl: pd.DataFrame) -> pd.DataFrame:
    """Hour-by-hour (0..23 IST) profitability metrics since launch."""
    return unit_economics_breakdown(delivered_sl, group_cols=["hour_ist", "hour_band"]).sort_values("hour_ist")


def compute_breakeven_analysis(delivered_sl: pd.DataFrame, store_nights: pd.DataFrame, cost_sheet: dict) -> Dict[str, Any]:
    """Compute break-even AOV and break-even orders per store-night for night operations."""
    night = delivered_sl[delivered_sl["is_night"]]
    n_orders = len(night)
    total_store_nights = len(store_nights)
    orders_per_sn = n_orders / total_store_nights if total_store_nights else 0.0

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg = float(cost_sheet["packaging_cost_per_order"])
    sn_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    avg_rider = float(night["rider_cost"].mean())
    avg_fee = float(night["delivery_fee"].mean())
    avg_disc = float(night["discount"].mean())
    avg_gmv = float(night["gmv"].mean())
    avg_store_alloc = sn_cost / orders_per_sn if orders_per_sn else 0.0

    # Break-even AOV at CURRENT order volume, delivery fee, and discount
    # gm_rate * (AOV - avg_disc) + avg_fee - avg_rider - pkg - avg_store_alloc = 0
    be_aov_total = (avg_rider + pkg + avg_store_alloc - avg_fee) / gm_rate + avg_disc
    be_aov_order_level = (avg_rider + pkg - avg_fee) / gm_rate + avg_disc

    # Break-even orders per store-night at CURRENT AOV, fee, discount
    avg_cm_before_store = float(night["cm_before_store"].mean())
    be_orders_per_sn = (sn_cost / avg_cm_before_store) if avg_cm_before_store > 0 else float("inf")

    # By experiment group
    by_grp = {}
    for grp, gdf in night.groupby("experiment_group"):
        g_fee = float(gdf["delivery_fee"].mean())
        g_disc = float(gdf["discount"].mean())
        g_rider = float(gdf["rider_cost"].mean())
        g_cm_bs = float(gdf["cm_before_store"].mean())
        g_be_aov_var = (g_rider + pkg - g_fee) / gm_rate + g_disc
        g_be_aov_full = (g_rider + pkg + avg_store_alloc - g_fee) / gm_rate + g_disc
        g_be_orders = (sn_cost / g_cm_bs) if g_cm_bs > 0 else float("inf")
        by_grp[grp] = {
            "orders": int(len(gdf)),
            "avg_gmv": float(gdf["gmv"].mean()),
            "avg_fee": g_fee,
            "avg_discount": g_disc,
            "avg_cm_before_store": g_cm_bs,
            "avg_store_alloc": avg_store_alloc,
            "avg_cm_full": g_cm_bs - avg_store_alloc,
            "breakeven_aov_variable_only": g_be_aov_var,
            "breakeven_aov_fully_allocated": g_be_aov_full,
            "breakeven_orders_per_store_night": g_be_orders,
        }

    # City-level break-even
    city_rows = []
    for city, cdf in night.groupby("city"):
        c_sn = int((store_nights["city"] == city).sum())
        c_opsn = len(cdf) / c_sn if c_sn else 0.0
        c_store_alloc = sn_cost / c_opsn if c_opsn else 0.0
        c_cm_bs = float(cdf["cm_before_store"].mean())
        c_fee = float(cdf["delivery_fee"].mean())
        c_disc = float(cdf["discount"].mean())
        c_rider = float(cdf["rider_cost"].mean())
        city_rows.append({
            "city": city,
            "orders": int(len(cdf)),
            "store_nights": c_sn,
            "orders_per_store_night": c_opsn,
            "avg_aov": float(cdf["gmv"].mean()),
            "cm_before_store_per_order": c_cm_bs,
            "store_cost_per_order": c_store_alloc,
            "cm_per_order": c_cm_bs - c_store_alloc,
            "breakeven_aov_full": (c_rider + pkg + c_store_alloc - c_fee) / gm_rate + c_disc,
            "breakeven_orders_per_sn": (sn_cost / c_cm_bs) if c_cm_bs > 0 else float("inf"),
        })

    return {
        "overall": {
            "orders": int(n_orders),
            "store_nights": int(total_store_nights),
            "orders_per_store_night": orders_per_sn,
            "avg_gmv": avg_gmv,
            "avg_fee": avg_fee,
            "avg_discount": avg_disc,
            "avg_rider": avg_rider,
            "pkg_cost": pkg,
            "avg_store_alloc": avg_store_alloc,
            "avg_cm_before_store": avg_cm_before_store,
            "avg_cm_full": avg_cm_before_store - avg_store_alloc,
            "breakeven_aov_order_level": be_aov_order_level,
            "breakeven_aov_fully_allocated": be_aov_total,
            "breakeven_orders_per_store_night": be_orders_per_sn,
        },
        "by_experiment_group": by_grp,
        "by_city": city_rows,
    }
