from __future__ import annotations

from typing import Any, Dict, List

from ..config import Config
from ..io_utils import RunLog, set_log_dir, write_csv, write_json
from ..terrain import TerrainProfile
from . import economics, optimization
from .paths import FIGS, LOGS, TABLES, ensure_dirs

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


def pareto_figure(rows: List[Dict[str, Any]], name: str = "fig_q4_pareto.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ensure_dirs()
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for scenario, color in zip(("tourist", "rescue"), ("#0072B2", "#D55E00")):
        sub = [r for r in rows if r["scenario"] == scenario]
        if not sub:
            continue
        ax.scatter([r["energy_used_wh"] for r in sub], [r["objective"] for r in sub],
                   s=26, color=color, alpha=0.75, label=scenario, edgecolors="none")
    for r in rows:
        if r["is_joint"]:
            ax.scatter([r["energy_used_wh"]], [r["objective"]], s=90, marker="*",
                       color="#009E73", zorder=5)
    ax.set_xlabel("Battery energy used (Wh)")
    ax.set_ylabel("Objective $J$")
    ax.legend(frameon=False)
    path = FIGS / name
    fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    ensure_dirs()
    set_log_dir(LOGS)
    log = RunLog("q4")
    cfg = Config()
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    out: Dict[str, Any] = {}
    rows: List[Dict[str, Any]] = []

    for scenario in ("tourist", "rescue"):
        user = cfg["user_scenarios"][scenario]
        kwargs = dict(
            scenario=scenario,
            rest_policy=dict(user["rest_policy"]),
            p=p,
            dt=2.0,
        )
        res = optimization.compare_joint_vs_hierarchical(
            float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
            terrain, MASSES, POLICY_GRID, **kwargs,
        )
        optimization.write_joint_table(res, TABLES / f"q4_joint_vs_hier_{scenario}.csv")
        joint = res["joint"]
        log.info(
            f"Q4 {scenario}: joint J={joint.objective:.4f} "
            f"(m_b={joint.battery_mass}, {joint.policy_name} {joint.policy_params}) "
            f"gap_battery_first={res['gap_battery_first']:.4f} "
            f"gap_policy_first={res['gap_policy_first']:.4f}"
        )

        for c in res["all_candidates"]:
            rows.append({
                "scenario": scenario,
                "battery_mass_kg": c.battery_mass,
                "policy": c.policy_name,
                "policy_params": str(c.policy_params),
                "objective": round(c.objective, 5),
                "reached": c.metrics["reached"],
                "time_min": round(c.metrics["time_min"], 2),
                "energy_used_wh": round(c.metrics["energy_used_wh"], 1),
                "metabolic_kj": round(c.metrics["metabolic_kj"], 1),
                "metabolic_kj_no_device": round(c.metrics["metabolic_kj_no_device"], 1),
                "metabolic_relief_kj": round(c.metrics["metabolic_relief_kj"], 1),
                "risk_composite": round(c.metrics["risk_composite"], 4),
                "cost_per_trip": round(c.metrics["cost_per_trip"], 3),
                "is_joint": c is joint,
            })

        cost_sc = economics.scenarios_from_params(p)["base"]
        cost = economics.annual_cost(cost_sc, joint.battery_mass, p)
        bcr = economics.benefit_cost_ratio(
            cost, cost_sc.revenue_per_trip,
            metabolic_relief_kj=joint.metrics.get("metabolic_relief_kj", 0.0),
        )
        fleet = economics.fleet(
            50, cost, bcr, initial_investment_per_device=cost_sc.cost_exo_unit
            + joint.battery_mass * p("battery_energy_density") * cost_sc.cost_battery_per_wh,
        )
        out[scenario] = {
            "joint": {
                "battery_mass_kg": joint.battery_mass,
                "policy": joint.policy_name,
                "policy_params": joint.policy_params,
                "objective": joint.objective,
                "metrics": joint.metrics,
            },
            "hier_battery_first": {
                "battery_mass_kg": res["hier_battery_first"].battery_mass,
                "objective": res["hier_battery_first"].objective,
            },
            "hier_policy_first": {
                "battery_mass_kg": res["hier_policy_first"].battery_mass,
                "objective": res["hier_policy_first"].objective,
            },
            "gap_battery_first": res["gap_battery_first"],
            "gap_policy_first": res["gap_policy_first"],
            "cost_per_trip_cny": cost["cost_per_trip"],
            "bcr_revenue_only": bcr["bcr"],
            "fleet_50": fleet,
        }

    write_csv(rows, TABLES / "q4_grid_all.csv")
    write_json(out, TABLES / "q4_summary.json")
    pareto_figure(rows)
    log.info("-> tables/q4_grid_all.csv, q4_summary.json, figures/fig_q4_pareto.png")
    log.close()


if __name__ == "__main__":
    main()
