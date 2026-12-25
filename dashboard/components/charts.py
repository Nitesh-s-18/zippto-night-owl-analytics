"""Consistent Plotly styling helpers for enterprise BI charts."""

import plotly.graph_objects as go

PALETTE = {
    "navy": "#0F172A",
    "blue": "#2563EB",
    "sky": "#38BDF8",
    "teal": "#0D9488",
    "green": "#059669",
    "amber": "#D97706",
    "red": "#DC2626",
    "slate": "#64748B",
    "night": "#1E3A8A",
    "day": "#0EA5E9",
    "fd": "#2563EB",
    "ctrl": "#64748B",
}

CITY_COLORS = {
    "Bengaluru": "#2563EB",
    "Mumbai": "#0D9488",
    "Gurugram": "#D97706",
    "Hyderabad": "#7C3AED",
}


def style_fig(fig: go.Figure, title: str = "", height: int = 360, yaxis_title: str = "", xaxis_title: str = "") -> go.Figure:
    """Apply clean corporate styling to any Plotly figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#0F172A", family="Inter, sans-serif"), x=0.01) if title else None,
        height=height,
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        margin=dict(l=18, r=18, t=44 if title else 20, b=20),
        font=dict(family="Inter, sans-serif", size=12, color="#334155"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, font=dict(size=11)),
        hovermode="x unified",
        xaxis=dict(title=xaxis_title, showgrid=False, linecolor="#CBD5E1"),
        yaxis=dict(title=yaxis_title, gridcolor="#F1F5F9", zerolinecolor="#CBD5E1"),
    )
    return fig


def fmt_inr(val: float, decimals: int = 0) -> str:
    """Format INR currency compactly or full."""
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v/1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v/1e5:.2f} L"
    return f"{sign}₹{v:,.{decimals}f}"


def fmt_inr_exact(val: float, decimals: int = 2) -> str:
    sign = "-" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{decimals}f}"
