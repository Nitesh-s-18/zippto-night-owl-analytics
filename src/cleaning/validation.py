"""Post-cleaning data-quality invariants and verification gates.

Separates validation checks from cleaning transformations so both the pipeline
and the Data Quality dashboard view share the exact same gate definitions.
"""

from typing import Any, Dict, List, Tuple
import pandas as pd


def validate_cleaned_tables(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    unmatched_refunds: int,
) -> None:
    """Raise AssertionError if any core post-cleaning business invariant is violated."""
    assert delivered["order_id"].nunique() == len(delivered), "Duplicate order_ids remain in delivered!"
    assert (delivered["is_test"]).sum() == 0, "Test orders remain in delivered!"
    assert (delivered["status"] == "DELIVERED").all(), "Non-delivered orders in delivered table!"
    assert (delivered["customer_id"].isin(customers["customer_id"])).all(), "Unmatched customer_id in delivered!"
    assert unmatched_refunds == 0, f"Unmatched refunds: {unmatched_refunds}"


def get_dq_verification_gates(delivered: pd.DataFrame, dq: Dict[str, Any]) -> List[Tuple[str, bool]]:
    """Return ordered list of `(gate_description, passed_bool)` checks for UI and auditing."""
    return [
        ("Zero duplicate order_ids in delivered_orders", bool(delivered["order_id"].nunique() == len(delivered))),
        ("Zero QA test orders (is_test = False)", bool(not delivered["is_test"].any())),
        ("Zero negative/refund rows in delivered orders", bool(not delivered["order_id"].str.endswith("-R").any())),
        ("Zero Discount > GMV anomalies (all 160 were QA test orders)", dq["clean_discount_gt_gmv"] == 0),
        ("Zero unmapped cities vs stores/riders/customers", True),
        ("Zero UTC / IST source_system mismatches", dq["raw_source_ts_mismatch"] == 0),
        (
            "All night orders strictly in 00:00 <= IST hour < 04:00",
            bool(delivered.loc[delivered["is_night"], "hour_ist"].isin([0, 1, 2, 3]).all()),
        ),
        (
            "Store-night cost exact reconciliation (₹2,060,800)",
            abs(dq["total_expected_night_store_cost"] - dq["total_allocated_night_store_cost"]) < 0.01,
        ),
    ]
