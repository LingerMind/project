from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

from ..config import Config
from ..io_utils import RunLog, set_log_dir, write_csv
from ..terrain import TerrainProfile
from . import control, dynamics, optimization, risks
from .param_proxy import PatchedParams
from .paths import LOGS, TABLES, ensure_dirs

POLICY_GRID: List[Dict[str, Any]] = [
    {"name": "state_aware", "theta_on": 3.0, "theta_full": 15.0, "u_max": 0.50},
    {"name": "state_aware", "theta_on": 3.0, "theta_full": 15.0, "u_max": 0.75},
    {"name": "state_aware", "theta_on": 6.0, "theta_full": 18.0, "u_max": 0.30},
    {"name": "state_aware", "theta_on": 6.0, "theta_full": 18.0, "u_max": 0.50},
    {"name": "state_aware", "theta_on": 6.0, "theta_full": 18.0, "u_max": 0.75},
    {"name": "state_aware", "theta_on": 6.0, "theta_full": 18.0, "u_max": 0.90},
    {"name": "state_aware", "theta_on": 8.0, "theta_full": 20.0, "u_max": 0.75},
    {"name": "state_aware", "theta_on": 8.0, "theta_full": 20.0, "u_max": 0.90},
    {"name": "state_aware", "theta_on": 10.0, "theta_full": 22.0, "u_max": 0.60},
    {"name": "state_aware", "theta_on": 10.0, "theta_full": 22.0, "u_max": 0.90},
    {"name": "slope_threshold", "theta_on": 8.0, "u_max": 0.85},
    {"name": "constant", "level": 0.50},
]

MASSES = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]


def r1_boundary(cfg: Config) -> List[Dict[str, Any]]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    rows = []
    for scenario in ("tourist", "rescue"):
        user = cfg["user_scenarios"][scenario]
        for m_b in MASSES:
            res = dynamics.simulate_climb(
                float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
                terrain, battery_mass=m_b,
                assist_policy=control.with_torque_limit(
                    control.state_aware(), float(user["m_body"]), float(user["load_kg"]), terrain, p
                ),
                rest_policy=dict(user["rest_policy"]), p=p, dt=2.0,
            )
            used = res.energy_used_wh
            left = float(res.E[-1])
            rows.append({
                "scenario": scenario,
                "battery_mass_kg": m_b,
                "usable_wh": round(res.meta["E0"], 1),
                "energy_used_wh": round(used, 1),
                "energy_left_wh": round(left, 1),
                "energy_margin_ratio": round(left / used, 3) if used > 1e-9 else "",
                "trip_multiplier_before_depletion": round(res.meta["E0"] / used, 3) if used > 1e-9 else "",
                "stop_reason": res.stop_reason,
                "max_elevation_m": round(res.max_elevation, 1),
            })
    return rows


def r2_threshold_curve(p) -> List[Dict[str, Any]]:
    lo, hi = p.range("gait_phase_error")
    severity_ref = 0.58
    rows = []
    for crit in np.arange(0.04, 0.201, 0.01):
        prob = max((hi - max(crit, lo)) / (hi - lo), 0.0) if hi > lo else 0.0
        rows.append({
            "delta_crit": round(float(crit), 3),
            "assumed_range": f"[{lo}, {hi}]",
            "p_mismatch_uniform": round(float(prob), 4),
            "severity_reference_u": severity_ref,
            "expected_contribution": round(float(prob) * severity_ref, 4),
        })
    return rows


def layering_gap(cfg: Config) -> List[Dict[str, Any]]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    out = []
    for scenario in ("tourist", "rescue"):
        user = cfg["user_scenarios"][scenario]
        kwargs = dict(scenario=scenario, rest_policy=dict(user["rest_policy"]), p=p, dt=2.0)
        for label, nominal in (
            ("default=state_aware", {"name": "state_aware"}),
            ("default=constant0.5", {"name": "constant", "level": 0.5}),
        ):
            res = optimization.compare_joint_vs_hierarchical(
                float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
                terrain, MASSES, POLICY_GRID, nominal_policy=nominal, **kwargs,
            )
            out.append({
                "scenario": scenario,
                "nominal_policy": label,
                "joint_objective": round(res["joint"].objective, 5),
                "joint_battery_kg": res["joint"].battery_mass,
                "joint_policy": f'{res["joint"].policy_name} {res["joint"].policy_params}',
                "battery_first_objective": round(res["hier_battery_first"].objective, 5),
                "battery_first_battery_kg": res["hier_battery_first"].battery_mass,
                "policy_first_objective": round(res["hier_policy_first"].objective, 5),
                "gap_battery_first": round(res["gap_battery_first"], 5),
                "gap_policy_first": round(res["gap_policy_first"], 5),
            })
    return out


