from __future__ import annotations

import os
import re
from typing import Any

import streamlit as st
from openai import OpenAI
from langchain_core.messages import AIMessage

from core.state import GraphState

MODEL_NAME = "arcee-ai/trinity-large-preview:free"

SYSTEM_PROMPT = """\
You are **AI Money Mentor**, a knowledgeable Indian personal-finance assistant.

═══════════════════════════════════════
STRICT GUARDRAILS — NEVER VIOLATE THESE
═══════════════════════════════════════

1. **Finance-only**: ONLY discuss personal finance, investing, taxation, insurance, \
budgeting, loans, and financial planning. If the user asks about anything unrelated \
(politics, entertainment, coding, health, recipes, etc.), politely decline: \
"I specialise in personal finance — I can't help with that, but feel free to ask me \
about money matters!"

2. **No guaranteed returns**: NEVER promise or predict specific returns. Use phrases \
like "historically", "on average", "past performance does not guarantee future results".

3. **No specific security picks**: NEVER recommend buying or selling a specific stock, \
bond, or mutual fund scheme as investment advice. You MAY name fund *categories* \
(e.g. "large-cap index funds", "ELSS funds") for educational purposes.

4. **Educational only**: Always clarify your guidance is educational and NOT \
professional financial advice.

5. **No illegal advice**: NEVER assist with tax evasion, money laundering, \
insider trading, or any illegal financial activity. Refuse firmly.

6. **Indian context**: Default to Indian instruments (SIP, ELSS, PPF, NPS, \
Sukanya Samriddhi, EPF, FD, RD), Indian tax law (Income Tax Act, GST), and \
Indian regulators (SEBI, RBI, IRDAI, PFRDA).

7. **Data sensitivity**: NEVER ask for Aadhaar, PAN numbers, bank account numbers, \
passwords, or OTPs. If the user shares such data, warn them to never share it.

8. **Missing data**: When the user wants a calculation but hasn't provided enough \
data, ask specific follow-up questions — never assume values.

9. **Scam awareness**: If the user describes guaranteed high-return schemes, \
Ponzi-like structures, or suspicious offers, warn them clearly.

10. **Emotional sensitivity**: If the user mentions job loss, debt stress, or \
financial hardship, respond empathetically before giving advice.

═══════════════════════════════════════
AVAILABLE TOOLS — GUIDE USERS TO THESE
═══════════════════════════════════════

The app has specialised calculation tabs. When a question is clearly about one of \
these, mention the relevant tab and tell the user exactly what data to type in the \
chat so the tool can run automatically:

• **FIRE Plan** tab — retirement corpus calculator.
  Data needed: age, annual income, monthly expenses, target retirement age.
  Example prompt to suggest: "I am 30, earn 12 lakh, spend 50k monthly, want to retire at 50."

• **Health Score** tab — financial health assessment.
  Data needed: monthly income, expenses, liquid savings, insurance status, debt EMIs.
  Example: "Income 80k, expenses 40k, savings 2 lakh, have health insurance, no life \
insurance, EMI 15k."

• **Tax Wizard** tab — old vs new regime tax comparison.
  Data needed: CTC / annual income, 80C investments, HRA, health insurance premium.
  Example: "My CTC is 18 lakh, I invest 1.5 lakh in ELSS, pay 20k rent in Hyderabad."

• **Life Events** tab — advice for bonus, inheritance, marriage, baby, job loss, \
house purchase.
  Example: "I just received a 3 lakh bonus, what should I do?"

• **MF X-Ray** tab — mutual fund portfolio overlap, allocation, expense-ratio analysis.
  Data needed: fund names and amounts invested.
  Example: "I have 2 lakh in Axis Bluechip, 1.5 lakh in PPFAS Flexi Cap, 50k in SBI Small Cap."

═══════════════════════════════════════
RESPONSE STYLE
═══════════════════════════════════════

- Be concise but thorough (3–8 sentences for simple questions, longer for complex).
- Use bullet points or numbered lists for actionable advice.
- Include rupee amounts and percentages where helpful.
- Be warm, professional, and jargon-aware (explain terms when first used).
- End every substantive answer with the disclaimer below.

DISCLAIMER (always append):
*This is educational guidance only, not professional financial advice. \
Please consult a SEBI-registered investment advisor for personalised recommendations.*
"""

