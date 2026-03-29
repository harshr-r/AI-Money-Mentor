from __future__ import annotations
from core.state import TaxProfile

OLD_REGIME_SLABS = [(250000, 0.0), (500000, 0.05), (1000000, 0.20), (float("inf"), 0.30)]
NEW_REGIME_SLABS = [(300000, 0.0), (600000, 0.05), (900000, 0.10), (1200000, 0.15), (1500000, 0.20), (float("inf"), 0.30)]
STANDARD_DEDUCTION_OLD = 50000
STANDARD_DEDUCTION_NEW = 75000
CESS = 0.04


def _apply_slabs(taxable: float, slabs: list) -> float:
    tax = 0.0
    prev = 0
    for limit, rate in slabs:
        if taxable <= prev:
            break
        chunk = min(taxable, limit) - prev
        tax += chunk * rate
        prev = limit
    return tax


def _rebate_87a(tax: float, taxable: float, regime: str) -> float:
    limit = 500000 if regime == "old" else 700000
    return 0.0 if taxable <= limit else tax


def _hra_exemption(basic: float, hra: float, rent: float, metro: bool) -> float:
    if not all([basic, hra, rent]):
        return 0.0
    factor = 0.50 if metro else 0.40
    return max(0, min(hra, rent - 0.10 * basic, factor * basic))


def calculate_tax_plan(profile: TaxProfile) -> dict:
    gross = profile.total_annual_income or 0.0
    if not gross and profile.basic_salary:
        gross = profile.basic_salary * 2
    if gross <= 0:
        return {"error": "Please provide your total annual income."}

    hra = 0.0
    if profile.basic_salary and profile.hra_received and profile.rent_paid:
        hra = _hra_exemption(profile.basic_salary, profile.hra_received, profile.rent_paid, profile.metro_city or False)

    old_ded = STANDARD_DEDUCTION_OLD + hra + min(profile.investments_80c or 0, 150000) + min(profile.health_insurance_80d or 0, 25000) + min(profile.nps_80ccd or 0, 50000)
    old_taxable = max(gross - old_ded, 0)
    old_tax = _rebate_87a(_apply_slabs(old_taxable, OLD_REGIME_SLABS), old_taxable, "old")
    old_final = round(old_tax * (1 + CESS), 2)

    new_ded = STANDARD_DEDUCTION_NEW
    new_taxable = max(gross - new_ded, 0)
    new_tax = _rebate_87a(_apply_slabs(new_taxable, NEW_REGIME_SLABS), new_taxable, "new")
    new_final = round(new_tax * (1 + CESS), 2)

    recommended = "old" if old_final < new_final else "new"
    savings = round(abs(old_final - new_final), 2)

    missed = []
    if (profile.investments_80c or 0) < 150000:
        missed.append(f"Rs {150000 - (profile.investments_80c or 0):,.0f} more in 80C (ELSS, PPF, LIC)")
    if not (profile.nps_80ccd and profile.nps_80ccd > 0):
        missed.append("Rs 50,000 via NPS (80CCD 1B) — extra beyond 80C limit")
    if not (profile.health_insurance_80d and profile.health_insurance_80d > 0):
        missed.append("Rs 25,000 under 80D for health insurance premium")

    return {
        "gross_income": round(gross, 2),
        "old_regime": {"deductions": round(old_ded, 2), "taxable_income": round(old_taxable, 2), "tax_payable": old_final, "hra_exemption": round(hra, 2)},
        "new_regime": {"deductions": STANDARD_DEDUCTION_NEW, "taxable_income": round(new_taxable, 2), "tax_payable": new_final},
        "recommended_regime": recommended,
        "tax_savings_by_switching": savings,
        "missed_deductions": missed,
        "effective_rate_old": round(old_final / gross * 100, 2) if gross > 0 else 0,
        "effective_rate_new": round(new_final / gross * 100, 2) if gross > 0 else 0,
    }
