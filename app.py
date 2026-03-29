from __future__ import annotations

import uuid
from typing import Any

import streamlit as st
import pandas as pd

from core.orchestrator import app as graph_app
from core.state import UserFinancialState

INTENT_TAB_HINTS = {
    "fire": "FIRE Plan",
    "health": "Health Score",
    "tax": "Tax Wizard",
    "life_event": "Life Events",
    "mf_xray": "MF X-Ray",
    # "general" intentionally omitted — stays on chat tab
}

st.set_page_config(page_title="AI Money Mentor", page_icon="💸", layout="wide")
st.title("AI Money Mentor")
st.caption("Intelligent multi-agent financial planning — FIRE, health score, tax, life events and portfolio analysis.")

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())


def _config():
    return {"configurable": {"thread_id": st.session_state.thread_id}}


def _state_values():
    try:
        snapshot = graph_app.get_state(_config())
        return getattr(snapshot, "values", {})
    except Exception:
        return {}


def _coerce_profile(value: Any) -> UserFinancialState:
    if isinstance(value, UserFinancialState):
        return value
    if isinstance(value, dict):
        try:
            return UserFinancialState(**value)
        except Exception:
            return UserFinancialState()
    return UserFinancialState()


def _fmt(x):
    try:
        return f"Rs {float(x):,.0f}"
    except Exception:
        return "N/A"


def _extract_message(msg):
    if isinstance(msg, tuple):
        return msg[0], msg[1]
    if isinstance(msg, dict):
        return msg.get("role", "assistant"), msg.get("content", "")
    role = getattr(msg, "type", "assistant")
    content = getattr(msg, "content", "")
    return role, content


def sync_table_to_state():
    current_values = _state_values()
    current_profile = _coerce_profile(current_values.get("financial_profile"))
    updated_profile = current_profile.model_copy(update={
        "age": st.session_state.get("fp_age") or None,
        "income": st.session_state.get("fp_income") or None,
        "target_retirement_age": st.session_state.get("fp_target_retirement_age") or None,
        "current_mf_corpus": st.session_state.get("fp_current_mf_corpus") or None,
        "monthly_draw_today": st.session_state.get("fp_monthly_draw_today") or None,
    })
    graph_app.update_state(_config(), {"financial_profile": updated_profile}, as_node="extractor")
    st.rerun()


