"""Q4 optimisation: battery specification x assist policy.

Two solution strategies, kept deliberately separate so the paper can compare
them on the same objective:

JOINT        max_{m_b, pi}  J(m_b, pi)
             evaluated on a common grid (battery mass x policy parameters),
             picking the best pair directly.

HIERARCHICAL (a) outer battery, inner policy:
             for each m_b: pi*(m_b) = argmax_pi J(m_b, pi), then max over m_b.
             With an exact inner solve this equals JOINT; the difference appears
             only when the inner problem is solved approximately (coarse grid or
             single policy family), which is precisely the gap to report.

HIERARCHICAL (b) policy first, battery second (the "engineering" order):
             fix the policy from a nominal battery, then size the battery for it.
             This is what a procurement team actually does, and it is generally
             sub-optimal -- the paper quantifies by how much.

Objective (scalarised, all terms normalised):
    J = w_s * success_rate
        - w_e * (energy shortfall incidents / n)
        - w_r * mean_risk_score
        - w_c * lifecycle_cost_per_benefit
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any, Callable, Dict, List, Optional

from . import control as ctrl
from . import dynamics
from .config import Params, load_params


@dataclass
class Candidate:
    battery_mass: float
    policy_name: str
    policy_params: Dict[str, Any]
    objective: float
    metrics: Dict[str, float]


def evaluate_candidate(
    m_body: float,
    load_kg: float,
    v_command: float,
    terrain,
    battery_mass: float,
    policy: Callable[..., float],
    *,
    rest_policy: Optional[Dict[str, Any]] = None,
    p: Optional[Params] = None,
    **sim_kwargs,
) -> Dict[str, float]:
    """One simulation -> the metrics the objective needs."""
    p = p or load_params()
    res = dynamics.simulate_climb(
        m_body, load_kg, v_command, terrain,
        battery_mass=battery_mass, assist_policy=policy,
        rest_policy=rest_policy, p=p, **sim_kwargs,
    )
    reached = 1.0 if res.stop_reason == "trail_reached" else 0.0
    return {
        "reached": reached,
        "deficit_m": max(terrain.total_gain - res.max_elevation, 0.0),
        "time_min": res.stop_time / 60.0,
        "energy_used_wh": res.energy_used_wh,
        "soc_end": float(res.E[-1]),
        "metabolic_kj": res.metabolic_energy_kj,
        "stop_reason": res.stop_reason,
    }


def grid_battery_only(
    m_body: float, load_kg: float, v_command: float, terrain,
    masses: List[float], policy: Callable[..., float], **kwargs,
) -> List[Dict[str, float]]:
    """Sweep battery mass for a fixed policy (used by Q3/Q4 baseline plots)."""
    out = []
    for m_b in masses:
        row = evaluate_candidate(m_body, load_kg, v_command, terrain, m_b, policy, **kwargs)
        row["battery_mass_kg"] = m_b
        out.append(row)
    return out


def grid_joint(
    m_body: float, load_kg: float, v_command: float, terrain,
    masses: List[float], policy_grid: List[Dict[str, Any]], **kwargs,
) -> List[Candidate]:
    """Full cross product battery x policy family member.

    TODO(12/05, B): add the scalarised objective once C fixes the weights.
    """
    results: List[Candidate] = []
    for m_b, pol in product(masses, policy_grid):
        policy = ctrl.make_policy(pol["name"], **{k: v for k, v in pol.items() if k != "name"})
        metrics = evaluate_candidate(m_body, load_kg, v_command, terrain, m_b, policy, **kwargs)
        results.append(
            Candidate(m_b, pol["name"], {k: v for k, v in pol.items() if k != "name"},
                      float("nan"), metrics)
        )
    return results


def objective(metrics: Dict[str, float], weights: Optional[Dict[str, float]] = None) -> float:
    """Scalarised objective, higher is better. Weights are Q4 policy choices."""
    w = {"success": 1.0, "time": 0.2, "energy": 0.2, "mass": 0.1}
    if weights:
        w.update(weights)
    return float(
        w["success"] * metrics.get("reached", 0.0)
        - w["time"] * metrics.get("time_min", 0.0) / 240.0
        - w["energy"] * metrics.get("energy_used_wh", 0.0) / 600.0
        - w["mass"] * metrics.get("battery_mass_kg", 0.0) / 4.0
    )


def compare_joint_vs_hierarchical(*args, **kwargs):
    """TODO(12/05, B/C): return the three optima side by side, with the gap."""
    raise NotImplementedError("implemented after the Q3 risk module is frozen (12/04 EOD)")
