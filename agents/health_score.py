from __future__ import annotations
import json
import re
import os
from typing import Any

import streamlit as st
from openai import OpenAI
from langchain_core.messages import AIMessage

from core.state import GraphState, HealthProfile
from tools.health_math import calculate_health_score

MODEL_NAME = "arcee-ai/trinity-large-preview:free"
REQUIRED_HEALTH_FIELDS = ["monthly_income", "monthly_expenses", "liquid_savings", "has_life_insurance", "has_health_insurance", "total_debt_emi"]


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
            return str(m[1]).lower().strip()
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", "")).lower().strip()
        if isinstance(m, dict) and m.get("role") in ("user", "human"):
            return str(m.get("content", "")).lower().strip()
    return ""


def _extract_health_profile_with_llm(messages: list[Any]) -> dict:
    api_key = _get_api_key()
    if not api_key:
        return {}
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    user_text = _extract_text(messages)
    if not user_text:
        return {}

    system_prompt = (
        "Extract financial health data from user text. "
        "Return ONLY valid JSON with keys: "
        "monthly_income (float), monthly_expenses (float), liquid_savings (float), "
        "has_life_insurance (bool), has_health_insurance (bool), total_debt_emi (float), "
        "has_mf_investments (bool), has_fd_investments (bool), has_gold_investments (bool), "
        "uses_80c (bool), uses_nps (bool), uses_hra (bool), age (int), target_retirement_age (int). "
        "Convert lakh/crore to actual numbers. Use null for unknown. Return ONLY JSON."
    )

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}],
            temperature=0,
        )
        content = response.choices[0].message.content or ""
        content = re.sub(r"<think>[\s\S]*?</think>", "", content, flags=re.IGNORECASE).strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
        parsed = json.loads(content)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def health_score_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    llm_data = _extract_health_profile_with_llm(messages)

    existing = state.get("health_profile")
    existing_data = existing.model_dump() if isinstance(existing, HealthProfile) else {}
    merged = {**existing_data}
    for k, v in llm_data.items():
        if v is not None and k in HealthProfile.model_fields:
            merged[k] = v

    try:
        profile = HealthProfile(**{k: v for k, v in merged.items() if k in HealthProfile.model_fields})
    except Exception:
        profile = HealthProfile()

    missing = [f for f in REQUIRED_HEALTH_FIELDS if getattr(profile, f, None) is None]

    if len(missing) > 3:
        msg = AIMessage(content=(
            f"To calculate your Money Health Score, please provide: {', '.join(missing[:4])}.\n\n"
            "Example: 'My monthly income is 80,000, expenses 40,000, I have 1.5 lakh in savings, "
            "I have health insurance but no life insurance, and my EMI is 15,000.'"
        ))
        return {"health_profile": profile, "health_plan": {}, "messages": [msg]}

    plan = calculate_health_score(profile)
    lines = [
        f"Your Money Health Score: {plan['composite_score']}/10\n",
        plan["verdict"] + "\n",
    ]
    for dim, score in plan["scores"].items():
        label = dim.replace("_", " ").title()
        adv = plan["advice"].get(dim, "")
        lines.append(f"**{label}**: {score}/10 — {adv}")
    lines.append("\n*SEBI Guardrail: This is not financial advice.*")

    return {"health_profile": profile, "health_plan": plan, "messages": [AIMessage(content="\n".join(lines))]}
