from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..config import Config, Params
from ..io_utils import RunLog, set_log_dir, write_csv, write_json
from ..terrain import TerrainProfile
from . import control, dynamics, risks
from .param_proxy import PatchedParams
from .paths import LOGS, TABLES, ensure_dirs

SAMPLED = [
    "delta_phi",
    "c_r",
    "knee_torque_slope",
    "exo_torque_share",
    "chi",
    "alpha_g",
    "eta_m",
    "kappa",
    "beta_F",
    "eta_g",
]

ID_MAP = {
    "delta_phi": "gait_phase_error",
    "c_r": "fatigue_recovery",
    "knee_torque_slope": "knee_torque_slope",
    "exo_torque_share": "exo_torque_share",
    "chi": "chi_metabolic_replacement",
    "alpha_g": "alpha_grav",
    "eta_m": "eta_mech",
    "kappa": "kappa_load_transfer",
    "beta_F": "beta_fatigue_energy",
    "eta_g": "eta_gait",
}


def _bounds(p: Params, keys: List[str]) -> List[Tuple[float, float]]:
    out = []
    for k in keys:
        lo, hi = p.range(ID_MAP[k])
        out.append((float(lo), float(hi)))
    return out


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    ph = k / n
    denom = 1.0 + z * z / n
    centre = (ph + z * z / (2 * n)) / denom
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / denom
    return (max(centre - half, 0.0), min(centre + half, 1.0))


def run_monte_carlo(
    scenario: str = "tourist",
    terrain_id: str = "baseline",
    n: int = 200,
    seed: Optional[int] = None,
    battery_mass: Optional[float] = None,
    dt: float = 2.0,
    p: Optional[Params] = None,
    cfg: Optional[Config] = None,
) -> Dict[str, Any]:
    cfg = cfg or Config()
    p = p or cfg.params
    seed = int(p("random_seed") if seed is None else seed)
    rng = np.random.default_rng(seed)
    user = cfg["user_scenarios"][scenario]
    terrain = TerrainProfile.from_csv(terrain_id)
    bounds = _bounds(p, SAMPLED)

    draws = {k: rng.uniform(lo, hi, size=n) for k, (lo, hi) in zip(SAMPLED, bounds)}
    rows: List[Dict[str, Any]] = []
    for i in range(n):
        ovr = {ID_MAP[k]: float(draws[k][i]) for k in SAMPLED}
        pi = PatchedParams(p, ovr)
        base_policy = control.with_torque_limit(
            control.state_aware(), float(user["m_body"]), float(user["load_kg"]), terrain, pi
        )
        res = dynamics.simulate_climb(
            float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
            terrain, battery_mass=float(battery_mass or user["battery_mass_kg"]),
            assist_policy=base_policy,
            rest_policy=dict(user["rest_policy"]), p=pi, dt=dt,
            phase_error=ovr["gait_phase_error"],
        )
        rep = risks.evaluate_risks(
            res, scenario, m_body=float(user["m_body"]), load_kg=float(user["load_kg"]),
            battery_mass=float(battery_mass or user["battery_mass_kg"]),
            phase_error=ovr["gait_phase_error"],
            p=pi,
        )
        comps = risks.weighted_components(rep, risks.scenario_weights(scenario))
        rows.append({
            "run": i,
            "stop_reason": res.stop_reason,
            "mismatch_energy_kj": round(rep.r2_mismatch_energy_kj, 3),
            "max_elevation_m": round(res.max_elevation, 2),
            "time_min": round(res.stop_time / 60.0, 2),
            "energy_used_wh": round(res.energy_used_wh, 1),
            "delta_phi": round(ovr["gait_phase_error"], 4),
            "r1_depleted": rep.r1_depleted,
            "r1_energy_margin": round(rep.r1_energy_margin, 4),
            "r2_event": rep.r2_mismatch_event,
            "r2_severity": round(rep.r2_severity, 4),
            "r3_peak_torque_nm": round(rep.r3_peak_torque_nm, 2),
            "r3_exceedance": round(rep.r3_exceedance, 4),
            "contrib_r1": round(comps["R1"], 4),
            "contrib_r2": round(comps["R2"], 4),
            "contrib_r3": round(comps["R3"], 4),
        })

    def prob(key: str, threshold: Optional[float] = None) -> Tuple[int, float, float, float]:
        vals = [r[key] for r in rows]
        k = sum(1 for v in vals if (v > threshold if threshold is not None else v > 0))
        lo, hi = wilson(k, n)
        return k, k / n, lo, hi

    r1 = prob("r1_depleted")
    r2 = prob("r2_event")
    r3 = prob("r3_exceedance", 1.0)
    contrib = {
        "R1": float(np.mean([r["contrib_r1"] for r in rows])),
        "R2": float(np.mean([r["contrib_r2"] for r in rows])),
        "R3": float(np.mean([r["contrib_r3"] for r in rows])),
    }
    dominant = max(contrib, key=contrib.get)

    summary = {
        "scenario": scenario,
        "terrain": terrain_id,
        "n": n,
        "seed": seed,
        "battery_mass_kg": float(battery_mass or user["battery_mass_kg"]),
        "dt": dt,
        "reached_rate": sum(1 for r in rows if r["stop_reason"] == "trail_reached") / n,
        "p_r1": {"count": r1[0], "p": r1[1], "ci_low": r1[2], "ci_high": r1[3]},
        "p_r2": {"count": r2[0], "p": r2[1], "ci_low": r2[2], "ci_high": r2[3]},
        "p_r3": {"count": r3[0], "p": r3[1], "ci_low": r3[2], "ci_high": r3[3]},
        "mean_contribution": contrib,
        "dominant_risk": dominant,
        "mean_max_elevation_m": float(np.mean([r["max_elevation_m"] for r in rows])),
        "mean_mismatch_energy_kj": float(np.mean([r["mismatch_energy_kj"] for r in rows])),
        "p05_max_elevation_m": float(np.percentile([r["max_elevation_m"] for r in rows], 5)),
        "p95_max_elevation_m": float(np.percentile([r["max_elevation_m"] for r in rows], 95)),
        "bounds": {k: [lo, hi] for k, (lo, hi) in zip(SAMPLED, bounds)},
    }
    return {"summary": summary, "rows": rows}


