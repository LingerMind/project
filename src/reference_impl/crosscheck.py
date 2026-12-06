from __future__ import annotations

import math
from typing import Any, Dict, Optional

import numpy as np

try:
    from scipy.integrate import solve_ivp
    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False

from . import metabolism as met
from ..config import Params, load_params
from .dynamics import simulate_climb
from ..terrain import TerrainProfile, tobler_speed_mps


def climb_rhs_factory(m_body, load_kg, v_cmd, terrain, battery_mass, u_const,
                      model, p: Params, carrying_device=True):

    def rhs(t, y):
        F, E, H, S = y
        seg = terrain.at(S)
        v = min(v_cmd, tobler_speed_mps(seg.slope_deg, p("tobler_v_max"), p("tobler_decay")))
        v = max(v, p("speed_floor"))
        u = 0.0 if E <= 0.0 else float(np.clip(u_const, 0.0, 1.0))
        bd = met.power_breakdown(
            m_body, load_kg, v, seg.slope_deg,
            fatigue=min(max(F, 0.0), 1.0), assist_level=u,
            step_height=seg.step_height, step_fraction=seg.step_fraction,
            battery_mass=battery_mass, carrying_device=carrying_device,
            model=model, p=p,
        )
        phi = met.intensity(m_body, bd["P_met"], p)
        return np.array([
            p("fatigue_accum") * phi / 60.0,
            -bd["P_elec"] / 3600.0,
            v * math.sin(math.radians(seg.slope_deg)),
            v,
        ])

    def ev_fatigue(t, y):
        return p("fatigue_limit") - y[0]

    def ev_battery(t, y):
        return y[1]

    def ev_end(t, y):
        return terrain.total_length - y[3]

    for f in (ev_fatigue, ev_battery, ev_end):
        f.terminal = True
        f.direction = -1
    ev_battery.direction = 1
    ev_fatigue.direction = -1
    ev_end.direction = -1

    return rhs, [ev_fatigue, ev_battery, ev_end]


def scipy_climb(m_body, load_kg, v_cmd, terrain, battery_mass=2.0, assist_level=0.65,
                model="acsm", p: Optional[Params] = None) -> Dict[str, Any]:
    if not HAVE_SCIPY:
        raise RuntimeError("scipy is not installed")
    p = p or load_params()
    E0 = (battery_mass * p("battery_energy_density")
          * p("battery_usable_fraction") * p("battery_round_trip"))
    rhs, events = climb_rhs_factory(
        m_body, load_kg, v_cmd, terrain, battery_mass, assist_level, model, p
    )
    sol = solve_ivp(
        rhs, (0.0, 8 * 3600.0), [p("fatigue_initial"), E0, 0.0, 0.0],
        method="RK45", rtol=1e-9, atol=1e-11, events=events, dense_output=False,
        max_step=60.0,
    )
    stop_t = float(sol.t[-1])
    reason = "time_limit"
    if sol.t_events[0].size:
        reason = "fatigue_limit"
    elif sol.t_events[1].size:
        reason = "battery_depleted"
    elif sol.t_events[2].size:
        reason = "trail_reached"
    return {
        "stop_reason": reason,
        "stop_time": stop_t,
        "max_elevation": float(np.max(sol.y[2])),
        "energy_end": float(sol.y[1][-1]),
        "n_steps": int(sol.t.size),
    }


def compare(terrain_id: str = "baseline", dt: float = 1.0,
            battery_mass: float = 2.0, assist_level: float = 0.65) -> Dict[str, Any]:
    p = load_params()
    terrain = TerrainProfile.from_csv(terrain_id)
    ref = scipy_climb(65.0, 2.0, 1.0, terrain, battery_mass, assist_level, p=p)
    mine = simulate_climb(
        65.0, 2.0, 1.0, terrain, battery_mass=battery_mass,
        assist_level=assist_level, rest_policy={"mode": "none"}, p=p, dt=dt,
    )
    return {
        "terrain": terrain_id,
        "dt_s": dt,
        "scipy_reason": ref["stop_reason"],
        "rk4_reason": mine.stop_reason,
        "scipy_time_min": round(ref["stop_time"] / 60.0, 4),
        "rk4_time_min": round(mine.stop_time / 60.0, 4),
        "time_dev_min": round(abs(ref["stop_time"] - mine.stop_time) / 60.0, 4),
        "scipy_H_m": round(ref["max_elevation"], 3),
        "rk4_H_m": round(mine.max_elevation, 3),
        "elev_dev_m": round(abs(ref["max_elevation"] - mine.max_elevation), 3),
        "scipy_steps": ref["n_steps"],
        "rk4_steps": int(mine.t.size),
    }


def main() -> None:
    from ..io_utils import RunLog, set_log_dir, write_csv

    from .paths import LOGS, TABLES, ensure_dirs

    ensure_dirs()
    set_log_dir(LOGS)
    log = RunLog("crosscheck")
    rows = []
    for terrain_id in ("baseline", "steep"):
        for dt in (2.0, 1.0, 0.5):
            row = compare(terrain_id, dt)
            rows.append({**row, "scenario": "tourist"})
            log.info(
                f"{terrain_id} dt={dt}s  reason {row['rk4_reason']} vs {row['scipy_reason']}  "
                f"dT={row['time_dev_min']:.3f} min  dH={row['elev_dev_m']:.2f} m"
            )
    write_csv(rows, TABLES / "q2_integrator_crosscheck.csv")
    log.info("-> tables/q2_integrator_crosscheck.csv")
    log.close()


if __name__ == "__main__":
    main()
