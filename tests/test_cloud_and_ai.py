"""Expanded validation tests: SQL reconciliation (Q2/Q4/Q5/Q6/Q7/Q9/Q12),
fresh-cloud deployment fallback, unbiased cross-day cohorts, and grounded AI assistant."""

import shutil
from pathlib import Path
import numpy as np
import pytest

from src.analytics.core import load_processed_data
from src.analytics.cross_day import analyze_cross_day_behaviour
from src.analytics.questions import answer_all_12_questions
from src.ai.assistant import ask_data_assistant, build_grounded_context
from src.database.db import ensure_database, run_sql


@pytest.fixture(scope="module")
def data():
    return load_processed_data()


@pytest.fixture(scope="module")
def engine():
    return ensure_database()


@pytest.fixture(scope="module")
def q_map(data):
    return {q["number"]: q for q in answer_all_12_questions(data)}


@pytest.fixture(scope="module")
def ai_context(data):
    return build_grounded_context(data)


def test_sql_reconciles_q2_q4_q5_q6_q7_q9_q12(engine, q_map):
    # Q2: Net GMV ranked by city
    sql_q2 = run_sql(
        "SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv FROM delivered_orders "
        "WHERE since_launch = 1 GROUP BY city ORDER BY net_gmv DESC",
        engine=engine,
    )
    py_q2 = q_map[2]["numeric"]
    assert sql_q2["city"].tolist() == [r["city"] for r in py_q2]
    for i, row in sql_q2.iterrows():
        assert np.isclose(float(row["net_gmv"]), float(py_q2[i]["net_gmv"]), atol=0.05)

    # Q4 & Q5 & Q9: AOV, On-time %, Refund rate by hour_band
    sql_band = run_sql(
        "SELECT hour_band, AVG(gmv) AS aov, 100.0 * AVG(is_on_time) AS ot_pct, "
        "100.0 * SUM(refund_amount) / SUM(gmv) AS ref_pct "
        "FROM delivered_orders WHERE since_launch = 1 GROUP BY hour_band",
        engine=engine,
    ).set_index("hour_band")
    assert np.isclose(sql_band.loc["Night", "aov"], q_map[4]["numeric"]["night_aov"], atol=0.02)
    assert np.isclose(sql_band.loc["Day", "aov"], q_map[4]["numeric"]["day_aov"], atol=0.02)
    assert np.isclose(sql_band.loc["Night", "ot_pct"], q_map[5]["numeric"]["night_on_time_pct"], atol=0.02)
    assert np.isclose(sql_band.loc["Day", "ot_pct"], q_map[5]["numeric"]["day_on_time_pct"], atol=0.02)
    assert np.isclose(sql_band.loc["Night", "ref_pct"], q_map[9]["numeric"]["night_refund_rate_pct"], atol=0.02)
    assert np.isclose(sql_band.loc["Day", "ref_pct"], q_map[9]["numeric"]["day_refund_rate_pct"], atol=0.02)

    # Q6: Contribution margin per order (full store-nights)
    sql_q6 = run_sql(
        "WITH sc AS (SELECT SUM(store_night_cost) AS tot FROM store_nights) "
        "SELECT o.hour_band, (SUM(o.cm_before_store) - CASE WHEN o.hour_band='Night' THEN (SELECT tot FROM sc) ELSE 0 END) / COUNT(*) AS cmo "
        "FROM delivered_orders o WHERE o.since_launch = 1 GROUP BY o.hour_band",
        engine=engine,
    ).set_index("hour_band")
    assert np.isclose(sql_q6.loc["Night", "cmo"], q_map[6]["numeric"]["night_cm_per_order"], atol=0.02)
    assert np.isclose(sql_q6.loc["Day", "cmo"], q_map[6]["numeric"]["day_cm_per_order"], atol=0.02)

    # Q7: Worst city CM per night order
    sql_q7 = run_sql(
        "WITH csc AS (SELECT city, SUM(store_night_cost) AS tot FROM store_nights GROUP BY city) "
        "SELECT o.city, (SUM(o.cm_before_store) - csc.tot) / COUNT(*) AS cmo "
        "FROM delivered_orders o JOIN csc ON o.city = csc.city "
        "WHERE o.since_launch = 1 AND o.hour_band = 'Night' GROUP BY o.city, csc.tot ORDER BY cmo ASC",
        engine=engine,
    )
    assert sql_q7.iloc[0]["city"] == "Hyderabad"
    assert np.isclose(sql_q7.iloc[0]["cmo"], q_map[7]["numeric"][0]["cm_per_order"], atol=0.02)

    # Q12: Experiment night orders per assigned user
    # Pre-aggregated CTE avoids SQLite's 42,000 x 29,343 nested-loop scan
    # while preserving exact ITT treatment/control denominators and totals.
    sql_q12 = run_sql(
        "WITH night_cnt AS ("
        "    SELECT customer_id, COUNT(order_id) AS n_orders "
        "    FROM delivered_orders "
        "    WHERE since_launch = 1 AND hour_band = 'Night' "
        "    GROUP BY customer_id"
        ") "
        "SELECT ea.experiment_group, "
        "       COUNT(ea.customer_id) AS users, "
        "       COALESCE(SUM(nc.n_orders), 0) AS orders "
        "FROM experiment_assignment ea "
        "LEFT JOIN night_cnt nc ON ea.customer_id = nc.customer_id "
        "GROUP BY ea.experiment_group",
        engine=engine,
    ).set_index("experiment_group")
    assert int(sql_q12.loc["free_delivery", "orders"]) == q_map[12]["numeric"]["free_delivery_orders"]
    assert int(sql_q12.loc["control", "orders"]) == q_map[12]["numeric"]["control_orders"]
    assert int(sql_q12.loc["free_delivery", "users"]) == q_map[12]["numeric"]["free_delivery_users"]
    assert int(sql_q12.loc["control", "users"]) == q_map[12]["numeric"]["control_users"]


