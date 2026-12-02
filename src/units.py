from __future__ import annotations

import math

DEG = math.pi / 180.0


def deg2rad(theta_deg: float) -> float:
    return theta_deg * DEG


def grade_from_deg(theta_deg: float) -> float:
    return math.tan(deg2rad(theta_deg))


def percent_from_deg(theta_deg: float) -> float:
    return 100.0 * grade_from_deg(theta_deg)


def min2s(t_min: float) -> float:
    return 60.0 * t_min


def s2min(t_s: float) -> float:
    return t_s / 60.0


def w_to_wh_per_s(p_w: float) -> float:
    return p_w / 3600.0


def wh_to_j(e_wh: float) -> float:
    return e_wh * 3600.0


def vo2_to_power(vo2_ml_per_min: float, e_o2_j_per_ml: float = 20.1) -> float:
    return vo2_ml_per_min * e_o2_j_per_ml / 60.0


def power_per_kg(p_w: float, mass_kg: float) -> float:
    if mass_kg <= 0:
        raise ValueError(f"mass must be positive, got {mass_kg}")
    return p_w / mass_kg


def vertical_speed(v_mps: float, theta_deg: float) -> float:
    return v_mps * math.sin(deg2rad(theta_deg))


def horizontal_speed(v_mps: float, theta_deg: float) -> float:
    return v_mps * math.cos(deg2rad(theta_deg))


def path_speed_from_vertical(v_vert: float, theta_deg: float) -> float:
    s = math.sin(deg2rad(theta_deg))
    if s <= 1e-9:
        raise ValueError("vertical speed undefined on flat ground")
    return v_vert / s
