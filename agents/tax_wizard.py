from __future__ import annotations
import json
import re
import os
from typing import Any

import streamlit as st
from openai import OpenAI
from langchain_core.messages import AIMessage

from core.state import GraphState, TaxProfile
from tools.tax_math import calculate_tax_plan

MODEL_NAME = "arcee-ai/trinity-large-preview:free"


def _get_api_key() -> str | None:
    key = os.getenv("OPENROUTER_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("OPENROUTER_API_KEY")
    except Exception:
        return None


def _extract_text(messages: list[Any]) -> str:
    # Prefer the latest user message so old values don't "stick"
    # when the model fails to parse newer inputs.
    for m in reversed(messages):
        if isinstance(m, tuple) and m[0] in ["user", "human"]:
            return str(m[1]).lower().strip()
        if hasattr(m, "type") and getattr(m, "type", None) == "human":
            return str(getattr(m, "content", "")).lower().strip()
        if isinstance(m, dict) and m.get("role") in ["user", "human"]:
            return str(m.get("content", "")).lower().strip()
    return ""


def _extract_tax_profile_with_llm(messages: list[Any]) -> dict:
    api_key = _get_api_key()
    if not api_key:
        return {}
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    user_text = _extract_text(messages)
    if not user_text:
        return {}

    system_prompt = (
        "Extract Indian income tax data from user text. "
        "Return ONLY valid JSON with keys: "
        "total_annual_income (float), basic_salary (float), hra_received (float), "
        "rent_paid (float), metro_city (bool), investments_80c (float), "
        "health_insurance_80d (float), nps_80ccd (float), other_income (float). "
        "Convert monthly salary to annual (x12). Convert lakh to actual (1 lakh = 100000). "
        "Use null for unknown. Return ONLY JSON."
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
        for k, v in parsed.items():
            if isinstance(v, str):
                try:
                    parsed[k] = float(v.replace(",", ""))
                except Exception:
                    pass
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def tax_wizard_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    llm_data = _extract_tax_profile_with_llm(messages)

    existing = state.get("tax_profile")
    existing_data = existing.model_dump() if isinstance(existing, TaxProfile) else {}
    merged = {**existing_data}
    for k, v in llm_data.items():
        if v is not None and k in TaxProfile.model_fields:
            merged[k] = v

    try:
        profile = TaxProfile(**{k: v for k, v in merged.items() if k in TaxProfile.model_fields})
    except Exception:
        profile = TaxProfile()

    if not profile.total_annual_income:
        msg = AIMessage(content=(
            "To calculate your tax, please share your total annual income (CTC).\n\n"
            "For a detailed breakdown, also share: basic salary, HRA received, rent paid, "
            "80C investments (ELSS/PPF/LIC), health insurance premium, and NPS contributions.\n\n"
            "Example: 'My CTC is 18 lakh, basic is 7.2 lakh, I pay 20,000 rent monthly in Hyderabad, "
            "invest 1.5 lakh in ELSS, and pay 12,000 health insurance.'"
        ))
        return {"tax_profile": profile, "tax_plan": {}, "messages": [msg]}

    plan = calculate_tax_plan(profile)
    if plan.get("error"):
        return {"tax_profile": profile, "tax_plan": plan, "messages": [AIMessage(content=plan["error"])]}

    rec = plan["recommended_regime"]
    old = plan["old_regime"]
    new = plan["new_regime"]
    savings = plan["tax_savings_by_switching"]

    lines = [
        f"Tax Analysis for Annual Income: Rs {plan['gross_income']:,.0f}\n",
        f"Recommended: {'Old Regime' if rec == 'old' else 'New Regime'} (saves Rs {savings:,.0f})\n",
        f"Old Regime: Taxable Rs {old['taxable_income']:,.0f} | Tax Rs {old['tax_payable']:,.0f} | Rate {plan['effective_rate_old']}%",
        f"New Regime: Taxable Rs {new['taxable_income']:,.0f} | Tax Rs {new['tax_payable']:,.0f} | Rate {plan['effective_rate_new']}%",
    ]
    if old.get("hra_exemption", 0) > 0:
        lines.append(f"\nHRA Exemption claimed: Rs {old['hra_exemption']:,.0f}")
    missed = plan.get("missed_deductions", [])
    if missed:
        lines.append("\nDeductions you are missing:")
        for m in missed:
            lines.append(f"  - {m}")
    lines.append("\n*SEBI Guardrail: This is not financial advice.*")

    return {"tax_profile": profile, "tax_plan": plan, "messages": [AIMessage(content="\n".join(lines))]}
