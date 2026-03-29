from __future__ import annotations
from core.state import HealthProfile


def calculate_health_score(profile: HealthProfile) -> dict:
    scores = {}
    advice = {}

    # 1. Emergency Fund
    if profile.monthly_expenses and profile.liquid_savings is not None:
        months = profile.liquid_savings / profile.monthly_expenses if profile.monthly_expenses > 0 else 0
        if months >= 6:
            scores["emergency_fund"] = 10
            advice["emergency_fund"] = "Excellent! You have 6+ months of expenses saved."
        elif months >= 3:
            scores["emergency_fund"] = 6
            advice["emergency_fund"] = f"You have {months:.1f} months covered. Target 6 months."
        else:
            scores["emergency_fund"] = max(0, int(months * 2))
            advice["emergency_fund"] = f"Only {months:.1f} months covered. Build this urgently."
    else:
        scores["emergency_fund"] = 0
        advice["emergency_fund"] = "No emergency fund data provided."

    # 2. Insurance
    life = bool(profile.has_life_insurance)
    health = bool(profile.has_health_insurance)
    if life and health:
        scores["insurance"] = 10
        advice["insurance"] = "Great! You have both life and health insurance."
    elif life or health:
        scores["insurance"] = 5
        advice["insurance"] = "You have one type of insurance. Get both life and health coverage."
    else:
        scores["insurance"] = 0
        advice["insurance"] = "No insurance detected. This is a critical gap."

    # 3. Diversification
    asset_classes = sum([bool(profile.has_mf_investments), bool(profile.has_fd_investments), bool(profile.has_gold_investments)])
    if asset_classes >= 3:
        scores["diversification"] = 10
        advice["diversification"] = "Well diversified across multiple asset classes."
    elif asset_classes == 2:
        scores["diversification"] = 6
        advice["diversification"] = "Moderate diversification. Consider adding another asset class."
    elif asset_classes == 1:
        scores["diversification"] = 3
        advice["diversification"] = "Low diversification. Invest across equity, debt, and gold."
    else:
        scores["diversification"] = 0
        advice["diversification"] = "No investments detected. Start SIP in mutual funds."

    # 4. Debt Health
    if profile.monthly_income and profile.total_debt_emi is not None:
        dti = profile.total_debt_emi / profile.monthly_income if profile.monthly_income > 0 else 1
        if dti <= 0.20:
            scores["debt_health"] = 10
            advice["debt_health"] = f"Healthy debt-to-income ratio of {dti*100:.0f}%."
        elif dti <= 0.35:
            scores["debt_health"] = 6
            advice["debt_health"] = f"Moderate DTI at {dti*100:.0f}%. Try to reduce EMIs."
        elif dti <= 0.50:
            scores["debt_health"] = 3
            advice["debt_health"] = f"High DTI at {dti*100:.0f}%. Avoid taking new loans."
        else:
            scores["debt_health"] = 0
            advice["debt_health"] = f"Dangerous DTI at {dti*100:.0f}%. Debt restructuring needed."
    else:
        scores["debt_health"] = 7
        advice["debt_health"] = "No debt data provided. Assumed low debt."

    # 5. Tax Efficiency
    tax_tools = sum([bool(profile.uses_80c), bool(profile.uses_nps), bool(profile.uses_hra)])
    if tax_tools >= 3:
        scores["tax_efficiency"] = 10
        advice["tax_efficiency"] = "Excellent tax planning using 80C, NPS, and HRA."
    elif tax_tools == 2:
        scores["tax_efficiency"] = 7
        advice["tax_efficiency"] = "Good tax planning. Consider adding the third deduction."
    elif tax_tools == 1:
        scores["tax_efficiency"] = 4
        advice["tax_efficiency"] = "Minimal tax planning. Use 80C, NPS, and HRA."
    else:
        scores["tax_efficiency"] = 0
        advice["tax_efficiency"] = "No tax deductions used. You are overpaying tax."

    # 6. Retirement Readiness
    if profile.age and profile.target_retirement_age and profile.monthly_income and profile.monthly_expenses:
        years = profile.target_retirement_age - profile.age
        if years <= 0:
            scores["retirement_readiness"] = 10
            advice["retirement_readiness"] = "Already at or past retirement age."
        else:
            monthly_savings = profile.monthly_income - profile.monthly_expenses
            savings_rate = monthly_savings / profile.monthly_income if profile.monthly_income > 0 else 0
            if savings_rate >= 0.30:
                scores["retirement_readiness"] = 10
                advice["retirement_readiness"] = f"Strong savings rate of {savings_rate*100:.0f}%. On track."
            elif savings_rate >= 0.15:
                scores["retirement_readiness"] = 6
                advice["retirement_readiness"] = f"Savings rate {savings_rate*100:.0f}%. Target 30%."
            else:
                scores["retirement_readiness"] = max(0, int(savings_rate * 30))
                advice["retirement_readiness"] = f"Low savings rate of {savings_rate*100:.0f}%. Increase urgently."
    else:
        scores["retirement_readiness"] = 0
        advice["retirement_readiness"] = "Provide age, retirement age, income, and expenses."

    composite = round(sum(scores.values()) / len(scores), 1)

    if composite >= 8:
        verdict = "Excellent financial health. Keep it up!"
    elif composite >= 6:
        verdict = "Good financial health with some gaps to address."
    elif composite >= 4:
        verdict = "Fair financial health. Significant improvements needed."
    else:
        verdict = "Poor financial health. Immediate action required."

    return {
        "composite_score": composite,
        "scores": scores,
        "advice": advice,
        "verdict": verdict,
        "max_score": 10,
    }
