"""Q4 cost-benefit model for scenic-area deployment.

All monetary inputs are *scenario assumptions* (see config/parameters.yaml,
type=assumption) and are never presented as market quotations.

Annualised cost per device
    C_year = C_x/T_life + m_b*C_b/T_life + r_m*C_x + n_trip*N_day*C_l
Cost per serviced trip
    c_trip = C_year / (n_trip*N_day*utilisation)

Benefit per trip
    * energy relief for the user:  dE_met = (P_met,noexo - P_met,exo) * t_trip
    * success-rate gain:           dP_success = P_reach(exo) - P_reach(no exo)
    * risk reduction:              dR = R_noexo - R_exo  (from src/risks.py)
    * revenue proxy:               B_trip (rental or willingness to pay)

Benefit-cost ratio
    BCR = (B_trip + lambda_E*dE_met + lambda_S*dP_success + lambda_R*dR) / c_trip
where the lambdas convert physical units into money and are explicit policy
weights, not hidden constants.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from .config import Params, load_params


@dataclass
class CostScenario:
    name: str
    cost_exo_unit: float
    cost_battery_per_wh: float
    maintenance_ratio: float
    labor_per_swap: float
    device_life_years: float
    trips_per_day: float
    operating_days: float
    revenue_per_trip: float


def scenarios_from_params(p: Optional[Params] = None) -> Dict[str, CostScenario]:
    """Low / base / high cost bundles built from the master table."""
    p = p or load_params()

    def make(name: str, exo: float, batt: float, maint: float) -> CostScenario:
        return CostScenario(
            name=name,
            cost_exo_unit=exo,
            cost_battery_per_wh=batt,
            maintenance_ratio=maint,
            labor_per_swap=p("cost_labor_per_swap"),
            device_life_years=p("device_life_years"),
            trips_per_day=p("trips_per_device_day"),
            operating_days=p("operating_days"),
            revenue_per_trip=p("ticket_benefit_per_trip"),
        )

    return {
        "low": make("low", 5000.0, 0.8, 0.08),
        "base": make("base", p("cost_exo_unit"), p("cost_battery_per_wh"), p("cost_maintenance_ratio")),
        "high": make("high", 15000.0, 1.5, 0.18),
    }


def annual_cost(s: CostScenario, battery_mass: float, p: Optional[Params] = None) -> Dict[str, float]:
    p = p or load_params()
    density = p("battery_energy_density")
    capex = s.cost_exo_unit / s.device_life_years
    battery = battery_mass * density * s.cost_battery_per_wh / s.device_life_years
    maintenance = s.maintenance_ratio * s.cost_exo_unit
    labor = s.trips_per_day * s.operating_days * s.labor_per_swap
    total = capex + battery + maintenance + labor
    return {
        "capex_per_year": capex,
        "battery_per_year": battery,
        "maintenance_per_year": maintenance,
        "labor_per_year": labor,
        "total_per_year": total,
        "trips_per_year": s.trips_per_day * s.operating_days,
        "cost_per_trip": total / (s.trips_per_day * s.operating_days),
    }


def benefit_cost_ratio(
    cost: Dict[str, float],
    revenue_per_trip: float,
    metabolic_relief_kj: float,
    lambda_energy: float = 0.0,
    success_gain: float = 0.0,
    lambda_success: float = 0.0,
    risk_reduction: float = 0.0,
    lambda_risk: float = 0.0,
) -> Dict[str, float]:
    """BCR with explicit, documented conversion weights (defaults: revenue only)."""
    benefit = (
        revenue_per_trip
        + lambda_energy * metabolic_relief_kj
        + lambda_success * success_gain
        + lambda_risk * risk_reduction
    )
    bcr = benefit / cost["cost_per_trip"] if cost["cost_per_trip"] > 0 else float("inf")
    return {
        "benefit_per_trip": benefit,
        "cost_per_trip": cost["cost_per_trip"],
        "bcr": bcr,
        "break_even_trips_per_year": cost["total_per_year"] / benefit if benefit > 0 else float("inf"),
    }


def fleet(
    n_devices: int, cost: Dict[str, float], benefit: Dict[str, float],
    initial_investment_per_device: float = 0.0,
) -> Dict[str, float]:
    """Scale a single-device result to a fleet."""
    annual_cost = cost["total_per_year"] * n_devices
    annual_benefit = benefit["benefit_per_trip"] * cost["trips_per_year"] * n_devices
    profit = annual_benefit - annual_cost
    investment = initial_investment_per_device * n_devices
    return {
        "devices": n_devices,
        "annual_cost": annual_cost,
        "annual_benefit": annual_benefit,
        "annual_profit": profit,
        "payback_years": (investment / profit) if profit > 0 else float("inf"),
    }
