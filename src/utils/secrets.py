"""Centralized secret and environment-variable lookup.

Checks process environment variables first (local `.env` / CI / container env),
then falls back safely to Streamlit Cloud `st.secrets` when available.
"""

import os


def get_config_value(key: str, default: str = "") -> str:
    """Safely retrieve a configuration value without crashing outside Streamlit."""
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default
