from __future__ import annotations

from langgraph.graph import StateGraph, END
from langchain_core.messages import AIMessage

from agents.supervisor import supervisor_node
from agents.extractor import extract_data_node
from agents.compliance import compliance_node
from agents.health_score import health_score_node
from agents.tax_wizard import tax_wizard_node
from agents.life_event import life_event_node
from agents.mf_xray import mf_xray_node
from agents.general_chat import general_chat_node
from core.state import GraphState, UserFinancialState
from core.memory import get_checkpointer
from tools.fire_math import calculate_fire_plan

REQUIRED_FIRE_FIELDS = ["age", "income", "target_retirement_age", "monthly_draw_today"]
FIELD_LABELS = {
    "age": "age",
    "income": "annual income",
    "target_retirement_age": "target retirement age",
    "monthly_draw_today": "monthly expenses",
}


def quant_node(state: GraphState) -> dict:
    profile = state.get("financial_profile")
    if profile is None:
        profile = UserFinancialState()

    missing = [f for f in REQUIRED_FIRE_FIELDS if getattr(profile, f) is None]

    if missing:
        labels = [FIELD_LABELS.get(f, f) for f in missing]
        prompt = "To calculate your FIRE plan, please provide: " + ", ".join(labels) + "."
        return {
            "missing_fields": missing,
            "calculated_plan": {},
            "messages": [AIMessage(content=prompt)],
        }

    try:
        plan = calculate_fire_plan(profile)
    except ValueError as e:
        return {
            "calculated_plan": {},
            "error": str(e),
            "messages": [AIMessage(content=f"Error: {e}")],
        }

    return {"calculated_plan": plan}


def route_by_intent(state: GraphState) -> str:
    intent = state.get("intent", "general")
    if intent in {"fire", "health", "tax", "life_event", "mf_xray", "general"}:
        return intent
    return "general"


def build():
    g = StateGraph(GraphState)

    g.add_node("supervisor", supervisor_node)
    g.add_node("extractor", extract_data_node)
    g.add_node("quant", quant_node)
    g.add_node("compliance", compliance_node)
    g.add_node("health_score", health_score_node)
    g.add_node("tax_wizard", tax_wizard_node)
    g.add_node("life_event", life_event_node)
    g.add_node("mf_xray", mf_xray_node)
    g.add_node("general_chat", general_chat_node)

    g.set_entry_point("supervisor")

    g.add_conditional_edges(
        "supervisor",
        route_by_intent,
        {
            "fire": "extractor",
            "health": "health_score",
            "tax": "tax_wizard",
            "life_event": "life_event",
            "mf_xray": "mf_xray",
            "general": "general_chat",
        },
    )

    g.add_edge("extractor", "quant")
    g.add_edge("quant", "compliance")
    g.add_edge("compliance", END)
    g.add_edge("health_score", END)
    g.add_edge("tax_wizard", END)
    g.add_edge("life_event", END)
    g.add_edge("mf_xray", END)
    g.add_edge("general_chat", END)

    return g.compile(checkpointer=get_checkpointer())


app = build()