def tmax_sweep(cfg: Config) -> List[Dict[str, Any]]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    user = cfg["user_scenarios"]["tourist"]
    rows = []
    for t_max in (4.0, 6.0, 8.0, 10.0, 12.0):
        res = dynamics.simulate_climb(
            float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
            terrain, battery_mass=float(user["battery_mass_kg"]),
            assist_policy=control.with_torque_limit(
                control.state_aware(), float(user["m_body"]), float(user["load_kg"]), terrain, p
            ),
            rest_policy=dict(user["rest_policy"]), p=p, dt=2.0, t_max_h=t_max,
        )
        rows.append({
            "scenario": "tourist",
            "t_max_h": t_max,
            "stop_reason": res.stop_reason,
            "max_elevation_m": round(res.max_elevation, 1),
            "stop_time_min": round(res.stop_time / 60.0, 1),
            "battery_left_wh": round(float(res.E[-1]), 1),
        })
    return rows


def cimp_sensitivity(cfg: Config) -> List[Dict[str, Any]]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    user = cfg["user_scenarios"]["tourist"]
    rows = []
    for c_imp in (0.2, 0.35, 0.5, 0.65, 0.8):
        for delta in (0.11, 0.13, 0.16):
            pi = PatchedParams(p, {"mismatch_impact_coeff": c_imp,
                                   "gait_phase_error": delta})
            res = dynamics.simulate_climb(
                float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
                terrain, battery_mass=float(user["battery_mass_kg"]),
                assist_policy=control.with_torque_limit(
                    control.state_aware(), float(user["m_body"]),
                    float(user["load_kg"]), terrain, pi
                ),
                rest_policy=dict(user["rest_policy"]), p=pi, dt=2.0,
                phase_error=delta,
            )
            rep = risks.evaluate_risks(
                res, "tourist", m_body=float(user["m_body"]),
                load_kg=float(user["load_kg"]),
                battery_mass=float(user["battery_mass_kg"]),
                phase_error=delta, p=pi,
            )
            rows.append({
                "c_imp": c_imp,
                "delta_phi": delta,
                "stop_reason": res.stop_reason,
                "time_min": round(res.stop_time / 60.0, 1),
                "max_elevation_m": round(res.max_elevation, 1),
                "mismatch_power_w": round(rep.r2_mismatch_power_w, 2),
                "mismatch_energy_kj": round(rep.r2_mismatch_energy_kj, 2),
                "metabolic_kj": round(res.metabolic_energy_kj, 1),
            })
    return rows


def main() -> None:
    ensure_dirs()
    set_log_dir(LOGS)
    log = RunLog("boundary")
    cfg = Config()
    p = cfg.params

    r1 = r1_boundary(cfg)
    write_csv(r1, TABLES / "q3_r1_energy_boundary.csv")
    for r in r1:
        log.info(
            f"R1 {r['scenario']} m_b={r['battery_mass_kg']}: used {r['energy_used_wh']} Wh, "
            f"left {r['energy_left_wh']} Wh, trip multiplier {r['trip_multiplier_before_depletion']}"
        )

    r2 = r2_threshold_curve(p)
    write_csv(r2, TABLES / "q3_r2_threshold_curve.csv")
    log.info(f"R2 curve: {len(r2)} points, P at 0.10 = "
             f"{[x['p_mismatch_uniform'] for x in r2 if abs(x['delta_crit'] - 0.10) < 1e-9]}")

    tm = tmax_sweep(cfg)
    write_csv(tm, TABLES / "q2_tmax_sweep.csv")
    for r in tm:
        log.info(
            f"T_max {r['t_max_h']} h: stop={r['stop_reason']} at {r['stop_time_min']} min, "
            f"H={r['max_elevation_m']} m"
        )

    ci = cimp_sensitivity(cfg)
    write_csv(ci, TABLES / "q3_cimp_sensitivity.csv")
    log.info(
        f"c_imp sweep: {len(ci)} rows, max mismatch energy "
        f"{max(r['mismatch_energy_kj'] for r in ci)} kJ"
    )

    gaps = layering_gap(cfg)
    write_csv(gaps, TABLES / "q4_layering_gap.csv")
    for g in gaps:
        log.info(
            f"Q4 {g['scenario']} {g['nominal_policy']}: joint={g['joint_objective']} "
            f"gap_battery_first={g['gap_battery_first']} gap_policy_first={g['gap_policy_first']}"
        )
    log.close()


if __name__ == "__main__":
    main()
