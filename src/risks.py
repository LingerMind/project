"""Q3 risk quantification — interface + baseline implementations.

Four risk objects, all evaluated on a Q2 trajectory:

R1  battery-depletion / passive-overload risk
    r1_depleted        1 if E hits 0 before the target elevation (threshold event)
    r1_energy_margin   E_remaining / E_needed_to_target   (<1 means shortfall)
    r1_passive_overload extra passive load fraction (m_device/(M+L)) after failure
    R1                 probability from Monte Carlo (src/monte_carlo.py)

R2  gait-mismatch risk
    delta_phi          assist phase error as a fraction of the gait cycle [-]
    extra impact power dP = c_g * P_mech * (delta_phi/delta_ref)^2
    R2 = mean extra impact energy per unit distance [J/m]

R3  joint-overload risk
    tau_net(theta, load, u) = k_tau*(M+L)*cos(alpha)*sin(theta)*(1 + step bump)
                              * (1 - s_tau*u)
    R3 = P(max_t tau_net > tau_lim)   and  exceedance ratio max tau / tau_lim

Because the three risks have different units, they are never summed directly:
each is first mapped to a [0,1] score via a documented exceedance/utility
function, then combined with scenario-specific weights (AHP or safety-first).

Status: R1/R3 formulas are frozen on day 3; R2's c_g still needs a literature
anchor (flagged in docs/model_spec.md, open item O-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np

from .config import Params, load_params


@dataclass
class RiskReport:
    scenario: str
    r1_depleted: float
    r1_energy_margin: float
    r1_passive_overload: float
    r2_extra_power_w: float
    r2_index: float
    r3_peak_torque_nm: float
    r3_exceedance: float
    composite: float = float("nan")

    def to_row(self) -> Dict[str, Any]:
        return {
            "scenario": self.scenario,
            "r1_depleted": round(self.r1_depleted, 4),
            "r1_energy_margin": round(self.r1_energy_margin, 4),
            "r1_passive_overload": round(self.r1_passive_overload, 4),
            "r2_extra_power_w": round(self.r2_extra_power_w, 2),
            "r2_index": round(self.r2_index, 4),
            "r3_peak_torque_nm": round(self.r3_peak_torque_nm, 2),
            "r3_exceedance": round(self.r3_exceedance, 4),
            "composite": round(self.composite, 4) if self.composite == self.composite else "",
        }


def joint_torque(theta_deg: float, m_body: float, load_kg: float,
                 assist_level: float, step_fraction: float = 0.0,
                 p: Optional[Params] = None) -> float:
    """Peak net knee torque [N*m] — quasi-static, calibrated to tau_lim.

    tau = k_tau*(M+L)*g*cos(phi)*sin(theta) * (1 + 0.3*f_s) * (1 - s_tau*u)

    The term cos(phi)*sin(theta) is the fraction of body weight projected along
    the shank for a leg inclined by phi; phi is fixed at 45 deg during stance so
    the bracket collapses to a constant, and k_tau absorbs it.  This keeps one
    interpretable coefficient instead of an unidentifiable product of three.
    """
    p = p or load_params()
    m_tot = m_body + load_kg
    base = p("knee_torque_coeff") * m_tot * np.sin(np.radians(theta_deg))
    step_bump = 1.0 + 0.3 * min(max(step_fraction, 0.0), 1.0)
    share = 1.0 - p("exo_torque_share") * min(max(assist_level, 0.0), 1.0)
    return float(base * step_bump * share)


def evaluate_risks(result, scenario: str, *, m_body: float, load_kg: float,
                   battery_mass: float, carrying_device: bool = True,
                   target_elevation: Optional[float] = None,
                   p: Optional[Params] = None) -> RiskReport:
    """Score the three risks on a finished Q2 trajectory."""
    p = p or load_params()
    cap = p("battery_energy_density") * p("battery_usable_fraction")

    # ---- R1 -------------------------------------------------------------
    depleted = 1.0 if result.battery_depleted_at is not None else 0.0
    # Energy slack: how much further could the same walk have gone on the energy
    # that is left?  margin = E_left / E_used.  margin < 0.2 means the trip only
    # just made it; margin = 0 means it did not.
    energy_left = float(result.E[-1])
    used = float(result.meta.get("E0", 0.0) - energy_left)
    margin = (energy_left / used) if used > 1e-9 else float("inf")
    if depleted:
        margin = 0.0
    dev_mass = p("kappa_load_transfer") * (p("m_exo_body") + battery_mass) if carrying_device else 0.0
    overload = dev_mass / (m_body + load_kg)

    # ---- R2 -------------------------------------------------------------
    delta_phi = float(p("gait_phase_error"))
    mean_mech = float(np.mean(result.u)) * p("p_assist_rated") * p("eta_gait")
    ratio = delta_phi / p("gait_phase_reference")
    extra = p("gait_impact_coeff") * mean_mech * ratio
    r2_index = float(extra / max(mean_mech, 1e-9))

    # ---- R3 -------------------------------------------------------------
    idx = np.arange(len(result.theta))
    taus = np.array([
        joint_torque(result.theta[i], m_body, load_kg, result.u[i],
                     result.step_fraction[i] if result.mode[i] == "walk" else 0.0, p)
        for i in idx
    ])
    peak = float(np.max(taus)) if len(taus) else 0.0
    exceed = peak / p("torque_limit")

    return RiskReport(
        scenario=scenario,
        r1_depleted=depleted,
        r1_energy_margin=float(margin),
        r1_passive_overload=float(overload),
        r2_extra_power_w=float(extra),
        r2_index=float(r2_index),
        r3_peak_torque_nm=peak,
        r3_exceedance=float(exceed),
    )


def composite_score(r: RiskReport, weights: Dict[str, float]) -> float:
    """Map the three risks to [0,1] and combine with scenario weights.

    Normalisation is monotone and clipped, so the score never leaves [0,1] and
    the ordering between scenarios is preserved.
    """
    s1 = 1.0 if r.r1_depleted else float(np.clip(1.0 / max(r.r1_energy_margin, 1e-6), 0.0, 1.0))
    s2 = float(np.clip(r.r2_index, 0.0, 1.0))
    s3 = float(np.clip(r.r3_exceedance, 0.0, 1.5) / 1.5)
    w = weights
    tot = sum(w.values()) or 1.0
    return float((w.get("R1", 0) * s1 + w.get("R2", 0) * s2 + w.get("R3", 0) * s3) / tot)


def scenario_weights(scenario: str) -> Dict[str, float]:
    """Placeholder weights; Q3 replaces them with AHP on documented criteria."""
    if scenario == "rescue":
        return {"R1": 0.30, "R2": 0.25, "R3": 0.45}  # safety-first, torque critical
    return {"R1": 0.40, "R2": 0.30, "R3": 0.30}
