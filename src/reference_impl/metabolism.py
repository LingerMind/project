from __future__ import annotations

import math
from typing import Any, Dict, Optional

from ..config import Params, load_params
from ..units import grade_from_deg, percent_from_deg

_DEFAULT_PARAMS: Optional[Params] = None


def default_params() -> Params:
    global _DEFAULT_PARAMS
    if _DEFAULT_PARAMS is None:
        _DEFAULT_PARAMS = load_params()
    return _DEFAULT_PARAMS


def device_mass_carried(battery_mass: float, p: Params, carrying: bool = True) -> float:
    if not carrying:
        return 0.0
    return p("kappa_load_transfer") * (p("m_exo_body") + max(battery_mass, 0.0))


def effective_grade(theta_deg: float, step_height: float, step_fraction: float, p: Params) -> float:
    g = grade_from_deg(theta_deg)
    h_eff = max(step_height, 0.0) * min(max(step_fraction, 0.0), 1.0)
    return g * (1.0 + p("step_penalty_coeff") * h_eff / p("step_height_reference"))


def _acsm(m_body: float, m_move: float, v: float, g_eff: float, p: Params) -> tuple[float, float]:
    v_min = v * 60.0
    p_rest = p("rmr_w_per_kg") * m_body
    p_loco = (
        (p("acsm_speed") + p("acsm_grade") * g_eff)
        * v_min * m_move * p("o2_energy_equivalent") / 60.0
    )
    return p_rest + p_loco, p_rest


def _pandolf(m_body: float, m_move: float, v: float, theta_deg: float, p: Params) -> tuple[float, float]:
    w = m_body
    load = max(m_move - m_body, 0.0)
    g_pct = percent_from_deg(theta_deg)
    p_stand = p("pandolf_c1") * w
    p_move = (
        p("pandolf_c2") * (w + load) * (load / w) ** 2
        + p("pandolf_terrain_eta") * (w + load) * (p("pandolf_c3") * v ** 2 + p("pandolf_c4") * v * g_pct)
    )
    return p_stand + p_move, p_stand


def _minetti(m_move: float, v: float, g_eff: float, p: Params) -> tuple[float, float]:
    c = p("minetti_coeffs")
    cost = sum(float(ck) * g_eff ** (5 - k) for k, ck in enumerate(c))
    cost = max(cost, 0.0)
    p_total = cost * m_move * v
    p_rest = max(float(c[-1]), 0.0) * m_move * v
    return p_total, min(p_rest, p_total)


BASE_MODELS = ("acsm", "pandolf", "minetti")


def power_breakdown(
    m_body: float,
    load_kg: float,
    v_mps: float,
    theta_deg: float,
    *,
    fatigue: float = 0.0,
    assist_level: float = 0.0,
    step_height: float = 0.0,
    step_fraction: float = 0.0,
    battery_mass: float = 0.0,
    carrying_device: bool = False,
    model: str = "acsm",
    phase_error: float = 0.0,
    p: Optional[Params] = None,
) -> Dict[str, Any]:
    p = p or default_params()
    if model not in BASE_MODELS:
        raise ValueError(f"model must be one of {BASE_MODELS}, got {model!r}")
    if not (0.0 <= v_mps <= 5.0):
        raise ValueError(f"walking speed {v_mps} m/s outside a plausible range")

    m_dev = device_mass_carried(battery_mass, p, carrying_device)
    m_move = m_body + max(load_kg, 0.0) + m_dev
    g_eff = effective_grade(theta_deg, step_height, step_fraction, p)

    if model == "acsm":
        p_met0, p_rest = _acsm(m_body, m_move, v_mps, g_eff, p)
    elif model == "pandolf":
        p_met0, p_rest = _pandolf(m_body, m_move, v_mps, theta_deg, p)
    else:
        p_met0, p_rest = _minetti(m_move, v_mps, g_eff, p)

    p_loco0 = max(p_met0 - p_rest, 0.0)
    f = min(max(fatigue, 0.0), 1.0)
    p_loco = p_loco0 * (1.0 + p("beta_fatigue_energy") * f)
    p_met = p_rest + p_loco

    u = min(max(assist_level, 0.0), 1.0)
    p_mech = p_elec = p_save = 0.0
    if carrying_device and u > 0.0:
        p_grav = m_move * p("g") * v_mps * math.sin(math.radians(theta_deg))
        p_mech = u * min(p("p_assist_rated"), p("alpha_grav") * p_grav) * p("eta_gait")
        p_elec = p_mech / p("eta_mech") + p("p_electronics_idle")
        p_save = min(
            p("chi_metabolic_replacement") * p_mech,
            p("max_saving_fraction") * p_loco,
            p_loco,
        )
    elif carrying_device:
        p_elec = p("p_electronics_idle")

    delta_p_mis = 0.0
    if carrying_device and u > 0.0 and phase_error > p("gait_phase_reference"):
        delta_p_mis = (
            p("mismatch_impact_coeff") * u
            * (phase_error / p("gait_phase_reference") - 1.0) * p_mech
        )

    if carrying_device and m_dev > 0.0:
        p_met_noload = power_breakdown(
            m_body, load_kg, v_mps, theta_deg, fatigue=fatigue, assist_level=0.0,
            step_height=step_height, step_fraction=step_fraction,
            battery_mass=0.0, carrying_device=False, model=model, p=p,
        )["P_met"]
    else:
        p_met_noload = p_met
    device_cost = p_met - p_met_noload

    return {
        "P_met": p_met - p_save + delta_p_mis,
        "P_rest": p_rest,
        "P_loco": p_loco,
        "P_mech": p_mech,
        "P_elec": p_elec,
        "P_save": p_save,
        "P_mismatch": delta_p_mis,
        "device_cost": device_cost,
        "net_gain": p_save - device_cost,
        "m_move": m_move,
        "grade_eff": g_eff,
        "P_met_before_assist": p_met,
        "P_met_without_device": p_met_noload,
    }


def metabolic_power(
    m_body: float,
    load_kg: float,
    v_mps: float,
    theta_deg: float,
    *,
    fatigue: float = 0.0,
    assist_level: float = 0.0,
    step_height: float = 0.0,
    step_fraction: float = 0.0,
    battery_mass: float = 0.0,
    carrying_device: bool = False,
    model: str = "acsm",
    phase_error: float = 0.0,
    p: Optional[Params] = None,
) -> float:
    return power_breakdown(
        m_body, load_kg, v_mps, theta_deg,
        fatigue=fatigue, assist_level=assist_level,
        step_height=step_height, step_fraction=step_fraction,
        battery_mass=battery_mass, carrying_device=carrying_device,
        model=model, phase_error=phase_error, p=p,
    )["P_met"]


def electrical_power(**kwargs) -> float:
    return power_breakdown(**kwargs)["P_elec"]


def intensity(m_body: float, p_met: float, p: Optional[Params] = None) -> float:
    p = p or default_params()
    return (p_met / m_body) / p("intensity_reference")
