"""View 9: Bonus Module 3 — Grounded AI Data Assistant."""

import pandas as pd
import streamlit as st

from src.ai.assistant import ask_data_assistant, build_grounded_context
from src.utils.secrets import get_config_value
from dashboard.styles.theme import page_header


@st.cache_data(show_spinner=False)
def _cached_context(_data_sig: str, _data: dict):
    return build_grounded_context(_data)


def render(data: dict, df_filt: pd.DataFrame, filters: dict) -> None:
    page_header(
        "Ask the Data — Grounded AI Assistant",
        "Ask business questions in plain English. Every figure is retrieved live from Zippto's verified SQL/Python analytical layer — zero fabricated metrics.",
    )

    api_key = get_config_value("GEMINI_API_KEY", "")
    if api_key:
        st.success("Connected to **Gemini API** (strictly grounded in verified JSON metrics; auto-falls back if API is unavailable).")
    else:
        st.info(
            "**Deterministic Grounded Engine active** (no `GEMINI_API_KEY` configured in environment or Streamlit Secrets). "
            "Every response is generated directly from live verified calculations without needing external credentials. "
            "Optionally add `GEMINI_API_KEY` in **Streamlit Cloud → App settings → Secrets** to enable Gemini synthesis."
        )

    data_sig = f"{data['dq_summary']['delivered_orders_clean']}-{data['dq_summary']['total_store_nights']}"
    ctx = _cached_context(data_sig, data)

    st.markdown("<div class='section-title'>Quick Analytical Prompts</div>", unsafe_allow_html=True)
    presets = [
        "Why are night orders losing money?",
        "Which city is most profitable at night?",
        "What is the impact of free delivery?",
        "Which hour has the highest contribution margin?",
        "Are night customers more active during daytime?",
        "What should the CFO do?",
        "What is the 4-week night demand forecast?",
        "What data-quality issues were cleaned?",
    ]
    p_cols = st.columns(4)
    clicked_prompt = None
    for idx, p in enumerate(presets):
        if p_cols[idx % 4].button(p, key=f"preset_{idx}", width='stretch'):
            clicked_prompt = p

    if "ai_chat_history" not in st.session_state:
        st.session_state.ai_chat_history = []

    user_q = st.chat_input("Ask a question about Zippto Night Owl data...")
    active_q = clicked_prompt or user_q

    if active_q:
        try:
            res = ask_data_assistant(active_q, ctx, api_key=api_key)
        except Exception as exc:
            st.warning(f"AI Assistant encountered an unexpected issue ({type(exc).__name__}). Showing deterministic error guidance.")
            res = {
                "mode": "Error Guard",
                "answer": f"Unable to process the query right now: `{exc}`. Please try one of the quick analytical prompts above.",
                "metrics": [],
                "methodology": "Graceful runtime error handling.",
            }
        st.session_state.ai_chat_history.append({"q": active_q, "res": res})

    # Display chat history (newest at bottom)
    for item in st.session_state.ai_chat_history:
        with st.chat_message("user"):
            st.markdown(item["q"])
        with st.chat_message("assistant"):
            res = item["res"]
            st.caption(f"Engine: `{res['mode']}`")
            st.markdown(res["answer"])
            if res.get("metrics"):
                mc = st.columns(len(res["metrics"]))
                for i, m in enumerate(res["metrics"]):
                    mc[i].metric(m["label"], m["value"])
            if res.get("methodology"):
                st.caption(f"Methodology: {res['methodology']}")
