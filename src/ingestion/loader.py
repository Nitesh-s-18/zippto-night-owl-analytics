"""Raw dataset ingestion module with explicit dtypes (never mutates raw files)."""

from pathlib import Path
from typing import Dict
import pandas as pd

from src.config import RAW_DIR, load_cost_sheet


def load_raw_tables(raw_dir: Path = RAW_DIR) -> Dict[str, pd.DataFrame]:
    """Load all raw CSV tables preserving original strings for rigorous auditing."""
    orders = pd.read_csv(
        raw_dir / "orders.csv",
        dtype={
            "order_id": str,
            "customer_id": str,
            "store_id": str,
            "rider_id": str,
            "city": str,
            "created_at": str,
            "source_system": str,
            "status": str,
            "promo_code": str,
            "gmv": float,
            "discount": float,
            "delivery_fee": float,
            "promised_minutes": "int64",
            "delivered_minutes": float,
            "is_test": bool,
        },
        keep_default_na=True,
    )
    customers = pd.read_csv(
        raw_dir / "customers.csv",
        dtype={"customer_id": str, "city": str, "signup_date": str},
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv",
        dtype={"store_id": str, "city": str, "night_enabled": bool},
    )
    riders = pd.read_csv(
        raw_dir / "riders.csv",
        dtype={"rider_id": str, "city": str},
    )
    experiment = pd.read_csv(
        raw_dir / "experiment_assignment.csv",
        dtype={"customer_id": str, "experiment_group": str, "assigned_at": str},
    )
    rider_costs = pd.read_csv(
        raw_dir / "cost_rider_by_hour.csv",
        dtype={"hour": "int64", "rider_cost_per_order": float},
    )
    return {
        "orders": orders,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment": experiment,
        "rider_costs": rider_costs,
        "cost_sheet": load_cost_sheet(raw_dir),
    }
