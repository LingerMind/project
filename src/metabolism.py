"""Q1 metabolic energy model: no exoskeleton / with active assistance.

Three layers
------------
1. Base empirical locomotion model, selectable by ``model=``:
     "acsm"     ACSM walking equation  -> primary model   (treadmill-derived)
     "pandolf"  Pandolf (1977) load-carriage equation -> cross-check
     "minetti"  Minetti (2002) cost-of-transport polynomial -> steep-slope check
2. Terrain corrections: step penalty (riser height x step coverage) and fatigue
   amplification of the locomotion term.
3. Exoskeleton layer: converts the control command u into *mechanical* assist
   power, then into the *metabolic* saving of the human, and separately into the
   *electrical* power drawn from the battery.  The three quantities are never
   conflated: the battery only pays P_elec, the human only feels P_save.

Key equations (see docs/model_spec.md for the full derivation)
-------------------------------------------------------------
ACSM:  VO2 [ml/min] = a0*M + a1*v_min*(M+L) + a2*v_min*G_eff*(M+L)
       P_met [W]    = VO2 * e_O2 / 60
Pandolf: P [W] = p1*W + p2*(W+L)*(L/W)^2 + eta*(W+L)*(p3*v^2 + p4*v*G_pct)
Minetti: P [W] = C(G) * m_move * v,  C(G) = sum c_k G^k  [J/(kg*m)]
Step:   G_eff = G * (1 + c_s * h_s*f_s / h_ref)
Fatigue:P_met = P_rest + P_loco * (1 + beta_F*F)
Assist: P_mech = u * P_max * eta_g
        P_save = min(chi*P_mech, s_max*P_loco, P_met - P_rest)
        P_elec = P_mech/eta_m + P_idle
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

from .config import Params, load_params
from .units import grade_from_deg, percent_from_deg

_DEFAULT_PARAMS: Optional[Params] = None


def default_params() -> Params:
    global _DEFAULT_PARAMS
    if _DEFAULT_PARAMS is None:
        _DEFAULT_PARAMS = load_params()
    return _DEFAULT_PARAMS


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def device_mass_carried(battery_mass: float, p: Params, carrying: bool = True) -> float:
    """Mass of the exoskeleton actually paid for metabolically.

    A hip-mounted frame routes part of its weight straight to the ground through
    the legs, so only kappa*(body + battery) behaves like carried load.
    After the battery dies the frame and the depleted pack are still carried.
    """
    if not carrying:
        return 0.0
    return p("kappa_load_transfer") * (p("m_exo_body") + max(battery_mass, 0.0))


def effective_grade(theta_deg: float, step_height: float, step_fraction: float, p: Params) -> float:
    """Grade augmented by the loss of elastic energy return on stairs."""
    g = grade_from_deg(theta_deg)
    h_eff = max(step_height, 0.0) * min(max(step_fraction, 0.0), 1.0)
    return g * (1.0 + p("step_penalty_coeff") * h_eff / p("step_height_reference"))


# --------------------------------------------------------------------------
# base models — each returns (P_met_W, P_rest_W) before fatigue
# --------------------------------------------------------------------------
def _acsm(m_body: float, m_move: float, v: float, g_eff: float, p: Params) -> tuple[float, float]:
    v_min = v * 60.0
    e = p("o2_energy_equivalent")
    vo2_rest = p("acsm_rest") * m_body
    vo2_loco = (p("acsm_speed") + p("acsm_grade") * g_eff) * v_min * m_move
    return (vo2_rest + vo2_loco) * e / 60.0, vo2_rest * e / 60.0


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
    c = p("minetti_coeffs")  # ordered i^5, i^4, ..., i^0
    cost = sum(float(ck) * g_eff ** (5 - k) for k, ck in enumerate(c))  # J/(kg*m)
    cost = max(cost, 0.0)
    p_total = cost * m_move * v
    # Minetti's cost already includes the basal term; report the level-ground
    # share as the "rest" component for a consistent fatigue split.
    p_rest = max(float(c[-1]), 0.0) * m_move * v
    return p_total, min(p_rest, p_total)


BASE_MODELS = ("acsm", "pandolf", "minetti")


# --------------------------------------------------------------------------
# public interface (frozen 12/3 for Q1, consumed by Q2-Q4)
# --------------------------------------------------------------------------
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
    p: Optional[Params] = None,
) -> Dict[str, Any]:
    """Full power budget at one instant.

    Returns
    -------
    dict with
        P_met        human metabolic power actually spent [W]
        P_rest       resting share of it [W]
        P_loco       locomotion share (subject to fatigue) [W]
        P_mech       mechanical assist delivered to the limb [W]
        P_elec       electrical power drawn from the battery [W]
        P_save       metabolic power saved by the user [W]
        net_gain     P_save - extra cost caused by device mass [W]
        m_move       total mass being moved [kg]
        grade_eff    step-corrected grade [-]
    """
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

    # --- exoskeleton layer -------------------------------------------------
    u = min(max(assist_level, 0.0), 1.0)
    p_mech = p_elec = p_save = 0.0
    if carrying_device and u > 0.0:
        # The actuator can only share the *gravitational* part of the work; on
        # flat ground there is nothing to assist, on stairs the extra lifting is
        # shared as well.  This makes the useful assist power slope-dependent
        # instead of a constant, which is what commercial devices do.
        g_plain = grade_from_deg(theta_deg)
        aug = (g_eff / g_plain) if g_plain > 1e-6 else 1.0
        p_grav = m_move * p("g") * v_mps * math.sin(math.radians(theta_deg)) * aug
        p_mech = u * min(p("p_assist_rated"), p("alpha_grav") * p_grav) * p("eta_gait")
        p_elec = p_mech / p("eta_mech") + p("p_electronics_idle")
        p_save = min(
            p("chi_metabolic_replacement") * p_mech,
            p("max_saving_fraction") * p_loco,
            p_loco,
        )
    elif carrying_device:
        p_elec = p("p_electronics_idle")  # powered on, no assist

    # extra cost of hauling the device, evaluated with no device at all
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
        "P_met": p_met - p_save,
        "P_rest": p_rest,
        "P_loco": p_loco,
        "P_mech": p_mech,
        "P_elec": p_elec,
        "P_save": p_save,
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
    p: Optional[Params] = None,
) -> float:
    """Human metabolic power [W] — the single entry point used by Q1-Q4."""
    return power_breakdown(
        m_body, load_kg, v_mps, theta_deg,
        fatigue=fatigue, assist_level=assist_level,
        step_height=step_height, step_fraction=step_fraction,
        battery_mass=battery_mass, carrying_device=carrying_device,
        model=model, p=p,
    )["P_met"]


def electrical_power(**kwargs) -> float:
    """Battery electrical draw [W] for the same operating point."""
    return power_breakdown(**kwargs)["P_elec"]


def intensity(m_body: float, p_met: float, p: Optional[Params] = None) -> float:
    """Normalised exercise intensity used by the fatigue equation [-].

    phi = 1 corresponds to the reference rate (default 6 W/kg), roughly 60-65 %
    of VO2max for the reference users.
    """
    p = p or default_params()
    return (p_met / m_body) / p("intensity_reference")
