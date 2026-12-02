"""Q4 assist control policies.

A policy maps the observable state to the normalised assist command
``u in [0, 1]``:

    u = pi(theta, F, soc, s)

Four families, ordered by sophistication (P0 -> P2 priority in the plan):

  constant          baseline
  slope_threshold   assist only above a slope threshold (simple, explainable)
  state_aware       slope x fatigue x state-of-charge heuristic (main proposal)
  mpc               receding-horizon, P2 / time permitting
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional


@dataclass(frozen=True)
class PolicyParams:
    """Knobs shared by the heuristic policies (Q4 optimisation variables)."""
    theta_on: float = 8.0        # deg, assist engages above this slope
    theta_full: float = 18.0     # deg, assist saturates
    u_max: float = 0.85          # cap at low fatigue
    fatigue_soft: float = 0.45   # above this, back off (protect joints)
    soc_soft: float = 0.25       # below this, taper to save energy for the descent
    u_min: float = 0.0


def constant(level: float) -> Callable[..., float]:
    return lambda theta, f, soc, s: float(level)


def slope_threshold(theta_on: float = 8.0, u_max: float = 0.85) -> Callable[..., float]:
    def policy(theta: float, f: float, soc: float, s: float) -> float:
        return u_max if theta >= theta_on else 0.0
    return policy


def state_aware(params: PolicyParams = PolicyParams()) -> Callable[..., float]:
    """Main heuristic: slope ramp x fatigue derating x battery taper.

    Rationale
    ---------
    * assist is worthless on flat ground (no gravitational work to share);
    * deep fatigue raises joint-torque risk, so assistance is capped rather than
      maximised (the exoskeleton must not push a spent hiker harder);
    * near depletion the controller saves energy for the descent, where fatigue
      is highest and a dead battery is most dangerous.
    """
    pp = params

    def policy(theta: float, f: float, soc: float, s: float) -> float:
        if theta < pp.theta_on:
            return 0.0
        ramp = min((theta - pp.theta_on) / max(pp.theta_full - pp.theta_on, 1e-6), 1.0)
        u = pp.u_max * ramp
        if f > pp.fatigue_soft:
            u *= max(1.0 - 0.6 * (f - pp.fatigue_soft) / max(1.0 - pp.fatigue_soft, 1e-6), 0.4)
        if soc < pp.soc_soft:
            u *= max(soc / pp.soc_soft, 0.0)
        return float(min(max(u, pp.u_min), 1.0))

    return policy


def make_policy(name: str, **kwargs) -> Callable[..., float]:
    name = name.lower()
    if name == "constant":
        return constant(kwargs.get("level", 0.65))
    if name == "slope_threshold":
        return slope_threshold(kwargs.get("theta_on", 8.0), kwargs.get("u_max", 0.85))
    if name == "state_aware":
        return state_aware(PolicyParams(**kwargs))
    if name == "mpc":
        raise NotImplementedError("MPC is a P2 item (after 12/5 P0/P1 closure)")
    raise ValueError(f"unknown policy {name!r}")


def describe(params: PolicyParams) -> Dict[str, Any]:
    return {
        "theta_on_deg": params.theta_on,
        "theta_full_deg": params.theta_full,
        "u_max": params.u_max,
        "fatigue_soft": params.fatigue_soft,
        "soc_soft": params.soc_soft,
    }