def test_fresh_cloud_loads_without_processed_csvs(tmp_path: Path):
    """Simulate a fresh Streamlit Cloud clone containing only git-tracked processed assets."""
    tracked_files = [
        "delivered_orders_clean.parquet",
        "refunds_clean.parquet",
        "cancelled_orders_clean.parquet",
        "store_nights.parquet",
        "data_quality_report.json",
    ]
    src_dir = Path("data/processed")
    for fn in tracked_files:
        shutil.copy2(src_dir / fn, tmp_path / fn)

    loaded = load_processed_data(tmp_path)
    assert len(loaded["delivered"]) == 316981
    assert len(loaded["customers"]) == 42000
    assert len(loaded["stores"]) == 28
    assert len(loaded["riders"]) == 240
    assert len(loaded["experiment"]) == 42000
    assert len(loaded["rider_costs"]) == 24


def test_load_processed_data_raises_clear_error_when_missing(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Missing processed runtime files"):
        load_processed_data(tmp_path)


def test_cross_day_cohort_uses_unbiased_pre_launch_base(data):
    res = analyze_cross_day_behaviour(data["delivered"], data["customers"])
    summ = res["cohort_summary"].set_index("cohort")
    # Every evaluated user must be active pre-launch (so zeroes post-launch are never asymmetrically excluded)
    assert res["night_only_customers"] > 0
    assert not res["true_spillover_detected"]
    assert res["tests"]["did_p_value"] > 0.05
    assert abs(summ.loc["Night-Active", "post_day_orders_per_cust"] - summ.loc["Day-Only", "post_day_orders_per_cust"]) < 0.05


@pytest.mark.parametrize(
    "prompt,expected_substring",
    [
        ("Why are night orders losing money?", "21.52"),
        ("Which city is most profitable at night?", "Hyderabad"),
        ("What is the impact of free delivery?", "14.85%"),
        ("Which hour has the highest contribution margin?", "IST"),
        ("Are night customers more active during daytime?", "Correlation"),
        ("What is the 4-week night demand forecast?", "Week 17"),
        ("What data-quality issues were cleaned?", "316,981"),
        ("What should the CFO do?", "RESTRUCTURE"),
    ],
)
def test_ai_assistant_grounded_intents(ai_context, prompt, expected_substring):
    res = ask_data_assistant(prompt, ai_context, api_key="")
    assert res["mode"] == "Deterministic Grounded Engine"
    assert expected_substring in res["answer"]


def test_ai_assistant_guards_empty_and_out_of_scope(ai_context):
    empty = ask_data_assistant("   ", ai_context, api_key="")
    assert "non-empty" in empty["answer"]

    oos = ask_data_assistant("What is the weather on Mars tomorrow?", ai_context, api_key="")
    assert oos["metrics"] == []
    assert "without risking fabrication" in oos["answer"]
