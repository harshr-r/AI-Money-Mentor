from __future__ import annotations

import json
import os
import re
from typing import Any

import streamlit as st
from openai import OpenAI

from core.state import GraphState, UserFinancialState
from utils import get_openrouter_key

REQUIRED_FIRE_FIELDS = [
    "age",
    "income",
    "target_retirement_age",
    "monthly_draw_today",
]

MODEL_NAME = "arcee-ai/trinity-large-preview:free"


# -------- HELPER: Extract all user text --------
def _extract_text(messages: list[Any]) -> str:
    """Return only the LATEST user message so stale data never overrides new input."""
    for m in reversed(messages):
        if isinstance(m, tuple) and len(m) == 2 and m[0] in ("user", "human"):
            return str(m[1]).lower().strip()
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", "")).lower().strip()
        if isinstance(m, dict) and m.get("role") in ("user", "human"):
            return str(m.get("content", "")).lower().strip()
    return ""


def _extract_json_from_llm_output(content: str) -> dict[str, Any]:
    if not content:
        return {}

    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", content, flags=re.IGNORECASE)
    cleaned = cleaned.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        return {}

    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _to_number(raw: str) -> float | None:
    if raw is None:
        return None
    cleaned = raw.lower().replace(",", "").strip()
    multiplier = 1.0
    if "lakh" in cleaned or cleaned.endswith("l"):
        multiplier = 100000.0
    elif "crore" in cleaned or cleaned.endswith("cr"):
        multiplier = 10000000.0

    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    return float(match.group(0)) * multiplier


def _extract_financial_data_with_regex(messages: list[Any]) -> dict[str, Any]:
    text = _extract_text(messages)
    if not text:
        return {}

    extracted: dict[str, Any] = {}

    age_match = re.search(r"\b(?:i am|i'm|age\s*is|my age is)\s*(\d{1,2})\b", text)
    if not age_match:
        age_match = re.search(r"\b(\d{1,2})\s*(?:years old|yrs old|year old)\b", text)
    if age_match:
        extracted["age"] = int(age_match.group(1))

    retire_match = re.search(
        r"\b(?:retire(?:ment)?(?:\s*age)?\s*(?:at|by|till|until)?|by the age of)\s*(\d{1,2})\b",
        text,
    )
    if retire_match:
        extracted["target_retirement_age"] = int(retire_match.group(1))

    income_match = re.search(
        r"\b(?:monthly|annual|yearly)?\s*(?:income|salary|earning(?:s)?)\s*(?:of|is|=)?\s*(rs\.?\s*)?([\d,]+(?:\.\d+)?\s*(?:lakh|crore|cr|l)?)",
        text,
    )
    if income_match:
        income_val = _to_number(income_match.group(2))
        if income_val is not None:
            # Treat explicit monthly statements as annual income.
            if "monthly" in income_match.group(0):
                income_val *= 12
            extracted["income"] = income_val

    draw_match = re.search(
        r"\b(?:monthly\s*(?:expense|expenses|draw|spend|spending)|expenses\s*(?:of|is)?)\s*(?:of|is|=)?\s*(rs\.?\s*)?([\d,]+(?:\.\d+)?\s*(?:lakh|crore|cr|l)?)",
        text,
    )
    if draw_match:
        draw_val = _to_number(draw_match.group(2))
        if draw_val is not None:
            extracted["monthly_draw_today"] = draw_val

    corpus_match = re.search(
        r"\b(?:current\s*)?(?:mf\s*)?(?:corpus|savings|investment(?:s)?)\s*(?:of|is|=)?\s*(rs\.?\s*)?([\d,]+(?:\.\d+)?\s*(?:lakh|crore|cr|l)?)",
        text,
    )
    if corpus_match:
        corpus_val = _to_number(corpus_match.group(2))
        if corpus_val is not None:
            extracted["current_mf_corpus"] = corpus_val

    return extracted


def _extract_financial_data_with_llm(messages: list[Any]) -> dict[str, Any]:
    api_key = get_openrouter_key()
    if not api_key:
        return {}

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    user_text = _extract_text(messages).strip()
    if not user_text:
        return {}

    system_prompt = (
        "You extract structured personal finance fields from user text. "
        "Return ONLY valid JSON with keys: age, income, target_retirement_age, "
        "current_mf_corpus, monthly_draw_today. Use null when unknown."
    )

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
        temperature=0,
        extra_body={"reasoning": {"enabled": True}},
    )

    content = response.choices[0].message.content if response.choices else ""
    if not content:
        return {}
    return _extract_json_from_llm_output(content)


def _extract_with_strict_prompt(messages: list[Any]) -> dict[str, Any]:
    api_key = get_openrouter_key()
    if not api_key:
        return {}
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    user_text = _extract_text(messages).strip()
    if not user_text:
        return {}
    system_prompt = (
        "You extract personal finance fields from user text. "
        "Return ONLY valid JSON: {age, income, target_retirement_age, current_mf_corpus, monthly_draw_today}.\n\n"
        "Examples:\n"
        "Input: 'I am 32, earn 15 lakh per year' -> {\"age\":32,\"income\":1500000,\"target_retirement_age\":null,\"current_mf_corpus\":null,\"monthly_draw_today\":null}\n"
        "Input: 'expenses 60000 monthly, retire at 50' -> {\"age\":null,\"income\":null,\"target_retirement_age\":50,\"current_mf_corpus\":null,\"monthly_draw_today\":60000}\n"
        "Rules: lakh=100000, crore=10000000. Monthly income * 12 = annual. Return ONLY JSON."
    )
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}],
            temperature=0,
        )
        content = response.choices[0].message.content if response.choices else ""
        return _extract_json_from_llm_output(content)
    except Exception:
        return {}


# -------- MAIN NODE --------
def extract_data_node(state: GraphState):
    messages = state.get("messages", [])
    llm_data = _extract_financial_data_with_llm(messages)
    regex_data = _extract_financial_data_with_regex(messages)

    # Self-correction: if message is long but LLM extracted almost nothing, retry with strict prompt
    user_text = _extract_text(messages)
    word_count = len(user_text.split())
    llm_extracted_count = sum(1 for v in llm_data.values() if v is not None)

    if word_count > 12 and llm_extracted_count < 2:
        llm_data = _extract_with_strict_prompt(messages)

    # Regex wins over LLM for fields regex successfully found
    data = {
        **{k: v for k, v in llm_data.items() if v is not None},
        **{k: v for k, v in regex_data.items() if v is not None},
    }
    existing_profile = state.get("financial_profile")
    existing_data = existing_profile.model_dump() if isinstance(existing_profile, UserFinancialState) else {}

    merged_data = {**existing_data}
    for key in UserFinancialState.model_fields:
        value = data.get(key)
        if value is not None:
            merged_data[key] = value

    try:
        profile = UserFinancialState(**merged_data)
    except Exception:
        profile = UserFinancialState(**existing_data)

    missing = [field for field in REQUIRED_FIRE_FIELDS if getattr(profile, field) is None]

    return {
        "financial_profile": profile,
        "missing_fields": missing,
    }
