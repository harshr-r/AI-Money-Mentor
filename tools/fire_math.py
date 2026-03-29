from __future__ import annotations

from core.state import UserFinancialState

INFLATION_RATE = 0.06
EQUITY_RETURN = 0.12
SAFE_WITHDRAWAL_RATE = 0.04


def _require(value, name):
    if value is None:
        raise ValueError(f"Missing required field: {name}")
    return float(value)


def calculate_fire_plan(profile: UserFinancialState) -> dict:
    """
    Calculate FIRE plan using:
    - Inflation-adjusted expenses
    - 4% withdrawal rule
    - SIP required to reach corpus
    """

    age = int(_require(profile.age, "age"))
    target_age = int(_require(profile.target_retirement_age, "target_retirement_age"))
    monthly_draw = _require(profile.monthly_draw_today, "monthly_draw_today")

    income = profile.income
    current_corpus = float(profile.current_mf_corpus or 0.0)

    # -------- VALIDATION --------
    if target_age <= age:
        raise ValueError("Retirement age must be greater than current age")

    years = target_age - age

    # -------- INFLATION ADJUSTED EXPENSE --------
    fv_monthly_expense = monthly_draw * ((1 + INFLATION_RATE) ** years)

    # -------- TARGET CORPUS --------
    annual_expense = fv_monthly_expense * 12
    target_corpus = annual_expense / SAFE_WITHDRAWAL_RATE

    # Add safety buffer (10%)
    target_corpus *= 1.1

    # -------- EXISTING INVESTMENTS --------
    fv_existing = current_corpus * ((1 + EQUITY_RETURN) ** years)

    shortfall = max(target_corpus - fv_existing, 0.0)

    # -------- SIP CALCULATION --------
    months = years * 12

    if months == 0:
        sip = shortfall
    else:
        monthly_return = (1 + EQUITY_RETURN) ** (1 / 12) - 1
        factor = ((1 + monthly_return) ** months - 1) / monthly_return
        sip = shortfall / factor if factor > 0 else shortfall

    # -------- RATIO --------
    ratio = None
    feasible = None

    if income and income > 0:
        monthly_income = income / 12
        ratio = sip / monthly_income
        feasible = ratio <= 0.5

    # -------- GLIDEPATH --------
    if years > 20:
        glide = "80% Equity / 20% Debt"
    elif years > 10:
        glide = "70% Equity / 30% Debt"
    else:
        glide = "60% Equity / 40% Debt"

    return {
        "target_corpus": round(target_corpus, 2),
        "fv_existing_investments": round(fv_existing, 2),
        "required_sip": round(sip, 2),
        "sip_to_income_ratio": round(ratio, 4) if ratio is not None else None,
        "is_feasible": feasible,
        "glidepath_suggestion": glide,
    }