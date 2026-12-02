"""Unit conventions and conversions.

Single rule for the whole project:
  * length m, mass kg, time s (fatigue terms in min), power W, energy Wh,
    torque N*m, angle deg at the interface / rad inside formulas.

The most common bug in this kind of model is mixing
    (a) slope angle [deg] and grade [-], and
    (b) metabolic power [W] and electrical battery power [W].
Both conversions are therefore centralised here and must never be re-derived
inside other modules.
"""

from __future__ import annotations

import math

DEG = math.pi / 180.0


# ---------------------------------------------------------------- angles -----
def deg2rad(theta_deg: float) -> float:
    """Slope angle in degrees -> radians."""
    return theta_deg * DEG


def grade_from_deg(theta_deg: float) -> float:
    """Slope angle [deg] -> grade G = tan(theta) [-], i.e. rise / run.

    ACSM's walking equation expects this *decimal* grade, not percent.
    """
    return math.tan(deg2rad(theta_deg))


def percent_from_deg(theta_deg: float) -> float:
    """Slope angle [deg] -> grade in percent, as required by Pandolf (1977)."""
    return 100.0 * grade_from_deg(theta_deg)


# ------------------------------------------------------------------ time -----
def min2s(t_min: float) -> float:
    return 60.0 * t_min


def s2min(t_s: float) -> float:
    return t_s / 60.0


# ---------------------------------------------------------------- energy -----
def w_to_wh_per_s(p_w: float) -> float:
    """Power [W] -> energy rate in Wh per second (1 W = 1 J/s)."""
    return p_w / 3600.0


def wh_to_j(e_wh: float) -> float:
    return e_wh * 3600.0


def vo2_to_power(vo2_ml_per_min: float, e_o2_j_per_ml: float = 20.1) -> float:
    """Whole-body oxygen uptake [ml/min] -> metabolic power [W]."""
    return vo2_ml_per_min * e_o2_j_per_ml / 60.0


def power_per_kg(p_w: float, mass_kg: float) -> float:
    """Mass-specific metabolic rate [W/kg]; guard against zero mass."""
    if mass_kg <= 0:
        raise ValueError(f"mass must be positive, got {mass_kg}")
    return p_w / mass_kg


# -------------------------------------------------------------- vertical -----
def vertical_speed(v_mps: float, theta_deg: float) -> float:
    """Climbing rate [m/s] for a path speed measured along the slope."""
    return v_mps * math.sin(deg2rad(theta_deg))


def horizontal_speed(v_mps: float, theta_deg: float) -> float:
    """Horizontal component [m/s] of a path speed along the slope."""
    return v_mps * math.cos(deg2rad(theta_deg))


def path_speed_from_vertical(v_vert: float, theta_deg: float) -> float:
    """Path speed that yields a given vertical climbing rate."""
    s = math.sin(deg2rad(theta_deg))
    if s <= 1e-9:
        raise ValueError("vertical speed undefined on flat ground")
    return v_vert / s
