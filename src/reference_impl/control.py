from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from ..config import Params, load_params
from . import risks


@dataclass(frozen=True)
class PolicyParams:
    theta_on: float = 8.0
    theta_full: float = 18.0
    u_max: float = 0.85
    fatigue_soft: float = 0.45
    soc_soft: float = 0.25


def constant(level: float) -> Callable[..., float]:
    return lambda theta, f, soc, s: float(level)


def slope_threshold(theta_on: float = 8.0, u_max: float = 0.85) -> Callable[..., float]:
    def policy(theta: float, f: float, soc: float, s: float) -> float:
        return u_max if theta >= theta_on else 0.0
    return policy


def state_aware(params: PolicyParams = PolicyParams()) -> Callable[..., float]:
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
        return float(min(max(u, 0.0), 1.0))

    return policy


def with_torque_limit(policy: Callable[..., float], m_body: float, load_kg: float,
                      terrain, p: Optional[Params] = None) -> Callable[..., float]:
    p = p or load_params()
    cache: Dict[int, float] = {}

    def guarded(theta: float, f: float, soc: float, s: float) -> float:
        u = float(policy(theta, f, soc, s))
        key = id(terrain.at(s))
        cap = cache.get(key)
        if cap is None:
            seg = terrain.at(s)
            cap = risks.torque_limit_assist(theta, m_body, load_kg, seg.step_fraction, p)
            cache[key] = cap
        return float(min(max(u, 0.0), cap, 1.0))

    return guarded


def make_policy(name: str, **kwargs) -> Callable[..., float]:
    name = name.lower()
    if name == "constant":
        return constant(kwargs.get("level", 0.65))
    if name == "slope_threshold":
        return slope_threshold(kwargs.get("theta_on", 8.0), kwargs.get("u_max", 0.85))
    if name == "state_aware":
        return state_aware(PolicyParams(**kwargs))
    if name == "mpc":
        raise NotImplementedError("MPC is a P2 item and is not implemented")
    raise ValueError(f"unknown policy {name!r}")


def describe(params: PolicyParams) -> Dict[str, Any]:
    return {
        "theta_on_deg": params.theta_on,
        "theta_full_deg": params.theta_full,
        "u_max": params.u_max,
        "fatigue_soft": params.fatigue_soft,
        "soc_soft": params.soc_soft,
    }
