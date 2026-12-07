from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np

from ..config import Params, load_params


@dataclass
class RiskReport:
    scenario: str
    r1_depleted: float
    r1_energy_margin: float
    r1_passive_overload: float
    r2_mismatch_event: float
    r2_severity: float
    r3_peak_torque_nm: float
    r3_exceedance: float
    composite: float = float("nan")
    r2_mismatch_power_w: float = 0.0
    r2_mismatch_energy_kj: float = 0.0

    def to_row(self) -> Dict[str, Any]:
        return {
            "scenario": self.scenario,
            "r1_depleted": round(self.r1_depleted, 4),
            "r1_energy_margin": round(self.r1_energy_margin, 4),
            "r1_passive_overload": round(self.r1_passive_overload, 4),
            "r2_mismatch_event": round(self.r2_mismatch_event, 4),
            "r2_severity": round(self.r2_severity, 4),
            "r3_peak_torque_nm": round(self.r3_peak_torque_nm, 2),
            "r3_exceedance": round(self.r3_exceedance, 4),
            "r2_mismatch_power_w": round(self.r2_mismatch_power_w, 2),
            "r2_mismatch_energy_kj": round(self.r2_mismatch_energy_kj, 2),
            "composite": round(self.composite, 4) if self.composite == self.composite else "",
        }


def joint_torque(theta_deg: float, m_body: float, load_kg: float,
                 assist_level: float, step_fraction: float = 0.0,
                 p: Optional[Params] = None) -> float:
    p = p or load_params()
    m_tot = m_body + load_kg
    unit = (
        p("knee_torque_flat")
        + p("knee_torque_slope") * np.sin(np.radians(theta_deg))
        + p("knee_torque_step") * min(max(step_fraction, 0.0), 1.0)
    )
    share = 1.0 - p("exo_torque_share") * min(max(assist_level, 0.0), 1.0)
    return float(m_tot * unit * share)


def torque_limit_assist(theta_deg: float, m_body: float, load_kg: float,
                        step_fraction: float, p: Optional[Params] = None) -> float:
    p = p or load_params()
    m_tot = m_body + load_kg
    unit = (
        p("knee_torque_flat")
        + p("knee_torque_slope") * np.sin(np.radians(theta_deg))
        + p("knee_torque_step") * min(max(step_fraction, 0.0), 1.0)
    )
    base = m_tot * unit
    if base <= p("torque_limit"):
        return 0.0
    with_assist = 1.0 - p("exo_torque_share")
    if m_tot * unit * with_assist > p("torque_limit"):
        return 1.0
    need = (1.0 - p("torque_limit") / base) / p("exo_torque_share")
    return float(min(max(need, 0.0), 1.0))


def evaluate_risks(result, scenario: str, *, m_body: float, load_kg: float,
                   battery_mass: float, carrying_device: bool = True,
                   target_elevation: Optional[float] = None,
                   phase_error: Optional[float] = None,
                   p: Optional[Params] = None) -> RiskReport:
    p = p or load_params()

    depleted = 1.0 if result.battery_depleted_at is not None else 0.0
    tgt = p("target_elevation") if target_elevation is None else target_elevation
    if depleted and result.max_elevation >= tgt - 1e-9:
        depleted = 0.0
    energy_left = float(result.E[-1])
    used = float(result.meta.get("E0", 0.0) - energy_left)
    margin = (energy_left / used) if used > 1e-9 else float("inf")
    if depleted:
        margin = 0.0
    dev_mass = p("kappa_load_transfer") * (p("m_exo_body") + battery_mass) if carrying_device else 0.0
    overload = dev_mass / (m_body + load_kg)

    delta_phi = float(p("gait_phase_error") if phase_error is None else phase_error)
    mismatch = 1.0 if delta_phi > p("gait_phase_reference") else 0.0
    walking = np.array([m == "walk" for m in result.mode])
    severity = float(np.mean(result.u[walking])) if walking.any() else 0.0

    taus = np.array([
        joint_torque(result.theta[i], m_body, load_kg, result.u[i],
                     result.step_fraction[i] if result.mode[i] == "walk" else 0.0, p)
        for i in range(len(result.theta))
    ])
    peak = float(np.max(taus)) if len(taus) else 0.0
    exceed = peak / p("torque_limit")
    p_mis = getattr(result, "P_mismatch", None)
    if p_mis is not None and len(p_mis):
        mis_power = float(np.mean(p_mis))
        mis_energy = float(np.trapezoid(p_mis, result.t) / 1000.0)
    else:
        mis_power = mis_energy = 0.0

    return RiskReport(
        scenario=scenario,
        r1_depleted=depleted,
        r1_energy_margin=float(margin),
        r1_passive_overload=float(overload),
        r2_mismatch_event=mismatch,
        r2_severity=severity,
        r3_peak_torque_nm=peak,
        r3_exceedance=float(exceed),
        r2_mismatch_power_w=mis_power,
        r2_mismatch_energy_kj=mis_energy,
    )


def weighted_components(r: RiskReport, weights: Dict[str, float]) -> Dict[str, float]:
    s1 = 1.0 if r.r1_depleted else 0.0
    s2 = float(np.clip(r.r2_mismatch_event * r.r2_severity, 0.0, 1.0))
    s3 = float(np.clip((r.r3_exceedance - 0.8) / 0.7, 0.0, 1.0))
    tot = sum(weights.values()) or 1.0
    return {
        "R1": float(weights.get("R1", 0) * s1 / tot),
        "R2": float(weights.get("R2", 0) * s2 / tot),
        "R3": float(weights.get("R3", 0) * s3 / tot),
    }


def composite_score(r: RiskReport, weights: Dict[str, float]) -> float:
    return float(sum(weighted_components(r, weights).values()))


def scenario_weights(scenario: str) -> Dict[str, float]:
    if scenario == "rescue":
        return {"R1": 0.30, "R2": 0.25, "R3": 0.45}
    return {"R1": 0.40, "R2": 0.30, "R3": 0.30}
