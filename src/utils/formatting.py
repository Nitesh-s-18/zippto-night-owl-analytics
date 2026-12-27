"""Shared currency and numeric formatting utilities for dashboard and reports."""


def fmt_inr(val: float, decimals: int = 0) -> str:
    """Format INR currency compactly (Cr / L) for KPI cards and executive summaries."""
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:.2f} L"
    return f"{sign}₹{v:,.{decimals}f}"


def fmt_inr_exact(val: float, decimals: int = 2) -> str:
    """Format INR currency with exact comma separation and fixed decimal places."""
    sign = "-" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{decimals}f}"