def main() -> None:
    ensure_dirs()
    set_log_dir(LOGS)
    log = RunLog("monte_carlo")
    cfg = Config()
    all_summary = {}
    all_rows = []
    cases = [("tourist", 1.0), ("tourist", 2.0), ("rescue", 2.0)]
    for scenario, m_b in cases:
        out = run_monte_carlo(scenario=scenario, battery_mass=m_b, cfg=cfg)
        s = out["summary"]
        tag = f"{scenario}_{m_b:g}kg"
        all_summary[tag] = s
        all_rows.extend([{**r, "scenario": tag} for r in out["rows"]])
        log.info(
            f"{tag}: n={s['n']} seed={s['seed']} "
            f"P(R1)={s['p_r1']['p']:.3f} P(R2)={s['p_r2']['p']:.3f} P(R3)={s['p_r3']['p']:.3f} "
            f"dominant={s['dominant_risk']}"
        )
        log.info(
            f"  H* mean={s['mean_max_elevation_m']:.1f} m "
            f"P5-P95=[{s['p05_max_elevation_m']:.1f}, {s['p95_max_elevation_m']:.1f}] "
            f"reached={s['reached_rate']:.3f}"
        )
    write_csv(all_rows, TABLES / "q3_monte_carlo_runs.csv")
    write_json(all_summary, TABLES / "q3_monte_carlo_summary.json")
    log.info("-> tables/q3_monte_carlo_runs.csv, q3_monte_carlo_summary.json")
    log.close()


if __name__ == "__main__":
    main()
