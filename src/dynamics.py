"""Q2 dynamic climb model: fatigue / battery / elevation / distance.

State vector  y = [F, E, H, S]
    F  normalised fatigue            [-],  F in [0, 1]
    E  usable battery energy         [Wh]
    H  climbed elevation             [m]
    S  distance travelled on trail   [m]

Evolution  (walking phase)
    dS/dt = v(S, t)                        v = min(v_command, Tobler bound)
    dH/dt = v * sin(theta(S))
    dF/dt = c_f * phi(P_met)               phi = (P_met/M)/phi_ref
    dE/dt = -P_elec / 3600                 [Wh/s]

Evolution  (rest phase)
    dS/dt = dH/dt = dE/dt = 0
    dF/dt = -c_r * r_rest * F

Terminal events (whichever comes first)
    F = F_max        -> "fatigue_limit"
    E = 0            -> "battery_depleted"   (optionally not terminal, see flag)
    S = S_total      -> "trail_reached"

After the battery dies the frame and the empty pack are still carried
(carrying_device stays True, assist_level becomes 0), which is exactly the
passive-load situation the problem statement asks about.

Numerics: classical RK4 with fixed step and bisection-based event location, so
event times are accurate to ~1e-6 s while trajectories stay reproducible.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from . import metabolism as met
from .config import Params, load_params
from .terrain import TerrainProfile, tobler_speed_mps

AssistPolicy = Callable[[float, float, float, float], float]


def constant_assist(level: float) -> AssistPolicy:
    """Assist policy that ignores the state (baseline for Q1/Q2)."""

    def policy(theta_deg: float, fatigue: float, soc: float, s: float) -> float:
        return level

    return policy


def rule_based_assist(trigger_theta: float = 8.0) -> AssistPolicy:
    """Placeholder rule used on day 1; replaced by the Q4 optimised policy.

    Assist only on real climbs, taper it as the battery empties, and never push
    a nearly exhausted user harder than 0.8 (torque safety margin).
    """
    def policy(theta_deg: float, fatigue: float, soc: float, s: float) -> float:
        if theta_deg < trigger_theta:
            return 0.0
        u = 0.85 if fatigue < 0.5 else 0.7
        if soc < 0.25:
            u *= max(soc, 0.0) / 0.25
        return float(min(max(u, 0.0), 1.0))
    return policy


@dataclass
class ClimbResult:
    t: np.ndarray
    S: np.ndarray
    H: np.ndarray
    F: np.ndarray
    E: np.ndarray
    P_met: np.ndarray
    P_elec: np.ndarray
    v: np.ndarray
    theta: np.ndarray
    u: np.ndarray
    step_fraction: np.ndarray
    mode: List[str]
    stop_reason: str
    stop_time: float
    max_elevation: float
    battery_depleted_at: Optional[float] = None
    events: List[Dict[str, Any]] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    # -- derived -----------------------------------------------------------
    @property
    def distance(self) -> float:
        return float(self.S[-1])

    @property
    def energy_used_wh(self) -> float:
        return float(self.meta.get("E0", 0.0) - self.E[-1])

    @property
    def metabolic_energy_kj(self) -> float:
        """Trapezoidal integral of metabolic power [kJ]."""
        return float(np.trapezoid(self.P_met, self.t) / 1000.0)

    @property
    def average_power(self) -> float:
        if self.t[-1] <= 0:
            return 0.0
        return float(np.trapezoid(self.P_met, self.t) / self.t[-1])

    def summary(self) -> Dict[str, Any]:
        out = {
            "stop_reason": self.stop_reason,
            "stop_time_min": self.stop_time / 60.0,
            "max_elevation_m": self.max_elevation,
            "distance_m": self.distance,
            "energy_used_wh": self.energy_used_wh,
            "battery_depleted_at_min": (
                None if self.battery_depleted_at is None else self.battery_depleted_at / 60.0
            ),
            "metabolic_energy_kj": self.metabolic_energy_kj,
            "mean_metabolic_power_w": self.average_power,
            "n_events": len(self.events),
        }
        out.update({f"cfg_{k}": v for k, v in self.meta.items() if k != "E0"})
        return out

    def to_csv(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(
                ["t_s", "t_min", "S_m", "H_m", "F", "E_wh", "P_met_w",
                 "P_elec_w", "v_mps", "theta_deg", "u", "mode"]
            )
            for i in range(len(self.t)):
                w.writerow(
                    [f"{self.t[i]:.3f}", f"{self.t[i]/60:.4f}", f"{self.S[i]:.2f}",
                     f"{self.H[i]:.2f}", f"{self.F[i]:.5f}", f"{self.E[i]:.4f}",
                     f"{self.P_met[i]:.2f}", f"{self.P_elec[i]:.2f}",
                     f"{self.v[i]:.4f}", f"{self.theta[i]:.3f}", f"{self.u[i]:.3f}",
                     self.mode[i]]
                )
        return path


# --------------------------------------------------------------------------
def simulate_climb(
    m_body: float,
    load_kg: float,
    v_command: float,
    terrain: TerrainProfile,
    *,
    battery_mass: float = 2.0,
    carrying_device: bool = True,
    assist_policy: Optional[AssistPolicy] = None,
    assist_level: float = 0.65,
    rest_policy: Optional[Dict[str, Any]] = None,
    fatigue_0: Optional[float] = None,
    energy_0: Optional[float] = None,
    stop_on_depletion: bool = True,
    model: str = "acsm",
    p: Optional[Params] = None,
    dt: Optional[float] = None,
    t_max_h: float = 8.0,
    record_every: int = 10,
) -> ClimbResult:
    """Integrate one climb. ``assist_level`` is ignored if a policy is given."""
    p = p or load_params()
    dt = dt if dt is not None else float(p("dt_integration"))
    policy = assist_policy or constant_assist(assist_level)
    rest_policy = rest_policy or {"mode": "none"}
    F0 = float(p("fatigue_initial") if fatigue_0 is None else fatigue_0)
    F_max = float(p("fatigue_limit"))
    E0 = float(
        energy_0
        if energy_0 is not None
        else battery_mass * p("battery_energy_density") * p("battery_usable_fraction")
    )
    c_f, c_r = float(p("fatigue_accum")), float(p("fatigue_recovery"))
    r_rest = float(p("rest_recovery_efficiency"))
    cooldown = 60.0  # s, avoids immediate re-triggering after a rest
    total_len = terrain.total_length

    t = 0.0
    y = np.array([F0, E0, 0.0, 0.0], dtype=float)
    mode = "walk"
    rest_left = 0.0
    rest_armed_at = -1e9
    battery_dead = False
    stop_reason = "time_limit"
    events: List[Dict[str, Any]] = []
    depleted_at: Optional[float] = None
    hist: List[Dict[str, Any]] = []

    def diagnostics(t_now: float, y_now: np.ndarray, mode_now: str) -> Dict[str, Any]:
        f, e, h, s = y_now
        seg = terrain.at(s)
        if mode_now == "rest":
            v = 0.0
            u = 0.0
        else:
            v = min(v_command, tobler_speed_mps(seg.slope_deg, p("tobler_v_max"), p("tobler_decay")))
            v = max(v, p("speed_floor"))
            u = 0.0 if battery_dead else float(np.clip(policy(seg.slope_deg, f, e / E0 if E0 > 0 else 0.0, s), 0.0, 1.0))
        bd = met.power_breakdown(
            m_body, load_kg, v, seg.slope_deg,
            fatigue=f, assist_level=u,
            step_height=seg.step_height, step_fraction=seg.step_fraction,
            battery_mass=battery_mass, carrying_device=carrying_device,
            model=model, p=p,
        )
        if mode_now == "rest" or battery_dead:
            bd["P_elec"] = 0.0  # device idle/off: no meaningful draw while stopped
        return {
            "t_s": t_now, "S_m": s, "H_m": h, "F": f, "E_wh": e,
            "P_met_w": bd["P_met"], "P_elec_w": bd["P_elec"],
            "v_mps": v, "theta_deg": seg.slope_deg, "u": u, "mode": mode_now,
            "step_fraction": seg.step_fraction,
        }

    def deriv(t_now: float, y_now: np.ndarray, mode_now: str) -> np.ndarray:
        d = diagnostics(t_now, y_now, mode_now)
        if mode_now == "rest":
            # c_r is per minute, the integrator works in seconds
            return np.array([-c_r * r_rest * max(y_now[0], 0.0) / 60.0, 0.0, 0.0, 0.0])
        phi = met.intensity(m_body, d["P_met_w"], p)
        dE = 0.0 if battery_dead else -d["P_elec_w"] / 3600.0
        return np.array([
            c_f * phi / 60.0,   # c_f is per minute, t is in seconds
            dE,
            d["v_mps"] * np.sin(np.radians(d["theta_deg"])),
            d["v_mps"],
        ])

    def rk4(t_now: float, y_now: np.ndarray, h: float, mode_now: str) -> np.ndarray:
        k1 = deriv(t_now, y_now, mode_now)
        k2 = deriv(t_now + h / 2, y_now + h * k1 / 2, mode_now)
        k3 = deriv(t_now + h / 2, y_now + h * k2 / 2, mode_now)
        k4 = deriv(t_now + h, y_now + h * k3, mode_now)
        return y_now + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0

    def locate(g: Callable[[np.ndarray], float], t_now: float, y_now: np.ndarray, h: float, mode_now: str) -> float:
        lo, hi = 0.0, h
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if g(rk4(t_now, y_now, mid, mode_now)) >= 0.0:
                lo = mid
            else:
                hi = mid
        return hi

    hist.append(diagnostics(t, y, mode))
    step_count = 0
    t_limit = t_max_h * 3600.0

    while t < t_limit:
        h = dt if mode == "walk" else min(dt, max(rest_left, 1e-9))
        y_next = rk4(t, y, h, mode)
        t_next = t + h

        # --- candidate events inside this step ----------------------------
        cands = []
        if not battery_dead and y[1] > 0 and y_next[1] <= 0:
            cands.append(("battery", locate(lambda z: z[1], t, y, h, mode)))
        if y_next[0] >= F_max:
            cands.append(("fatigue", locate(lambda z: F_max - z[0], t, y, h, mode)))
        if y_next[3] >= total_len:
            cands.append(("trail_end", locate(lambda z: total_len - z[3], t, y, h, mode)))
        if mode == "walk" and rest_policy.get("mode") == "fatigue_triggered":
            trig = float(rest_policy.get("trigger_fatigue", 0.7))
            if y_next[0] >= trig and y[0] < trig and (t - rest_armed_at) > cooldown:
                cands.append(("rest_start", locate(lambda z: trig - z[0], t, y, h, mode)))

        if cands:
            name, h_ev = min(cands, key=lambda kv: kv[1])
            y = rk4(t, y, h_ev, mode)
            t += h_ev
            step_count += 1
            if step_count % record_every == 0 or name != "rest_start":
                hist.append(diagnostics(t, y, mode))
            events.append({"event": name, "t_s": t, "t_min": t / 60.0,
                           "S_m": float(y[3]), "H_m": float(y[2]),
                           "F": float(y[0]), "E_wh": float(y[1])})
            if name == "battery":
                battery_dead = True
                y[1] = 0.0
                depleted_at = t
                if stop_on_depletion:
                    stop_reason = "battery_depleted"
                    break
            elif name == "fatigue":
                stop_reason = "fatigue_limit"
                y[0] = F_max
                break
            elif name == "trail_end":
                stop_reason = "trail_reached"
                y[3] = total_len
                break
            elif name == "rest_start":
                mode = "rest"
                rest_left = float(rest_policy.get("duration_min", 5.0)) * 60.0
            continue

        # --- no event: advance one step -----------------------------------
        y, t = y_next, t_next
        step_count += 1
        if mode == "rest":
            rest_left -= h
            if rest_left <= 0:
                mode = "walk"
                rest_armed_at = t
                events.append({"event": "rest_end", "t_s": t, "t_min": t / 60.0,
                               "S_m": float(y[3]), "H_m": float(y[2]),
                               "F": float(y[0]), "E_wh": float(y[1])})
        if step_count % record_every == 0:
            hist.append(diagnostics(t, y, mode))

    hist.append(diagnostics(t, y, mode))

    def col(key: str, dtype=float) -> np.ndarray:
        return np.array([row[key] for row in hist], dtype=dtype)

    return ClimbResult(
        t=col("t_s"), S=col("S_m"), H=col("H_m"), F=col("F"), E=col("E_wh"),
        P_met=col("P_met_w"), P_elec=col("P_elec_w"), v=col("v_mps"),
        theta=col("theta_deg"), u=col("u"), step_fraction=col("step_fraction"),
        mode=[row["mode"] for row in hist],
        stop_reason=stop_reason, stop_time=t,
        max_elevation=float(np.max(col("H_m"))),
        battery_depleted_at=depleted_at, events=events,
        meta={
            "E0": E0, "m_body": m_body, "load_kg": load_kg, "v_command": v_command,
            "battery_mass": battery_mass, "F0": F0, "model": model,
            "terrain": terrain.profile_id, "dt": dt,
            "terrain_total": total_len,
            "rest_mode": rest_policy.get("mode", "none"),
        },
    )
