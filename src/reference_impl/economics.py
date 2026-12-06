from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from ..config import Params, load_params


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

    exo_range = p.range("cost_exo_unit")
    bat_range = p.range("cost_battery_per_wh")
    mnt_range = p.range("cost_maintenance_ratio")
    return {
        "low": make("low", float(exo_range[0]), float(bat_range[0]), float(mnt_range[0])),
        "base": make("base", p("cost_exo_unit"), p("cost_battery_per_wh"), p("cost_maintenance_ratio")),
        "high": make("high", float(exo_range[1]), float(bat_range[1]), float(mnt_range[1])),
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
