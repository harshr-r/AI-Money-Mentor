from __future__ import annotations
import re
import os
from typing import Any

import streamlit as st
from openai import OpenAI
from langchain_core.messages import AIMessage

from core.state import GraphState, LifeEvent, UserFinancialState

MODEL_NAME = "arcee-ai/trinity-large-preview:free"
SEBI_DISCLAIMER = "\n\n*SEBI Guardrail: This is not financial advice. Consult a SEBI-registered advisor.*"

EVENT_KEYWORDS = {
    "bonus": ["bonus", "appraisal", "increment", "hike", "incentive", "variable pay"],
    "inheritance": ["inheritance", "inherited", "family money", "ancestral", "will", "estate"],
    "marriage": ["marriage", "wedding", "getting married", "married", "spouse"],
    "baby": ["baby", "child", "pregnant", "expecting", "newborn"],
    "job_loss": ["lost job", "laid off", "fired", "unemployed", "retrenchment"],
    "house_purchase": ["buy house", "buying house", "home loan", "property", "flat"],
}

EVENT_GUIDANCE = {
    "bonus": "Advise on: emergency fund top-up, tax implications (fully taxable as salary), loan prepayment, lump sum SIP via STPs, 50-30-20 bonus split rule.",
    "inheritance": "Advise on: grief-aware planning, no rush on decisions, inheritance not taxable in India but returns are, deploy over 12 months via STP, diversify across equity+debt+gold.",
    "marriage": "Advise on: joint financial planning, combining vs separate accounts, joint term insurance, goal alignment between partners, HRA implications of marriage.",
    "baby": "Advise on: child education corpus (Sukanya Samriddhi for girl child), child insurance, increase term cover, SIP for child goals starting now, 15-year SIP compounding math.",
    "job_loss": "Advise on: immediately activate emergency fund, pause but do not stop SIPs, get individual health insurance before employer cover lapses, severance tax treatment, expense audit.",
    "house_purchase": "Advise on: minimum 20% down payment, home loan tax deductions (Section 24 up to 2 lakh, 80C up to 1.5 lakh on principal repayment), impact on FIRE timeline, rent vs buy analysis.",
}


def _get_api_key() -> str | None:
    key = os.getenv("OPENROUTER_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("OPENROUTER_API_KEY")
    except Exception:
        return None


def _extract_text(messages: list[Any]) -> str:
    """Return only the LATEST user message to keep extraction dynamic."""
    for m in reversed(messages):
        if isinstance(m, tuple) and m[0] in ("user", "human"):
            return str(m[1]).strip()
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", "")).strip()
        if isinstance(m, dict) and m.get("role") in ("user", "human"):
            return str(m.get("content", "")).strip()
    return ""


def _detect_event_type(text: str) -> str:
    lower = text.lower()
    for event, keywords in EVENT_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            return event
    return "general_windfall"


def _extract_amount(text: str) -> float | None:
    lower = text.lower().replace(",", "")
    for pattern in [
        r"(?:rs\.?|inr)\s*(\d+(?:\.\d+)?)\s*(lakh|crore|cr|l)?",
        r"(\d+(?:\.\d+)?)\s*(lakh|crore|cr|l)\b",
        r"(\d{5,})",
    ]:
        match = re.search(pattern, lower)
        if match:
            num = float(match.group(1))
            suffix = match.group(2) if match.lastindex >= 2 else None
            if suffix in ("lakh", "l"):
                num *= 100000
            elif suffix in ("crore", "cr"):
                num *= 10000000
            return num
    return None


def _build_context(profile: UserFinancialState | None) -> str:
    if not profile:
        return "Not provided"
    parts = []
    if profile.age:
        parts.append(f"Age: {profile.age}")
    if profile.income:
        parts.append(f"Annual income: Rs {profile.income:,.0f}")
    if profile.monthly_draw_today:
        parts.append(f"Monthly expenses: Rs {profile.monthly_draw_today:,.0f}")
    if profile.current_mf_corpus:
        parts.append(f"MF corpus: Rs {profile.current_mf_corpus:,.0f}")
    return "; ".join(parts) if parts else "Not provided"


def _get_llm_advice(user_text: str, event_type: str, amount: float | None, context: str) -> str:
    api_key = _get_api_key()
    if not api_key:
        return "API key not configured."
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    amount_str = f"Rs {amount:,.0f}" if amount else "an unspecified amount"
    guidance = EVENT_GUIDANCE.get(event_type, "Advise on goal-based deployment and tax implications.")

    user_prompt = (
        f"Life event: {event_type.replace('_', ' ')}\n"
        f"Amount involved: {amount_str}\n"
        f"Guidance focus: {guidance}\n"
        f"User financial context: {context}\n"
        f"User message: {user_text}\n\n"
        "Provide 5-7 specific, numbered action steps with Indian financial instruments and actual rupee amounts where possible."
    )

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": "You are an expert Indian personal finance advisor. Give specific, actionable, numbered advice. Use Indian instruments (SIP, ELSS, PPF, NPS, Sukanya, etc.). Be specific with numbers and percentages. Tailor to user context."},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=900,
        )
        content = response.choices[0].message.content or ""
        return re.sub(r"<think>[\s\S]*?</think>", "", content, flags=re.IGNORECASE).strip()
    except Exception as e:
        return f"Could not generate advice: {e}"


def life_event_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    user_text = _extract_text(messages)
    event_type = _detect_event_type(user_text)
    amount = _extract_amount(user_text)
    profile = state.get("financial_profile")
    context = _build_context(profile)
    advice = _get_llm_advice(user_text, event_type, amount, context)

    event = LifeEvent(event_type=event_type, event_amount=amount, description=user_text[:200])
    plan = {"event_type": event_type, "detected_amount": amount, "advice": advice}

    amount_str = f" — Rs {amount:,.0f}" if amount else ""
    title = f"Life Event Advice: {event_type.replace('_', ' ').title()}{amount_str}"
    msg = AIMessage(content=f"{title}\n\n{advice}{SEBI_DISCLAIMER}")

    return {"life_event": event, "life_event_plan": plan, "messages": [msg]}
