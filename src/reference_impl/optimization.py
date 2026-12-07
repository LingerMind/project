from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from ..config import Params, load_params
from ..io_utils import write_csv
from . import control as ctrl
from . import dynamics, economics, risks
from .paths import ensure_dirs


@dataclass
class Candidate:
    battery_mass: float
    policy_name: str
    policy_params: Dict[str, Any]
    objective: float
    metrics: Dict[str, Any]


def evaluate_candidate(
    m_body: float,
    load_kg: float,
    v_command: float,
    terrain,
    battery_mass: float,
    policy: Callable[..., float],
    *,
    scenario: str = "tourist",
    rest_policy: Optional[Dict[str, Any]] = None,
    cost_scenario: Optional[str] = "base",
    p: Optional[Params] = None,
    **sim_kwargs,
) -> Dict[str, Any]:
    p = p or load_params()
    guarded = ctrl.with_torque_limit(policy, m_body, load_kg, terrain, p)
    res = dynamics.simulate_climb(
        m_body, load_kg, v_command, terrain,
        battery_mass=battery_mass, assist_policy=guarded,
        rest_policy=rest_policy, p=p, **sim_kwargs,
    )
    res_no_device = dynamics.simulate_climb(
        m_body, load_kg, v_command, terrain,
        battery_mass=0.0, carrying_device=False, assist_level=0.0,
        rest_policy=rest_policy, p=p, **sim_kwargs,
    )
    report = risks.evaluate_risks(
        res, scenario, m_body=m_body, load_kg=load_kg,
        battery_mass=battery_mass, p=p,
    )
    report.composite = risks.composite_score(report, risks.scenario_weights(scenario))
    cost = economics.annual_cost(
        economics.scenarios_from_params(p)[cost_scenario or "base"], battery_mass, p
    )
    return {
        "reached": 1.0 if res.stop_reason == "trail_reached" else 0.0,
        "deficit_m": max(terrain.total_gain - res.max_elevation, 0.0),
        "time_min": res.stop_time / 60.0,
        "energy_used_wh": res.energy_used_wh,
        "soc_end": float(res.E[-1]),
        "metabolic_kj": res.metabolic_energy_kj,
        "metabolic_kj_no_device": res_no_device.metabolic_energy_kj,
        "metabolic_relief_kj": res_no_device.metabolic_energy_kj - res.metabolic_energy_kj,
        "stop_reason": res.stop_reason,
        "risk_composite": report.composite,
        "r3_exceedance": report.r3_exceedance,
        "cost_per_trip": cost["cost_per_trip"],
        "battery_mass_kg": battery_mass,
    }


def objective(metrics: Dict[str, Any], weights: Optional[Dict[str, float]] = None,
              p: Optional[Params] = None) -> float:
    p = p or load_params()
    w = {
        "success": p("obj_w_success"),
        "time": p("obj_w_time"),
        "energy": p("obj_w_energy"),
        "risk": p("obj_w_risk"),
        "cost": p("obj_w_cost"),
        "benefit": p("obj_w_benefit"),
    }
    if weights:
        w.update(weights)
    return float(
        w["success"] * metrics.get("reached", 0.0)
        - w["time"] * metrics.get("time_min", 0.0) / p("obj_t_ref")
        - w["energy"] * metrics.get("energy_used_wh", 0.0) / p("obj_e_ref")
        - w["risk"] * metrics.get("risk_composite", 0.0)
        - w["cost"] * metrics.get("cost_per_trip", 0.0) / p("obj_c_ref")
        + w["benefit"] * metrics.get("metabolic_relief_kj", 0.0) / p("obj_b_ref")
    )


def grid_battery_only(
    m_body: float, load_kg: float, v_command: float, terrain,
    masses: List[float], policy: Callable[..., float], **kwargs,
) -> List[Dict[str, Any]]:
    return [
        evaluate_candidate(m_body, load_kg, v_command, terrain, m_b, policy, **kwargs)
        for m_b in masses
    ]


def grid_joint(
    m_body: float, load_kg: float, v_command: float, terrain,
    masses: List[float], policy_grid: List[Dict[str, Any]],
    weights: Optional[Dict[str, float]] = None, **kwargs,
) -> List[Candidate]:
    out: List[Candidate] = []
    for m_b in masses:
        for spec in policy_grid:
            name = spec["name"]
            params = {k: v for k, v in spec.items() if k != "name"}
            policy = ctrl.make_policy(name, **params)
            metrics = evaluate_candidate(
                m_body, load_kg, v_command, terrain, m_b, policy, **kwargs
            )
            out.append(
                Candidate(m_b, name, params, objective(metrics, weights), metrics)
            )
    return out


def best(cands: List[Candidate]) -> Candidate:
    return max(cands, key=lambda c: c.objective)


def compare_joint_vs_hierarchical(
    m_body: float, load_kg: float, v_command: float, terrain,
    masses: List[float], policy_grid: List[Dict[str, Any]],
    nominal_battery: float = 2.0, nominal_policy: Optional[Dict[str, Any]] = None,
    weights: Optional[Dict[str, float]] = None, **kwargs,
) -> Dict[str, Any]:
    full = grid_joint(m_body, load_kg, v_command, terrain, masses, policy_grid, weights, **kwargs)
    joint = best(full)
    by_mass: Dict[float, List[Candidate]] = {}
    for c in full:
        by_mass.setdefault(c.battery_mass, []).append(c)

    spec = nominal_policy or {"name": "state_aware"}
    base_policy = ctrl.make_policy(
        spec["name"], **{k: v for k, v in spec.items() if k != "name"}
    )
    battery_only = grid_battery_only(
        m_body, load_kg, v_command, terrain, masses, base_policy, **kwargs
    )
    battery_star = max(battery_only, key=lambda r: objective(r, weights))["battery_mass_kg"]
    battery_first = best(by_mass[battery_star])

    policy_only = grid_joint(
        m_body, load_kg, v_command, terrain, [nominal_battery], policy_grid, weights, **kwargs
    )
    policy_star = best(policy_only)
    policy_first = best([
        c for c in full
        if c.policy_name == policy_star.policy_name
        and c.policy_params == policy_star.policy_params
    ])

    return {
        "joint": joint,
        "hier_battery_first": battery_first,
        "hier_policy_first": policy_first,
        "battery_star_for_nominal_policy": battery_star,
        "policy_star_for_nominal_battery": (policy_star.policy_name, policy_star.policy_params),
        "gap_battery_first": joint.objective - battery_first.objective,
        "gap_policy_first": joint.objective - policy_first.objective,
        "all_candidates": full,
    }


def write_joint_table(result: Dict[str, Any], path) -> None:
    ensure_dirs()
    rows = []
    for label in ("joint", "hier_battery_first", "hier_policy_first"):
        c: Candidate = result[label]
        rows.append({
            "solution": label,
            "battery_mass_kg": c.battery_mass,
            "policy": c.policy_name,
            "policy_params": str(c.policy_params),
            "objective": round(c.objective, 5),
            "reached": c.metrics["reached"],
            "time_min": round(c.metrics["time_min"], 2),
            "energy_used_wh": round(c.metrics["energy_used_wh"], 1),
            "risk_composite": round(c.metrics["risk_composite"], 4),
            "cost_per_trip": round(c.metrics["cost_per_trip"], 3),
            "gap_vs_joint": round(result["joint"].objective - c.objective, 5),
        })
    write_csv(rows, path)