with st.sidebar:
    st.subheader("Session")
    st.caption(f"ID: `{st.session_state.thread_id[:8]}...`")
    if st.button("New Session"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.rerun()
    st.markdown("---")
    st.markdown("**Try saying:**")
    st.markdown("- 'I am 30, earn 12L, spend 50k, retire at 50'")
    st.markdown("- 'Check my financial health, income 80k, expenses 40k, savings 2L, have health insurance, no life insurance'")
    st.markdown("- 'My CTC is 18 lakh, I invest 1.5L in ELSS'")
    st.markdown("- 'I got a 2 lakh bonus, what should I do?'")
    st.markdown("- 'I have 2L in Axis Bluechip and 1L in SBI Small Cap'")


values = _state_values()
messages = values.get("messages", [])
current_intent = values.get("intent", "general")

tab_chat, tab_fire, tab_health, tab_tax, tab_life, tab_mf = st.tabs([
    "Chat", "FIRE Plan", "Health Score", "Tax Wizard", "Life Events", "MF X-Ray"
])

with tab_chat:
    st.caption("Guardrails active — educational guidance only, no guaranteed returns, no specific security picks, missing-data checks.")
    if messages and current_intent in INTENT_TAB_HINTS:
        st.info(f"Detected: **{current_intent.replace('_', ' ').title()}** — see the **{INTENT_TAB_HINTS[current_intent]}** tab for detailed results.")
    if not messages:
        st.info(
            "Hi! I'm **AI Money Mentor** — ask me anything about personal finance.\n\n"
            "I can also run calculations for you. Just mention the right details:\n"
            "- **FIRE Plan** — age, income, expenses, retirement age\n"
            "- **Health Score** — income, expenses, savings, insurance, EMIs\n"
            "- **Tax Wizard** — CTC, 80C investments, HRA, health insurance\n"
            "- **Life Events** — bonus, marriage, baby, inheritance, job loss\n"
            "- **MF X-Ray** — mutual fund names & amounts"
        )
    for msg in messages:
        role, content = _extract_message(msg)
        with st.chat_message("user" if role in ["user", "human"] else "assistant"):
            st.markdown(content)
    prompt = st.chat_input("Ask me anything about your finances...")
    if prompt:
        clean_prompt = prompt.strip()
        if not clean_prompt:
            st.warning("Please enter a valid question.")
        elif len(clean_prompt) > 2000:
            st.warning("Your message is too long. Please shorten it so I can route it accurately.")
        else:
            with st.spinner("Thinking..."):
                for _ in graph_app.stream({"messages": [("user", clean_prompt)]}, config=_config()):
                    pass
            st.rerun()

with tab_fire:
    profile = _coerce_profile(values.get("financial_profile"))
    plan = values.get("calculated_plan", {})
    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown("#### Your Profile")
        st.number_input("Age", min_value=0, step=1, value=int(profile.age) if profile.age else None, placeholder="e.g. 28", key="fp_age", on_change=sync_table_to_state)
        st.number_input("Annual Income (Rs)", min_value=0.0, step=10000.0, value=float(profile.income) if profile.income else None, placeholder="e.g. 1200000", key="fp_income", on_change=sync_table_to_state)
        st.number_input("Target Retirement Age", min_value=0, step=1, value=int(profile.target_retirement_age) if profile.target_retirement_age else None, placeholder="e.g. 45", key="fp_target_retirement_age", on_change=sync_table_to_state)
        st.number_input("Current MF Corpus (Rs)", min_value=0.0, step=10000.0, value=float(profile.current_mf_corpus) if profile.current_mf_corpus else None, placeholder="e.g. 500000", key="fp_current_mf_corpus", on_change=sync_table_to_state)
        st.number_input("Monthly Expenses (Rs)", min_value=0.0, step=1000.0, value=float(profile.monthly_draw_today) if profile.monthly_draw_today else None, placeholder="e.g. 50000", key="fp_monthly_draw_today", on_change=sync_table_to_state)
    with col2:
        if plan:
            st.markdown("#### FIRE Numbers")
            c1, c2, c3 = st.columns(3)
            c1.metric("Monthly SIP", _fmt(plan.get("required_sip")))
            c2.metric("Target Corpus", _fmt(plan.get("target_corpus")))
            c3.metric("MF at Retirement", _fmt(plan.get("fv_existing_investments")))
            if plan.get("glidepath_suggestion"):
                st.info(f"Recommended allocation: {plan['glidepath_suggestion']}")
            ratio = plan.get("sip_to_income_ratio")
            if ratio is not None:
                pct = ratio * 100
                if pct < 30:
                    st.success(f"Healthy savings rate: {pct:.1f}% of monthly income")
                elif pct < 50:
                    st.warning(f"Moderate savings rate: {pct:.1f}% of monthly income")
                else:
                    st.error(f"Very high savings required: {pct:.1f}% of monthly income")
            if plan.get("is_feasible") is False:
                st.warning("This plan may be difficult to achieve. Consider extending retirement age or increasing income.")
            try:
                if profile.age and profile.target_retirement_age and profile.age < profile.target_retirement_age:
                    years = list(range(profile.age, profile.target_retirement_age + 1))
                    value = float(profile.current_mf_corpus or 0)
                    corpus = []
                    for _ in years:
                        value = value * 1.12 + (plan.get("required_sip", 0) * 12)
                        corpus.append(value)
                    df = pd.DataFrame({"Age": years, "Projected Corpus (Rs)": corpus})
                    st.line_chart(df.set_index("Age"))
            except Exception:
                pass
        else:
            st.info("Tell the assistant your age, income, monthly expenses, and target retirement age to get your FIRE plan.")

with tab_health:
    health_plan = values.get("health_plan", {})
    if health_plan and health_plan.get("composite_score") is not None:
        composite = health_plan["composite_score"]
        st.markdown(f"### Overall Score: {composite}/10")
        st.progress(composite / 10)
        verdict = health_plan.get("verdict", "")
        if composite >= 8:
            st.success(verdict)
        elif composite >= 5:
            st.warning(verdict)
        else:
            st.error(verdict)
        st.markdown("---")
        scores = health_plan.get("scores", {})
        advice = health_plan.get("advice", {})
        labels = {
            "emergency_fund": "Emergency Fund",
            "insurance": "Insurance Coverage",
            "diversification": "Investment Diversification",
            "debt_health": "Debt Health",
            "tax_efficiency": "Tax Efficiency",
            "retirement_readiness": "Retirement Readiness",
        }
        for key, label in labels.items():
            score = scores.get(key, 0)
            adv = advice.get(key, "")
            ca, cb = st.columns([2, 5])
            ca.metric(label, f"{score}/10")
            cb.caption(adv)
    else:
        st.info("Ask: 'Check my financial health' and share your monthly income, expenses, savings, insurance status, and EMIs.")

with tab_tax:
    tax_plan = values.get("tax_plan", {})
    if tax_plan and not tax_plan.get("error"):
        rec = tax_plan.get("recommended_regime", "new")
        old = tax_plan.get("old_regime", {})
        new = tax_plan.get("new_regime", {})
        savings = tax_plan.get("tax_savings_by_switching", 0)
        st.markdown(f"### Recommended: {'Old Regime' if rec == 'old' else 'New Regime'}")
        st.success(f"You save {_fmt(savings)} by choosing the {rec} regime.")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Old Regime**")
            st.metric("Taxable Income", _fmt(old.get("taxable_income")))
            st.metric("Tax Payable", _fmt(old.get("tax_payable")))
            st.metric("Effective Rate", f"{tax_plan.get('effective_rate_old', 0)}%")
            if old.get("hra_exemption", 0) > 0:
                st.caption(f"HRA Exemption: {_fmt(old.get('hra_exemption'))}")
        with col2:
            st.markdown("**New Regime**")
            st.metric("Taxable Income", _fmt(new.get("taxable_income")))
            st.metric("Tax Payable", _fmt(new.get("tax_payable")))
            st.metric("Effective Rate", f"{tax_plan.get('effective_rate_new', 0)}%")
        missed = tax_plan.get("missed_deductions", [])
        if missed:
            st.markdown("---")
            st.markdown("**Deductions you are missing:**")
            for m in missed:
                st.markdown(f"- {m}")
    elif tax_plan.get("error"):
        st.error(tax_plan["error"])
    else:
        st.info("Ask: 'Calculate my tax' and share your annual income, 80C investments, HRA, and health insurance details.")

with tab_life:
    life_plan = values.get("life_event_plan", {})
    if life_plan and life_plan.get("advice"):
        event_type = life_plan.get("event_type", "").replace("_", " ").title()
        amount = life_plan.get("detected_amount")
        header = f"### {event_type}"
        if amount:
            header += f" — {_fmt(amount)}"
        st.markdown(header)
        st.markdown(life_plan["advice"])
    else:
        st.info("Tell the assistant about a life event:\n- 'I just received a 3 lakh bonus'\n- 'I am getting married next year'\n- 'We are expecting a baby'\n- 'I inherited 10 lakh from my grandfather'\n- 'I lost my job last week'")

with tab_mf:
    mf_plan = values.get("mf_plan", {})
    if mf_plan and mf_plan.get("holdings"):
        allocation = mf_plan.get("allocation", {})
        overlap = mf_plan.get("overlap", {})
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Funds", mf_plan.get("total_holdings", 0))
        col2.metric("Portfolio Value", _fmt(mf_plan.get("total_value", 0)))
        col3.metric("Avg Expense Ratio", f"{mf_plan.get('weighted_expense_ratio', 0)}% p.a.")
        st.markdown("---")
        alloc_data = {k.replace("_pct", "").title(): v for k, v in allocation.items() if k.endswith("_pct") and v > 0}
        if alloc_data:
            st.markdown("**Asset Allocation**")
            st.bar_chart(alloc_data)
        holdings_data = mf_plan.get("holdings", [])
        if holdings_data:
            st.markdown("**Your Holdings**")
            df = pd.DataFrame(holdings_data)
            df["amount"] = df["amount"].apply(lambda x: f"Rs {x:,.0f}")
            st.dataframe(df.rename(columns={"fund_name": "Fund", "amount": "Amount", "fund_type": "Category"}), use_container_width=True)
        advice_list = mf_plan.get("rebalancing_advice", [])
        if advice_list:
            st.markdown("**Rebalancing Advice**")
            for tip in advice_list:
                st.markdown(f"- {tip}")
        overlap_sectors = overlap.get("overlapping_sectors", {})
        if overlap_sectors:
            st.markdown(f"**Overlap (score: {overlap.get('overlap_score', 0)}%)**")
            for sector, funds in overlap_sectors.items():
                st.caption(f"{sector}: {', '.join(funds)}")
    else:
        st.info("Tell the assistant about your MF portfolio.\nExample: 'I have 2 lakh in Axis Bluechip Fund, 1.5 lakh in Parag Parikh Flexi Cap, 50,000 in SBI Small Cap'")