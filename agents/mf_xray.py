from __future__ import annotations
import json
import re
import os
from typing import Any

import streamlit as st
from openai import OpenAI
from langchain_core.messages import AIMessage

from core.state import GraphState, MFHolding

MODEL_NAME = "arcee-ai/trinity-large-preview:free"
SEBI_DISCLAIMER = "\n\n*SEBI Guardrail: This is not financial advice.*"

SECTOR_MAP = {
    "large_cap":     ["financials", "it", "fmcg", "energy", "healthcare"],
    "mid_cap":       ["industrials", "chemicals", "it", "financials", "consumer"],
    "small_cap":     ["industrials", "chemicals", "consumer", "realty", "metals"],
    "hybrid":        ["financials", "it", "fmcg", "debt_instruments", "energy"],
    "debt":          ["debt_instruments", "gsec", "corporate_bonds"],
    "international": ["us_tech", "global_consumer", "emerging_markets"],
    "sectoral":      ["sector_specific"],
    "index":         ["financials", "it", "fmcg", "energy", "healthcare"],
    "elss":          ["financials", "it", "fmcg", "energy", "healthcare"],
}

EXPENSE_RATIOS = {
    "large_cap": 0.80, "mid_cap": 1.10, "small_cap": 1.20,
    "hybrid": 0.90, "debt": 0.40, "international": 0.90,
    "sectoral": 1.30, "index": 0.20, "elss": 1.00,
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


def _classify_fund_type(fund_name: str, api_key: str) -> str:
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    types = list(SECTOR_MAP.keys())
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": f"Classify the mutual fund name into exactly one of: {', '.join(types)}. Return ONLY the type word."},
                {"role": "user", "content": fund_name},
            ],
            temperature=0,
            max_tokens=10,
        )
        result = (response.choices[0].message.content or "").strip().lower()
        result = re.sub(r"<think>[\s\S]*?</think>", "", result, flags=re.IGNORECASE).strip()
        return result if result in SECTOR_MAP else "large_cap"
    except Exception:
        return "large_cap"