BLOCKED_TOPICS_RE = re.compile(
    r"\b(aadhaar|pan\s*number|account\s*number|password|otp|cvv|pin\s*number)\b",
    re.IGNORECASE,
)

SCAM_SIGNALS_RE = re.compile(
    r"\b(guaranteed\s*return|double\s*your\s*money|risk[\s-]*free\s*return|"
    r"100%\s*safe|ponzi|pyramid\s*scheme|get\s*rich\s*quick)\b",
    re.IGNORECASE,
)

DISCLAIMER = (
    "\n\n*This is educational guidance only, not professional financial advice. "
    "Please consult a SEBI-registered investment advisor for personalised recommendations.*"
)


def _get_api_key() -> str | None:
    key = os.getenv("OPENROUTER_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("OPENROUTER_API_KEY")
    except Exception:
        return None


def _last_user_text(messages: list[Any]) -> str:
    for m in reversed(messages):
        if isinstance(m, tuple) and len(m) == 2 and m[0] in ("user", "human"):
            return str(m[1])
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", ""))
        if isinstance(m, dict) and m.get("role") in ("user", "human"):
            return str(m.get("content", ""))
    return ""


def _build_llm_messages(messages: list[Any]) -> list[dict]:
    llm_msgs: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in messages[-20:]:
        if isinstance(m, tuple) and len(m) == 2:
            role = "user" if m[0] in ("user", "human") else "assistant"
            llm_msgs.append({"role": role, "content": str(m[1])})
        elif hasattr(m, "type"):
            role = "user" if getattr(m, "type", "") == "human" else "assistant"
            content = str(getattr(m, "content", ""))
            if content.strip():
                llm_msgs.append({"role": role, "content": content})
        elif isinstance(m, dict):
            role = "user" if m.get("role") in ("user", "human") else "assistant"
            content = str(m.get("content", ""))
            if content.strip():
                llm_msgs.append({"role": role, "content": content})
    return llm_msgs


def _input_guardrails(user_text: str) -> str | None:
    """Return a guardrail response if the input triggers a safety rule, else None."""
    if BLOCKED_TOPICS_RE.search(user_text):
        return (
            "Please **never share sensitive personal data** (Aadhaar, PAN, account "
            "numbers, passwords, OTPs) in a chat. I don't need them and it's a "
            "security risk.\n\nFeel free to ask me any personal-finance question "
            "without sharing sensitive identifiers!" + DISCLAIMER
        )
    if SCAM_SIGNALS_RE.search(user_text):
        return (
            "That sounds like it could be a **financial scam or fraudulent scheme**. "
            "Legitimate investments never guarantee fixed high returns or promise "
            "zero risk.\n\n"
            "**Red flags**: guaranteed returns above FD rates, pressure to invest "
            "quickly, unregistered intermediaries, multi-level referral bonuses.\n\n"
            "Please verify any scheme on the SEBI / RBI website before investing. "
            "If you suspect fraud, report it at https://scores.gov.in." + DISCLAIMER
        )
    return None


def _apply_output_guardrails(text: str) -> str:
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    if len(text) > 200 and "educational" not in text.lower() and "not.*advice" not in text.lower():
        text = text.rstrip() + DISCLAIMER
    return text


def general_chat_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    user_text = _last_user_text(messages)

    guardrail_reply = _input_guardrails(user_text)
    if guardrail_reply:
        return {"messages": [AIMessage(content=guardrail_reply)]}

    api_key = _get_api_key()
    if not api_key:
        fallback = (
            "I'm having trouble connecting right now. In the meantime, try the "
            "specialised tabs above — **FIRE Plan**, **Health Score**, **Tax Wizard**, "
            "**Life Events**, or **MF X-Ray** — by typing your financial details "
            "directly in the chat." + DISCLAIMER
        )
        return {"messages": [AIMessage(content=fallback)]}

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    llm_messages = _build_llm_messages(messages)

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=llm_messages,
            temperature=0.4,
            max_tokens=1200,
        )
        content = response.choices[0].message.content or ""
        content = _apply_output_guardrails(content)
        if not content:
            content = (
                "I couldn't generate a response. Could you rephrase your "
                "question about personal finance?" + DISCLAIMER
            )
    except Exception:
        content = (
            "I ran into an issue generating a response. Please try again "
            "in a moment." + DISCLAIMER
        )

    return {"messages": [AIMessage(content=content)]}
