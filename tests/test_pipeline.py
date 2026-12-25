"""Automated test suite validating every data-cleaning, financial, and analytical invariant."""

import pandas as pd
import numpy as np
import pytest

from src.cleaning.pipeline import (
    classify_hour_band,
    convert_timestamps_to_ist,
    normalize_city,
)
from src.analytics.core import apply_filters, compute_kpis, load_processed_data
from src.analytics.questions import answer_all_12_questions
from src.experiments.analysis import analyze_experiment
from src.forecasting.demand import run_demand_forecast
from src.database.db import ensure_database, run_sql


@pytest.fixture(scope="module")
def data():
    return load_processed_data()


def test_city_normalization():
    s = pd.Series(["Bengaluru", "bengaluru ", "Bangalore", "BLR", "Bombay", "mumbai", "Gurgaon", "Hyd", "hyderabad "])
    out = normalize_city(s)
    assert out.tolist() == [
        "Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru",
        "Mumbai", "Mumbai", "Gurugram", "Hyderabad", "Hyderabad",
    ]


def test_timestamp_utc_to_ist_and_no_double_shift():
    sample = pd.DataFrame({
        "source_system": ["legacy_pos", "app", "legacy_pos"],
        "created_at": ["2026-10-01T18:30:00Z", "2026-10-02 00:00:00", "2026-10-01T22:29:59Z"],
    })
    out, is_utc = convert_timestamps_to_ist(sample)
    assert is_utc.tolist() == [True, False, True]
    # 18:30 UTC == 00:00 IST next day (Night)
    assert out.loc[0, "created_at_ist"].hour == 0
    assert out.loc[0, "created_at_ist"].day == 2
    # app timestamp NOT shifted
    assert out.loc[1, "created_at_ist"].hour == 0
    assert out.loc[1, "created_at_ist"].day == 2
    # 22:29:59 UTC == 03:59:59 IST next day (Night)
    assert out.loc[2, "created_at_ist"].hour == 3
    assert out.loc[2, "created_at_ist"].minute == 59


def test_night_day_boundary_classification():
    hours = pd.Series([0, 1, 2, 3, 4, 5, 12, 22, 23])
    bands = classify_hour_band(hours).tolist()
    assert bands == ["Night", "Night", "Night", "Night", "Day", "Day", "Day", "Day", "Day"]


def test_no_duplicates_or_test_orders_in_delivered(data):
    d = data["delivered"]
    assert d["order_id"].nunique() == len(d)
    assert (d["is_test"] == False).all()
    assert not (d["customer_id"] == "C_TEST_QA").any()
    assert (d["status"] == "DELIVERED").all()
    assert (d["gmv"] > 0).all()
    assert (d["discount"] <= d["gmv"]).all()


def test_refunds_not_in_delivered_and_properly_linked(data):
    d = data["delivered"]
    r = data["refunds"]
    assert not d["order_id"].str.endswith("-R").any()
    assert r["order_id"].str.endswith("-R").all()
    assert (r["gmv"] < 0).all()
    assert np.isclose(d["refund_amount"].sum(), r["refund_amount_abs"].sum(), atol=0.01)


def test_night_interval_strictly_00_to_04_ist(data):
    d = data["delivered"]
    assert d.loc[d["is_night"], "hour_ist"].isin([0, 1, 2, 3]).all()
    assert (~d.loc[~d["is_night"], "hour_ist"].isin([0, 1, 2, 3])).all()


def test_store_night_cost_exact_reconciliation(data):
    d = data["delivered"]
    sn = data["store_nights"]
    expected = len(sn) * 2300.0
    assert np.isclose(sn["store_night_cost"].sum(), expected, atol=0.01)
    assert np.isclose(d["allocated_night_store_cost"].sum(), expected, atol=0.01)


