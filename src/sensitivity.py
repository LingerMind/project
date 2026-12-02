"""Global sensitivity analysis (P1 item, pulled forward because SALib is available).

Question 3 asks *which parameters govern the dominant risk*; Question 4 asks which
levers are worth optimising.  Both need a screening step before any Monte Carlo.

Method
------
Morris elementary-effects screening on eight parameters that the team can actually
change or must justify (device mass transfer, step penalty, metabolic replacement,
assist share, drivetrain efficiency, fatigue recovery, fatigue amplification,
actuator rating).  Outputs are the two quantities the paper reports:

    H_max   maximum sustainable elevation [m]        (Question 2)
    E_used  battery energy consumed [Wh]             (Question 4)

``mu_star`` ranks importance, ``sigma`` reveals non-linearity / interaction: a
parameter with sigma comparable to mu_star acts through interactions, which is
exactly what a one-at-a-time tornado would miss.

Run:  python -m src.sensitivity
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

try:
    from SALib.analyze import morris as morris_analyze
    from SALib.sample import morris as morris_sample
    HAVE_SALIB = True
except Exception:  # pragma: no cover
    HAVE_SALIB = False

from . import control
from .config import Config, Params
from .dynamics import simulate_climb
from .io_utils import FIGS, TABLES, RunLog, ensure_dirs, write_csv
from .terrain import TerrainProfile, repeat_profile

# id in parameters.yaml -> display name used in the paper
FACTORS = [
    ("kappa_load_transfer", "kappa"),
    ("step_penalty_coeff", "c_s"),
    ("chi_metabolic_replacement", "chi"),
    ("alpha_grav", "alpha_g"),
    ("eta_mech", "eta_m"),
    ("fatigue_recovery", "c_r"),
    ("beta_fatigue_energy", "beta_F"),
    ("p_assist_rated", "P_max"),
]


def _scenario_outputs(overrides: Dict[str, float], base: Params,
                      terrain: TerrainProfile, user: Dict[str, Any],
                      dt: float, model: str) -> Dict[str, float]:
    """Run one climb with parameter overrides; return the two outputs."""
    p = _PatchedParams(base, overrides)
    res = simulate_climb(
        float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
        terrain, battery_mass=float(user["battery_mass_kg"]),
        assist_policy=control.state_aware(),
        rest_policy=dict(user["rest_policy"]), p=p, dt=dt, model=model,
    )
    return {"H_max": res.max_elevation, "E_used": res.energy_used_wh}


class _PatchedParams:
    """Read-only proxy that overrides a handful of ids on top of the master table."""

    def __init__(self, base: Params, overrides: Dict[str, float]):
        self._base = base
        self._ovr = dict(overrides)

    def __call__(self, param_id: str) -> float:
        if param_id in self._ovr:
            return float(self._ovr[param_id])
        return self._base(param_id)

    def __getattr__(self, item):
        return getattr(self._base, item)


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
    # a short trail saturates H_max at the summit, which hides every parameter
    # effect; stacking the profile three times exposes the true sustainable limit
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
    Y = {"H_max": [], "E_used": []}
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
    """Two horizontal bar charts: mu_star ranking for H_max and E_used."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ensure_dirs()
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.2))
    for ax, target, color in zip(axes, ("H_max", "E_used"),
                                 ("#0072B2", "#D55E00")):
        sel = sorted([r for r in rows if r["output"] == target],
                     key=lambda r: r["mu_star"])
        labels = [r["parameter"] for r in sel]
        vals = [r["mu_star"] for r in sel]
        errs = [r["mu_star_conf"] for r in sel]
        ax.barh(labels, vals, xerr=errs, color=color, alpha=0.85, height=0.62)
        ax.set_xlabel("Morris $\\mu^*$" + (" (m)" if target == "H_max" else " (Wh)"))
        ax.set_title("Max elevation $H^*$" if target == "H_max" else "Energy used")
        ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    path = FIGS / name
    fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    ensure_dirs()
    log = RunLog("sensitivity")
    rows = morris_screening()
    write_csv(rows, TABLES / "q3_sensitivity_morris.csv")
    fig = tornado_figure(rows)
    log.info(f"Morris screening written: {len(rows)} indices -> tables/q3_sensitivity_morris.csv")
    log.info(f"figure -> {fig.name}")
    for target in ("H_max", "E_used"):
        top = sorted([r for r in rows if r["output"] == target],
                     key=lambda r: r["rank"])[:3]
        log.info(f"  {target} top-3: " + ", ".join(
            f"{r['parameter']} (mu*={r['mu_star']:.3f})" for r in top))
    log.close()


if __name__ == "__main__":
    main()
