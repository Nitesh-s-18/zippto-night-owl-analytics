"""Isolated Gemini API client for grounded natural-language synthesis."""

import json
from typing import Any, Dict, Optional

from src.utils.secrets import get_config_value

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"
MAX_CONTEXT_CHARS = 28000


def build_grounded_prompt(question: str, grounded_context: Dict[str, Any]) -> str:
    """Build strict anti-hallucination prompt embedding verified metrics JSON."""
    compact_facts = json.dumps(grounded_context, indent=None, default=str)[:MAX_CONTEXT_CHARS]
    return (
        "You are Zippto Night Owl's grounded Business Intelligence Analyst.\n"
        "RULES:\n"
        "1. Answer ONLY using the exact JSON metrics provided below. NEVER invent, estimate, or round away important numbers.\n"
        "2. If the JSON does not contain enough data to answer, clearly state that the data is insufficient.\n"
        "3. Format cleanly in Markdown with bullet points and exact INR (₹) / percentage figures.\n"
        "4. Briefly cite the calculation/source methodology at the end.\n"
        "5. Distinguish correlation from causation whenever discussing cross-day cohort analysis.\n\n"
        f"VERIFIED METRICS JSON:\n{compact_facts}\n\n"
        f"USER QUESTION: {question}"
    )


def query_gemini(
    question: str,
    grounded_context: Dict[str, Any],
    api_key: str,
    model_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Call Gemini with verified metrics context. Returns None when output is empty."""
    import google.generativeai as genai

    genai.configure(api_key=api_key)
    resolved_model = model_name or get_config_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    model = genai.GenerativeModel(resolved_model)

    resp = model.generate_content(build_grounded_prompt(question, grounded_context))
    text = getattr(resp, "text", "").strip()
    if not text:
        return None

    return {
        "mode": f"Gemini API ({resolved_model}) — Grounded",
        "answer": text,
        "metrics": [],
        "methodology": "LLM response strictly grounded in verified JSON metrics from `src/analytics/`.",
    }