def _extract_holdings_with_llm(messages: list[Any]) -> list[dict]:
    api_key = _get_api_key()
    if not api_key:
        return []
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    user_text = _extract_text(messages)

    system_prompt = (
        "Extract mutual fund holdings from user text. "
        "Return ONLY a valid JSON array: [{\"fund_name\": \"...\", \"amount\": float_in_rupees}]. "
        "Convert lakh/crore to actual numbers. If amount not mentioned use 100000 as default. "
        "Return ONLY the JSON array, nothing else."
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
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _compute_overlap(holdings: list[MFHolding]) -> dict:
    sector_to_funds: dict[str, list[str]] = {}
    for h in holdings:
        for sector in SECTOR_MAP.get(h.fund_type or "large_cap", []):
            sector_to_funds.setdefault(sector, []).append(h.fund_name)
    overlapping = {s: funds for s, funds in sector_to_funds.items() if len(funds) > 1}
    total_sectors = len(set(s for h in holdings for s in SECTOR_MAP.get(h.fund_type or "large_cap", [])))
    overlap_score = min(100, int(len(overlapping) / max(total_sectors, 1) * 100)) if holdings else 0
    return {"overlapping_sectors": overlapping, "overlap_score": overlap_score}


def _compute_allocation(holdings: list[MFHolding]) -> dict:
    total = sum(h.amount for h in holdings)
    if total == 0:
        return {}
    equity_types = {"large_cap", "mid_cap", "small_cap", "elss", "sectoral", "index"}
    equity = sum(h.amount for h in holdings if h.fund_type in equity_types)
    debt = sum(h.amount for h in holdings if h.fund_type == "debt")
    intl = sum(h.amount for h in holdings if h.fund_type == "international")
    hybrid = sum(h.amount for h in holdings if h.fund_type == "hybrid")
    return {
        "equity_pct": round(equity / total * 100, 1),
        "debt_pct": round(debt / total * 100, 1),
        "international_pct": round(intl / total * 100, 1),
        "hybrid_pct": round(hybrid / total * 100, 1),
        "total_value": total,
    }


def _weighted_expense_ratio(holdings: list[MFHolding]) -> float:
    total = sum(h.amount for h in holdings)
    if total == 0:
        return 0.0
    return round(sum(h.amount * EXPENSE_RATIOS.get(h.fund_type or "large_cap", 1.0) for h in holdings) / total, 2)


def _rebalancing_advice(allocation: dict, overlap: dict) -> list[str]:
    advice = []
    eq = allocation.get("equity_pct", 0)
    intl = allocation.get("international_pct", 0)
    if eq > 80:
        advice.append(f"Portfolio is {eq:.0f}% equity — very aggressive. Add 10-15% debt funds for stability.")
    elif eq < 40:
        advice.append(f"Only {eq:.0f}% equity — too conservative. Increase equity for long-term growth.")
    if intl < 5:
        advice.append("No international exposure. Consider 5-10% in US/international funds.")
    if overlap.get("overlap_score", 0) > 50:
        secs = list(overlap.get("overlapping_sectors", {}).keys())[:3]
        advice.append(f"High overlap in: {', '.join(secs)}. Remove duplicate funds.")
    if not advice:
        advice.append("Portfolio allocation looks healthy. Review annually.")
    return advice


def mf_xray_node(state: GraphState) -> dict:
    messages = state.get("messages", [])
    api_key = _get_api_key()
    raw_holdings = _extract_holdings_with_llm(messages)

    if not raw_holdings:
        msg = AIMessage(content=(
            "To X-ray your portfolio, please list your mutual funds and invested amounts.\n\n"
            "Example: 'I have 2 lakh in Axis Bluechip, 1.5 lakh in Parag Parikh Flexi Cap, and 50,000 in SBI Small Cap Fund.'"
        ))
        return {"mf_holdings": [], "mf_plan": {}, "messages": [msg]}

    holdings = []
    for raw in raw_holdings:
        name = raw.get("fund_name", "Unknown Fund")
        amount = float(raw.get("amount") or 100000)
        ftype = _classify_fund_type(name, api_key) if api_key else "large_cap"
        holdings.append(MFHolding(fund_name=name, amount=amount, fund_type=ftype))

    overlap = _compute_overlap(holdings)
    allocation = _compute_allocation(holdings)
    expense_ratio = _weighted_expense_ratio(holdings)
    rebalancing = _rebalancing_advice(allocation, overlap)

    plan = {
        "total_holdings": len(holdings),
        "total_value": allocation.get("total_value", 0),
        "allocation": allocation,
        "overlap": overlap,
        "weighted_expense_ratio": expense_ratio,
        "rebalancing_advice": rebalancing,
        "holdings": [{"fund_name": h.fund_name, "amount": h.amount, "fund_type": h.fund_type} for h in holdings],
    }

    lines = [f"MF Portfolio X-Ray — {len(holdings)} funds, Rs {allocation.get('total_value', 0):,.0f} total\n"]
    lines.append(f"Asset Allocation: Equity {allocation.get('equity_pct', 0)}% | Debt {allocation.get('debt_pct', 0)}% | International {allocation.get('international_pct', 0)}% | Hybrid {allocation.get('hybrid_pct', 0)}%")
    lines.append(f"Weighted Expense Ratio: {expense_ratio}% p.a.")
    if overlap.get("overlapping_sectors"):
        lines.append(f"Overlap Score: {overlap['overlap_score']}% — overlapping in: {', '.join(list(overlap['overlapping_sectors'].keys())[:4])}")
    lines.append("\nRebalancing Advice:")
    for i, tip in enumerate(rebalancing, 1):
        lines.append(f"{i}. {tip}")
    lines.append(SEBI_DISCLAIMER)

    return {"mf_holdings": holdings, "mf_plan": plan, "messages": [AIMessage(content="\n".join(lines))]}
