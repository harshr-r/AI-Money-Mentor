from __future__ import annotations
from typing import Any, Annotated, Optional
from langgraph.graph.message import add_messages
from pydantic import BaseModel, ConfigDict, Field
from typing import TypedDict


class UserFinancialState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    age: Optional[int] = Field(default=None, ge=0)
    income: Optional[float] = Field(default=None, ge=0)
    target_retirement_age: Optional[int] = Field(default=None, ge=0)
    current_mf_corpus: Optional[float] = Field(default=None, ge=0)
    monthly_draw_today: Optional[float] = Field(default=None, ge=0)


class TaxProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    basic_salary: Optional[float] = Field(default=None, ge=0)
    hra_received: Optional[float] = Field(default=None, ge=0)
    rent_paid: Optional[float] = Field(default=None, ge=0)
    metro_city: Optional[bool] = Field(default=None)
    investments_80c: Optional[float] = Field(default=None, ge=0)
    health_insurance_80d: Optional[float] = Field(default=None, ge=0)
    nps_80ccd: Optional[float] = Field(default=None, ge=0)
    other_income: Optional[float] = Field(default=None, ge=0)
    total_annual_income: Optional[float] = Field(default=None, ge=0)


class HealthProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    monthly_income: Optional[float] = Field(default=None, ge=0)
    monthly_expenses: Optional[float] = Field(default=None, ge=0)
    liquid_savings: Optional[float] = Field(default=None, ge=0)
    has_life_insurance: Optional[bool] = Field(default=None)
    has_health_insurance: Optional[bool] = Field(default=None)
    total_debt_emi: Optional[float] = Field(default=None, ge=0)
    has_mf_investments: Optional[bool] = Field(default=None)
    has_fd_investments: Optional[bool] = Field(default=None)
    has_gold_investments: Optional[bool] = Field(default=None)
    uses_80c: Optional[bool] = Field(default=None)
    uses_nps: Optional[bool] = Field(default=None)
    uses_hra: Optional[bool] = Field(default=None)
    age: Optional[int] = Field(default=None, ge=0)
    target_retirement_age: Optional[int] = Field(default=None, ge=0)


class MFHolding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fund_name: str
    amount: float
    fund_type: Optional[str] = None


class LifeEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: Optional[str] = None
    event_amount: Optional[float] = None
    description: Optional[str] = None


class GraphState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    intent: str
    financial_profile: UserFinancialState
    tax_profile: TaxProfile
    health_profile: HealthProfile
    mf_holdings: list[MFHolding]
    life_event: LifeEvent
    missing_fields: list[str]
    calculated_plan: dict[str, Any]
    health_plan: dict[str, Any]
    tax_plan: dict[str, Any]
    mf_plan: dict[str, Any]
    life_event_plan: dict[str, Any]
    compliance_passed: bool
    error: Optional[str]