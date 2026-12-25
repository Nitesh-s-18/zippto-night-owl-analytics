"""Enterprise custom CSS theme for Zippto Night Owl BI Platform."""

import streamlit as st


ENTERPRISE_CSS = """
<style>
    /* Global Typography & Workspace */
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }

    .stApp {
        background-color: #F4F6FA;
    }

    /* Hide default Streamlit footer and reduce top gap */
    footer {visibility: hidden;}
    #MainMenu {visibility: hidden;}
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2.5rem;
        max-width: 1400px;
    }

    /* Dark Navy Enterprise Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1528 0%, #111F38 100%);
        border-right: 1px solid #1E293B;
    }
    section[data-testid="stSidebar"] * {
        color: #E2E8F0;
    }
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #FFFFFF;
    }
    section[data-testid="stSidebar"] .stRadio > div {
        gap: 0.25rem;
    }
    section[data-testid="stSidebar"] .stRadio label {
        padding: 0.52rem 0.75rem;
        border-radius: 8px;
        transition: background-color 0.15s ease;
        font-size: 0.9rem;
        font-weight: 500;
        cursor: pointer;
    }
    section[data-testid="stSidebar"] .stRadio label:hover {
        background-color: rgba(59, 130, 246, 0.15);
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] > div {
        background-color: #162642;
        border-color: #263B5E;
        color: #FFFFFF;
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] span {
        color: #F1F5F9;
    }

    /* Brand Header in Sidebar */
    .sidebar-brand {
        padding: 0.4rem 0.2rem 0.85rem 0.2rem;
        border-bottom: 1px solid rgba(148, 163, 184, 0.2);
        margin-bottom: 0.9rem;
    }
    .sidebar-brand-title {
        font-size: 1.15rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: #FFFFFF;
        margin: 0;
    }
    .sidebar-brand-sub {
        font-size: 0.72rem;
        color: #93C5FD;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-top: 2px;
    }

    /* Page Hero Banner */
    .page-header {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #1E3A8A;
        border-radius: 12px;
        padding: 1.1rem 1.4rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }
    .page-header h1 {
        font-size: 1.55rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 0.2rem 0;
    }
    .page-header p {
        font-size: 0.9rem;
        color: #475569;
        margin: 0;
    }

    /* Enterprise KPI Cards */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        height: 100%;
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #64748B;
        margin-bottom: 0.35rem;
    }
    .kpi-value {
        font-size: 1.55rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.15;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #64748B;
        margin-top: 0.35rem;
    }
    .kpi-pos { color: #059669; font-weight: 600; }
    .kpi-neg { color: #DC2626; font-weight: 600; }
    .kpi-warn { color: #D97706; font-weight: 600; }

    /* Callout / Insight Boxes */
    .insight-box {
        background: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-left: 4px solid #2563EB;
        border-radius: 10px;
        padding: 0.85rem 1.1rem;
        color: #1E3A8A;
        font-size: 0.88rem;
        margin: 0.6rem 0 1rem 0;
    }
    .warn-box {
        background: #FEF2F2;
        border: 1px solid #FECACA;
        border-left: 4px solid #DC2626;
        border-radius: 10px;
        padding: 0.85rem 1.1rem;
        color: #7F1D1D;
        font-size: 0.88rem;
        margin: 0.6rem 0 1rem 0;
    }
    .success-box {
        background: #ECFDF5;
        border: 1px solid #A7F3D0;
        border-left: 4px solid #059669;
        border-radius: 10px;
        padding: 0.85rem 1.1rem;
        color: #065F46;
        font-size: 0.88rem;
        margin: 0.6rem 0 1rem 0;
    }

    /* Section Card Wrapper */
    .section-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0F172A;
        margin: 1rem 0 0.55rem 0;
        padding-bottom: 0.3rem;
        border-bottom: 1px solid #E2E8F0;
    }

    /* Badge pills */
    .badge-pass {
        display: inline-block;
        background: #DCFCE7;
        color: #166534;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
    }
    .badge-alert {
        display: inline-block;
        background: #FEE2E2;
        color: #991B1B;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
    }
</style>
"""


def inject_theme() -> None:
    st.markdown(ENTERPRISE_CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="page-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, sub: str = "", tone: str = "neutral") -> None:
    sub_cls = {"pos": "kpi-pos", "neg": "kpi-neg", "warn": "kpi-warn"}.get(tone, "kpi-sub")
    val_style = ""
    if tone == "neg":
        val_style = "style='color:#B91C1C;'"
    elif tone == "pos":
        val_style = "style='color:#047857;'"
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value" {val_style}>{value}</div>
            <div class="{sub_cls}">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