def test_zero_order_store_nights_included_in_kpi():
    """Synthetic test proving zero-order store-nights are NEVER dropped by compute_kpis()."""
    df = pd.DataFrame({
        "order_id": ["O1"],
        "customer_id": ["C1"],
        "city": ["Bengaluru"],
        "hour_band": ["Night"],
        "week_num": [9],
        "gmv": [500.0],
        "discount": [0.0],
        "delivery_fee": [25.0],
        "refund_amount": [0.0],
        "net_gmv": [500.0],
        "gross_margin_goods": [110.0],
        "net_revenue": [135.0],
        "rider_cost": [58.0],
        "packaging_cost": [7.0],
        "cm_before_store": [70.0],
        "allocated_night_store_cost": [2300.0],
        "contribution_margin": [-2230.0],
        "is_on_time": [True],
        "delivered_minutes": [12.0],
        "promised_minutes": [15.0],
    })
    sn = pd.DataFrame({
        "store_id": ["S1", "S2"],  # S2 has ZERO orders!
        "city": ["Bengaluru", "Bengaluru"],
        "week_num": [9, 9],
        "night_orders": [1, 0],
        "store_night_cost": [2300.0, 2300.0],
    })
    k = compute_kpis(df, store_nights=sn, use_unallocated_store_cost=True)
    assert k["night_store_cost"] == 4600.0
    assert k["contribution_margin"] == 70.0 - 4600.0
    assert k["cm_per_order"] == -4530.0


def test_contribution_margin_formula(data):
    d = data["delivered"]
    expected_net_rev = 0.22 * (d["gmv"] - d["discount"]) + d["delivery_fee"]
    expected_cm_bs = expected_net_rev - d["rider_cost"] - 7.0
    expected_cm = expected_cm_bs - d["allocated_night_store_cost"]
    assert np.allclose(d["net_revenue"], expected_net_rev, atol=1e-6)
    assert np.allclose(d["cm_before_store"], expected_cm_bs, atol=1e-6)
    assert np.allclose(d["contribution_margin"], expected_cm, atol=1e-6)


def test_filters_consistency(data):
    d = data["delivered"]
    sub = apply_filters(d, cities=["Mumbai"], hour_bands=["Night"], weeks=[9, 10], since_launch_only=True)
    assert (sub["city"] == "Mumbai").all()
    assert (sub["hour_band"] == "Night").all()
    assert sub["week_num"].isin([9, 10]).all()
    assert sub["since_launch"].all()


def test_all_12_questions_and_sql_reconcile(data):
    engine = ensure_database()
    qs = answer_all_12_questions(data)
    assert len(qs) == 12
    q_map = {q["number"]: q for q in qs}

    sql_q1 = int(run_sql("SELECT COUNT(*) AS n FROM delivered_orders", engine=engine)["n"].iloc[0])
    assert q_map[1]["numeric"]["delivered_orders"] == sql_q1

    sql_q3 = run_sql(
        "SELECT SUM(CASE WHEN hour_band='Night' THEN 1 ELSE 0 END) AS night_n, COUNT(*) AS tot FROM delivered_orders WHERE since_launch=1",
        engine=engine,
    ).iloc[0]
    assert q_map[3]["numeric"]["night_orders"] == int(sql_q3["night_n"])
    assert q_map[3]["numeric"]["total_orders"] == int(sql_q3["tot"])

    sql_q8 = run_sql(
        "WITH c AS (SELECT customer_id, COUNT(*) AS n FROM delivered_orders WHERE since_launch=1 AND hour_band='Night' GROUP BY customer_id) "
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS rep FROM c",
        engine=engine,
    ).iloc[0]
    assert q_map[8]["numeric"]["night_customers"] == int(sql_q8["tot"])
    assert q_map[8]["numeric"]["repeat_night_customers"] == int(sql_q8["rep"])


def test_experiment_integrity(data):
    res = analyze_experiment(data["delivered"], data["customers"], data["experiment"], data["store_nights"])
    b = res["balance_checks"]
    assert b["total_assigned_users"] == 42000
    assert b["duplicate_assignments"] == 0
    assert b["missing_assignments"] == 0
    assert len(res["metrics_table"]) == 8


def test_forecast_produces_28_days_and_4_weeks(data):
    fc = run_demand_forecast(data["delivered"])
    assert len(fc["total"]["daily_forecast"]) == 28
    assert len(fc["total"]["weekly_forecast"]) == 4
    assert len(fc["cities"]) == 4
