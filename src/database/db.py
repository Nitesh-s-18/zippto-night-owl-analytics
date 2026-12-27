"""SQLAlchemy database builder (SQLite local store + PostgreSQL-compatible SQL queries)."""

from typing import Any, Dict
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from src.config import DB_PATH, PROCESSED_DIR, ensure_dirs
from src.utils.secrets import get_config_value


def get_engine(db_url: str | None = None) -> Engine:
    """Return a SQLAlchemy engine.

    Uses `DATABASE_URL` environment variable or Streamlit secret if configured
    (e.g. PostgreSQL), otherwise defaults to local SQLite at
    `data/processed/zippto_night_owl.db`. No credentials are hardcoded.
    """
    ensure_dirs()
    env_url = get_config_value("DATABASE_URL", "")
    url = db_url or env_url or f"sqlite:///{DB_PATH.as_posix()}"
    try:
        return create_engine(url, future=True)
    except SQLAlchemyError as exc:
        raise RuntimeError(
            f"Failed to initialize database engine. Check DATABASE_URL configuration. Details: {exc}"
        ) from exc


def ensure_database(db_url: str | None = None) -> Engine:
    """Ensure the SQLite database exists and is populated when running without PostgreSQL."""
    env_url = get_config_value("DATABASE_URL", "")
    if db_url or env_url:
        return get_engine(db_url or env_url)
    if not DB_PATH.exists():
        from src.analytics.core import load_processed_data
        cleaned = load_processed_data(PROCESSED_DIR)
        return build_database(cleaned)
    return get_engine()


def build_database(cleaned: Dict[str, Any], db_url: str | None = None) -> Engine:
    """Persist cleaned and dimension tables into the SQLAlchemy database."""
    engine = get_engine(db_url)

    delivered_db = cleaned["delivered"].drop(columns=["created_at_ist"], errors="ignore").copy()
    delivered_db = delivered_db.rename(columns={"created_at_ist_str": "created_at_ist"})

    refunds_db = cleaned["refunds"].drop(
        columns=["created_at_ist", "orig_created_at_ist"], errors="ignore"
    ).copy()
    refunds_db = refunds_db.rename(
        columns={
            "created_at_ist_str": "created_at_ist",
            "orig_created_at_ist_str": "orig_created_at_ist",
        }
    )

    cancelled_db = cleaned["cancelled"].drop(columns=["created_at_ist"], errors="ignore").copy()
    cancelled_db = cancelled_db.rename(columns={"created_at_ist_str": "created_at_ist"})

    # Convert booleans to int for universal SQLite/PostgreSQL portability? Keep bool; SQLAlchemy maps cleanly.
    table_map = {
        "customers": cleaned["customers"],
        "stores": cleaned["stores"],
        "riders": cleaned["riders"],
        "experiment_assignment": cleaned["experiment"],
        "cost_rider_by_hour": cleaned["rider_costs"],
        "delivered_orders": delivered_db,
        "refunds": refunds_db,
        "cancelled_orders": cancelled_db,
        "store_nights": cleaned["store_nights"],
    }

    with engine.begin() as conn:
        for name, df in table_map.items():
            df.to_sql(name, con=conn, if_exists="replace", index=False, chunksize=5000)

        # Helpful analytical indexes
        index_stmts = [
            "CREATE INDEX IF NOT EXISTS idx_deliv_order_id ON delivered_orders(order_id)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_cust_id ON delivered_orders(customer_id)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_city ON delivered_orders(city)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_launch_band ON delivered_orders(since_launch, hour_band)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_week ON delivered_orders(week_num)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_store_date ON delivered_orders(store_id, order_date)",
            "CREATE INDEX IF NOT EXISTS idx_ref_base_id ON refunds(base_order_id)",
            "CREATE INDEX IF NOT EXISTS idx_sn_store_date ON store_nights(store_id, order_date)",
        ]
        for stmt in index_stmts:
            conn.execute(text(stmt))

    return engine


def run_sql(sql_query: str, engine: Engine | None = None) -> pd.DataFrame:
    """Execute a SQL query and return the result as a DataFrame."""
    eng = engine or get_engine()
    with eng.connect() as conn:
        return pd.read_sql_query(text(sql_query), conn)
