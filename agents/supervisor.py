from __future__ import annotations

import os
import re
from typing import Any

import streamlit as st
from openai import OpenAI
from core.state import GraphState

MODEL_NAME = "arcee-ai/trinity-large-preview:free"

VALID_INTENTS = {"fire", "health", "tax", "life_event", "mf_xray", "general"}

INTENT_LABELS = {
    "fire": "retirement planning, FIRE, SIP, corpus, retire early, retirement age",
    "health": "financial health score, wellness check, money health, rate my finances",
    "tax": "calculate tax, old vs new regime, 80C, HRA, Form 16, income tax return",
    "life_event": "bonus, inheritance, marriage, baby, new job, job loss, house purchase, windfall",
    "mf_xray": "mutual fund portfolio, MF overlap, XIRR, rebalance, fund analysis, CAMS",
    "general": "general finance question, greeting, education, explain a concept, broad advice",
}

INTENT_KEYWORDS: dict[str, list[str]] = {
    "fire": [
        "fire plan", "retire early", "retirement corpus", "retirement plan",
        "monthly sip", "sip needed", "fire number", "retire at", "retire by",
    ],
    "health": [
        "health score", "financial health", "money health", "rate my finance",
        "wellness check", "how healthy",
    ],
    "tax": [
        "calculate tax", "tax saving", "old regime", "new regime",
        "form 16", "80c", "80d", "80ccd", "hra exemption", "itr",
        "tax plan", "tax break", "save tax",
    ],
    "life_event": [
        "bonus", "inheritance", "inherited", "marriage", "wedding",
        "getting married", "baby", "expecting", "job loss", "laid off",
        "lost my job", "buy house", "buying house", "home loan", "windfall",
    ],
    "mf_xray": [
        "mutual fund", "portfolio overlap", "mf xray", "mf x-ray",
        "rebalance portfolio", "fund analysis", "expense ratio",
        "cams statement",
    ],
}

DATA_SIGNALS = re.compile(
    r"\b("
    r"i\s+am\s+\d|i'm\s+\d|age\s+\d|\d+\s*(?:lakh|crore|l\b|cr\b|k\b)|"
    r"earn\s|income\s|salary\s|ctc\s|spend\s|expense|corpus|savings?\s|"
    r"invest\s|emi\s|rent\s|insurance|bluechip|flexi\s*cap|small\s*cap|"
    r"mid\s*cap|nifty|index\s*fund|elss|ppf|nps"
    r")\b",
    re.IGNORECASE,
)

INTENT_PRIORITY = ["life_event", "mf_xray", "tax", "health", "fire"]
MIN_KEYWORD_SCORE = 1


def _get_api_key() -> str | None:
    key = os.getenv("OPENROUTER_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("OPENROUTER_API_KEY")
    except Exception:
        return None


def _last_user_message(messages: list[Any]) -> str:
    for m in reversed(messages):
        if isinstance(m, tuple) and m[0] in ("user", "human"):
            return str(m[1])
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", ""))
        if isinstance(m, dict) and m.get("role") in ("user", "human"):
            return str(m.get("content", ""))
    return ""


def _classify_intent_with_rules(text: str) -> str | None:
    lower = text.lower()
    scores: dict[str, int] = {k: 0 for k in INTENT_KEYWORDS}
    for intent, keywords in INTENT_KEYWORDS.items():
        for kw in keywords:
            if kw in lower:
                scores[intent] += 1

    best_score = max(scores.values()) if scores else 0
    if best_score < MIN_KEYWORD_SCORE:
        return None

    tied = [intent for intent, score in scores.items() if score == best_score]
    for intent in INTENT_PRIORITY:
        if intent in tied:
            return intent
    return tied[0] if tied else None


def _classify_intent_with_llm(text: str) -> str:
    api_key = _get_api_key()
    if not api_key:
        return "general"

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    label_block = "\n".join(f'- "{k}": {v}' for k, v in INTENT_LABELS.items())

    system_prompt = (
        "You are an intent classifier for a financial planning assistant.\n"
        "Given a user message, respond with EXACTLY one word from: "
        "fire, health, tax, life_event, mf_xray, general\n\n"
        f"Labels:\n{label_block}\n\n"
        "Rules:\n"
        "- If the user provides specific numbers AND asks for a retirement/SIP/corpus calculation → fire\n"
        "- If the user provides numbers AND asks for a health/wellness check → health\n"
        "- If the user provides income/CTC AND asks to calculate tax or compare regimes → tax\n"
        "- If the user mentions a life event (bonus, marriage, baby, job loss, inheritance) → life_event\n"
        "- If the user lists mutual fund names/portfolio → mf_xray\n"
        "- For greetings, educational questions, explanations, or broad advice → general\n"
        "- When in doubt → general\n"
        "Respond with ONLY the single label word."
    )

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text},
            ],
            temperature=0,
            max_tokens=10,
        )
        raw = response.choices[0].message.content or "general"
        raw = re.sub(r"<think>[\s\S]*?</think>", "", raw, flags=re.IGNORECASE).strip().lower()
        return raw if raw in VALID_INTENTS else "general"
    except Exception:
        return "general"


def classify_intent(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return "general"

    rule_intent = _classify_intent_with_rules(text)

    if rule_intent and DATA_SIGNALS.search(text):
        return rule_intent

    if rule_intent:
        return _classify_intent_with_llm(text)

    return _classify_intent_with_llm(text)


def supervisor_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    last_msg = _last_user_message(messages)
    intent = classify_intent(last_msg)
    return {"intent": intent}
