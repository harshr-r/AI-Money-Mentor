from __future__ import annotations

from langchain_core.messages import AIMessage
from core.state import GraphState

SEBI_DISCLAIMER = "\n\n*SEBI Guardrail: This is not financial advice.*"


def _format_currency(x):
    try:
        return f"₹{float(x):,.0f}"
    except Exception:
        return "N/A"


def compliance_node(state: GraphState) -> dict:
    """
    Final response generator:
    - Clean formatting
    - Smart financial insights
    - What-if suggestions
    - Compliance disclaimer
    """

    plan = state.get("calculated_plan", {})
    error = state.get("error")

    # -------- ERROR --------
    if error:
        content = f"⚠️ Error: {error}"

    # -------- MISSING DATA --------
    elif not plan:
        return {"compliance_passed": False}

    # -------- SUCCESS --------
    else:
        sip = _format_currency(plan.get("required_sip"))
        corpus = _format_currency(plan.get("target_corpus"))
        ratio = plan.get("sip_to_income_ratio")

        content = (
            f"🎯 Your FIRE Plan is Ready!\n\n"
            f"💰 Required Monthly SIP: {sip}\n"
            f"🎯 Target Corpus: {corpus}\n\n"
        )

        # -------- SMART INSIGHTS --------
        if ratio is not None:
            if ratio > 0.5:
                content += "🚨 Very high savings required. Consider increasing income or reducing expenses.\n\n"
            elif ratio > 0.3:
                content += "⚠️ Moderate savings required. Maintain discipline.\n\n"
            else:
                content += "✅ You're on a strong financial track!\n\n"

        # -------- EXTRA INSIGHT --------
        if ratio is not None and ratio < 0.3:
            content += "📈 You're saving efficiently — consider investing more for faster FIRE!\n\n"

        # -------- WHAT-IF SUGGESTION --------
        content += (
            "💡 Tip: Increasing retirement age by 2–3 years can significantly reduce your SIP.\n"
        )

        # -------- FEASIBILITY --------
        if plan.get("is_feasible") is False:
            content += "\n⚠️ This plan may be difficult to achieve."

    final_message = AIMessage(content=content + SEBI_DISCLAIMER)

    return {
        "messages": [final_message],
        "compliance_passed": True,
    }