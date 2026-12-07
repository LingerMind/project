from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

try:
    from SALib.analyze import morris as morris_analyze
    from SALib.sample import morris as morris_sample
    HAVE_SALIB = True
except Exception:
    HAVE_SALIB = False

from . import control, risks
from ..config import Config, Params
from .dynamics import simulate_climb
from ..io_utils import RunLog, set_log_dir, write_csv
from ..terrain import TerrainProfile, repeat_profile
from .param_proxy import PatchedParams
from .paths import FIGS, LOGS, TABLES, ensure_dirs

FACTORS = [
    ("kappa_load_transfer", "kappa"),
    ("step_penalty_coeff", "c_s"),
    ("chi_metabolic_replacement", "chi"),
    ("alpha_grav", "alpha_g"),
    ("eta_mech", "eta_m"),
    ("fatigue_recovery", "c_r"),
    ("beta_fatigue_energy", "beta_F"),
    ("p_assist_rated", "P_max"),
    ("knee_torque_slope", "k1"),
    ("exo_torque_share", "s_tau"),
    ("mismatch_impact_coeff", "c_imp"),
]


def _scenario_outputs(overrides: Dict[str, float], base: Params,
                      terrain: TerrainProfile, user: Dict[str, Any],
                      dt: float, model: str) -> Dict[str, float]:
    p = PatchedParams(base, overrides)
    res = simulate_climb(
        float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
        terrain, battery_mass=float(user["battery_mass_kg"]),
        assist_policy=control.with_torque_limit(
            control.state_aware(), float(user["m_body"]), float(user["load_kg"]),
            terrain, p,
        ),
        rest_policy=dict(user["rest_policy"]), p=p, dt=dt, model=model,
        phase_error=float(p("gait_phase_error")),
    )
    rep = risks.evaluate_risks(
        res, "sensitivity", m_body=float(user["m_body"]), load_kg=float(user["load_kg"]),
        battery_mass=float(user["battery_mass_kg"]), p=p,
    )
    return {
        "H_max": res.max_elevation,
        "E_used": res.energy_used_wh,
        "tau_peak": rep.r3_peak_torque_nm,
    }


def morris_screening(
    scenario: str = "tourist",
    terrain_id: str = "baseline",
    n_trajectories: int = 8,
    num_levels: int = 4,
    dt: float = 2.0,
    model: str = "acsm",
    seed: int = 20251202,
) -> List[Dict[str, Any]]:
    if not HAVE_SALIB:
        raise RuntimeError("SALib is not installed")
    cfg = Config()
    p = cfg.params
    terrain = repeat_profile(TerrainProfile.from_csv(terrain_id), times=3)
    user = cfg["user_scenarios"][scenario]

    problem = {
        "num_vars": len(FACTORS),
        "names": [disp for _, disp in FACTORS],
        "bounds": [[float(lo), float(hi)] for lo, hi in
                   (p.range(pid) for pid, _ in FACTORS)],
    }
    X = morris_sample.sample(problem, N=n_trajectories, num_levels=num_levels,
                             seed=seed)
    rows = []
    Y: Dict[str, List[float]] = {"H_max": [], "E_used": [], "tau_peak": []}
    for x in X:
        ovr = {pid: float(val) for (pid, _), val in zip(FACTORS, x)}
        out = _scenario_outputs(ovr, p, terrain, user, dt, model)
        for k in Y:
            Y[k].append(out[k])

    for target in Y:
        Si = morris_analyze.analyze(problem, X, np.array(Y[target]),
                                    num_levels=num_levels, seed=seed,
                                    print_to_console=False)
        for i, (pid, disp) in enumerate(FACTORS):
            rows.append({
                "output": target,
                "parameter": disp,
                "param_id": pid,
                "mu": round(float(Si["mu"][i]), 4),
                "mu_star": round(float(Si["mu_star"][i]), 4),
                "sigma": round(float(Si["sigma"][i]), 4),
                "mu_star_conf": round(float(Si["mu_star_conf"][i]), 4),
                "rank": 0,
                "scenario": scenario,
                "terrain": terrain_id,
            })
        sel = [r for r in rows if r["output"] == target]
        for rank, r in enumerate(sorted(sel, key=lambda z: -z["mu_star"]), start=1):
            r["rank"] = rank
    return rows


def tornado_figure(rows: List[Dict[str, Any]], name: str = "fig_sensitivity_morris.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ensure_dirs()
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.2))
    for ax, target, color in zip(axes, ("H_max", "E_used", "tau_peak"),
                                 ("#0072B2", "#D55E00", "#009E73")):
        sel = sorted([r for r in rows if r["output"] == target],
                     key=lambda r: r["mu_star"])
        labels = [r["parameter"] for r in sel]
        vals = [r["mu_star"] for r in sel]
        errs = [r["mu_star_conf"] for r in sel]
        ax.barh(labels, vals, xerr=errs, color=color, alpha=0.85, height=0.62)
        unit = {"H_max": " (m)", "E_used": " (Wh)", "tau_peak": " (N m)"}[target]
        title = {"H_max": "Max elevation $H^*$",
                 "E_used": "Energy used",
                 "tau_peak": "Peak knee torque"}[target]
        ax.set_xlabel("Morris $\\mu^*$" + unit)
        ax.set_title(title)
        ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    path = FIGS / name
    fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    ensure_dirs()
    set_log_dir(LOGS)
    log = RunLog("sensitivity")
    rows = morris_screening()
    write_csv(rows, TABLES / "q3_sensitivity_morris.csv")
    fig = tornado_figure(rows)
    log.info(f"Morris screening written: {len(rows)} indices -> tables/q3_sensitivity_morris.csv")
    log.info(f"figure -> {fig.name}")
    for target in ("H_max", "E_used", "tau_peak"):
        top = sorted([r for r in rows if r["output"] == target],
                     key=lambda r: r["rank"])[:3]
        log.info(f"  {target} top-3: " + ", ".join(
            f"{r['parameter']} (mu*={r['mu_star']:.3f})" for r in top))
    log.close()


if __name__ == "__main__":
    main()
