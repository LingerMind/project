from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

from .. import plotting
from . import control, dynamics, economics, metabolism as met, risks
from ..config import Config
from ..io_utils import RunLog, set_log_dir, write_csv, write_json
from .paths import FIGS, LOGS, TABLES, ensure_dirs
from ..terrain import TerrainProfile, available_profiles


def q1_sweep(cfg: Config, log: RunLog) -> List[Dict[str, Any]]:
    p = cfg.params
    sc = cfg["user_scenarios"]
    modes = cfg["assist_modes"]
    rows: List[Dict[str, Any]] = []

    slopes = np.arange(0.0, 36.0, 2.5)
    speeds = [0.8, 1.0, 1.2, 1.4]
    loads = [0.0, 5.0, 10.0, 18.0, 25.0]
    steps = [0.0, 0.10, 0.125, 0.15, 0.175, 0.20]

    for key, user in sc.items():
        battery = float(user["battery_mass_kg"])
        for mode_name, mode in modes.items():
            carrying = bool(mode["carries_device"])
            for theta in slopes:
                for v in speeds:
                    bd = met.power_breakdown(
                        float(user["m_body"]), float(user["load_kg"]), v, float(theta),
                        assist_level=float(mode["assist_level"]),
                        battery_mass=battery, carrying_device=carrying,
                        step_height=0.0, step_fraction=0.0, p=p,
                    )
                    rows.append({
                        "scenario": key, "mode": mode_name, "sweep": "slope_speed",
                        "theta_deg": round(float(theta), 2), "v_mps": v, "load_kg": user["load_kg"],
                        "step_height_m": 0.0, "step_fraction": 0.0,
                        "P_met_w": round(bd["P_met"], 2), "P_elec_w": round(bd["P_elec"], 2),
                        "P_save_w": round(bd["P_save"], 2), "net_gain_w": round(bd["net_gain"], 2),
                        "P_met_per_kg": round(bd["P_met"] / float(user["m_body"]), 3),
                    })
            for load in loads:
                bd = met.power_breakdown(
                    float(user["m_body"]), load, 1.0, 12.0,
                    assist_level=float(mode["assist_level"]),
                    battery_mass=battery, carrying_device=carrying, p=p,
                )
                rows.append({
                    "scenario": key, "mode": mode_name, "sweep": "load",
                    "theta_deg": 12.0, "v_mps": 1.0, "load_kg": load,
                    "step_height_m": 0.0, "step_fraction": 0.0,
                    "P_met_w": round(bd["P_met"], 2), "P_elec_w": round(bd["P_elec"], 2),
                    "P_save_w": round(bd["P_save"], 2), "net_gain_w": round(bd["net_gain"], 2),
                    "P_met_per_kg": round(bd["P_met"] / float(user["m_body"]), 3),
                })
            for h in steps:
                bd = met.power_breakdown(
                    float(user["m_body"]), float(user["load_kg"]), 0.6, 20.0,
                    assist_level=float(mode["assist_level"]),
                    step_height=h, step_fraction=1.0 if h > 0 else 0.0,
                    battery_mass=battery, carrying_device=carrying, p=p,
                )
                rows.append({
                    "scenario": key, "mode": mode_name, "sweep": "step",
                    "theta_deg": 20.0, "v_mps": 0.6, "load_kg": user["load_kg"],
                    "step_height_m": h, "step_fraction": 1.0 if h > 0 else 0.0,
                    "P_met_w": round(bd["P_met"], 2), "P_elec_w": round(bd["P_elec"], 2),
                    "P_save_w": round(bd["P_save"], 2), "net_gain_w": round(bd["net_gain"], 2),
                    "P_met_per_kg": round(bd["P_met"] / float(user["m_body"]), 3),
                })

    write_csv(rows, TABLES / "q1_power_sweep.csv")
    log.info(f"Q1 sweep: {len(rows)} rows -> tables/q1_power_sweep.csv")
    return rows


def q1_crosscheck(cfg: Config, log: RunLog) -> List[Dict[str, Any]]:
    p = cfg.params
    rows = []
    for theta in np.arange(0.0, 31.0, 2.5):
        for model in met.BASE_MODELS:
            bd = met.power_breakdown(65.0, 2.0, 1.0, float(theta), model=model, p=p)
            rows.append({
                "model": model, "theta_deg": round(float(theta), 2),
                "P_met_w": round(bd["P_met"], 2),
                "P_met_per_kg": round(bd["P_met"] / 65.0, 3),
            })
    write_csv(rows, TABLES / "q1_model_crosscheck.csv")
    log.info(f"Q1 cross-check: {len(rows)} rows -> tables/q1_model_crosscheck.csv")
    return rows


def q1_figures(cfg: Config, log: RunLog) -> None:
    p = cfg.params
    slopes = np.arange(0.0, 36.0, 1.0)
    curves, delta = {}, {}
    for mode_name in ("none", "active", "passive"):
        mode = cfg["assist_modes"][mode_name]
        y = [
            met.metabolic_power(65.0, 2.0, 1.0, float(t),
                                assist_level=float(mode["assist_level"]),
                                battery_mass=2.0,
                                carrying_device=bool(mode["carries_device"]), p=p)
            for t in slopes
        ]
        curves[mode_name] = {"x": slopes, "y": y}
        if mode_name != "none":
            base = curves["none"]["y"]
            delta[mode_name] = {
                "x": slopes,
                "y": [100.0 * (bb - yy) / bb for yy, bb in zip(y, base)],
            }
    plotting.q1_power_vs_slope(curves, "Tourist, 65 kg, 2 kg load, 1.0 m/s", delta)

    speed_curves = {
        m: {"x": [0.6, 0.8, 1.0, 1.2, 1.4, 1.6],
            "y": [met.metabolic_power(65.0, 2.0, v, 15.0,
                                      assist_level=0.0 if m == "none" else 0.65,
                                      battery_mass=2.0, carrying_device=m != "none", p=p)
                  for v in [0.6, 0.8, 1.0, 1.2, 1.4, 1.6]]}
        for m in ("none", "active")
    }
    load_curves = {
        m: {"x": [0, 5, 10, 15, 18, 25],
            "y": [met.metabolic_power(65.0, L, 1.0, 15.0,
                                      assist_level=0.0 if m == "none" else 0.65,
                                      battery_mass=2.0, carrying_device=m != "none", p=p)
                  for L in [0, 5, 10, 15, 18, 25]]}
        for m in ("none", "active")
    }
    step_curves = {
        m: {"x": [0.0, 0.10, 0.125, 0.15, 0.175, 0.20],
            "y": [met.metabolic_power(65.0, 2.0, 1.0, 20.0, step_height=h,
                                      step_fraction=1.0 if h > 0 else 0.0,
                                      assist_level=0.0 if m == "none" else 0.65,
                                      battery_mass=2.0, carrying_device=m != "none", p=p)
                  for h in [0.0, 0.10, 0.125, 0.15, 0.175, 0.20]]}
        for m in ("none", "active")
    }
    plotting.q1_sensitivity_panels(
        [
            {"xlabel": "Walking speed (m/s)", "ylabel": "Metabolic power (W)",
             "title": "$\\theta$ = 15 deg, 2 kg", "curves": speed_curves},
            {"xlabel": "Carried load (kg)", "ylabel": "Metabolic power (W)",
             "title": "$\\theta$ = 15 deg, 1.0 m/s", "curves": load_curves},
            {"xlabel": "Step riser height (m)", "ylabel": "Metabolic power (W)",
             "title": "$\\theta$ = 20 deg stairs", "curves": step_curves},
        ]
    )

    series = {}
    for model in met.BASE_MODELS:
        series[model] = {"x": slopes, "y": [
            met.metabolic_power(65.0, 2.0, 1.0, float(t), model=model, p=p) for t in slopes
        ]}
    plotting.q1_model_crosscheck(series)
    log.info("Q1 figures written (3 files)")


def q2_runs(cfg: Config, log: RunLog) -> Dict[str, Any]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    warnings = terrain.validate()
    for w in warnings:
        log.info(f"[terrain warning] {w}")
    log.info(f"baseline: length {terrain.total_length:.0f} m, gain {terrain.total_gain:.1f} m")

    results, rows, risk_rows = {}, [], []
    for key, user in cfg["user_scenarios"].items():
        m_body, load = float(user["m_body"]), float(user["load_kg"])
        v_cmd = float(user["speed_mps"])
        battery = float(user["battery_mass_kg"])
        rp = dict(user["rest_policy"])
        policy = control.with_torque_limit(control.state_aware(), m_body, load, terrain, p)

        res = dynamics.simulate_climb(
            m_body, load, v_cmd, terrain,
            battery_mass=battery, assist_policy=policy,
            rest_policy=rp, p=p, stop_on_depletion=True,
        )
        results[user["label_en"]] = res
        s = res.summary()
        s.update({"scenario": key, "battery_mass_kg": battery,
                  "terrain_gain_m": round(terrain.total_gain, 1)})
        rows.append(s)
        log.info(
            f"Q2 {key}: stop={res.stop_reason} at {res.stop_time/60:.1f} min, "
            f"H={res.max_elevation:.1f}/{terrain.total_gain:.0f} m, "
            f"E_left={res.E[-1]:.1f} Wh, F_end={res.F[-1]:.3f}"
        )

        res2 = dynamics.simulate_climb(
            m_body, load, v_cmd, terrain,
            battery_mass=battery, assist_policy=policy,
            rest_policy=rp, p=p, stop_on_depletion=False,
        )
        rep = risks.evaluate_risks(
            res2, key, m_body=m_body, load_kg=load, battery_mass=battery, p=p
        )
        rep.composite = risks.composite_score(rep, risks.scenario_weights(key))
        risk_rows.append(rep.to_row())
        log.info(
            f"Q3 {key}: R1 depleted={rep.r1_depleted:.0f} margin={rep.r1_energy_margin:.2f} "
            f"R2 event={rep.r2_mismatch_event:.0f} sev={rep.r2_severity:.2f} "
            f"R3 peak={rep.r3_peak_torque_nm:.1f} Nm "
            f"({rep.r3_exceedance:.2f}x limit)"
        )

    write_csv(rows, TABLES / "q2_climb_summary.csv")
    write_csv(risk_rows, TABLES / "q3_risk_baseline.csv")
    plotting.q2_trajectories(results)

    tourist = cfg["user_scenarios"]["tourist"]
    sweep = []
    for mb in cfg["sweeps"]["battery_mass_kg"]:
        res = dynamics.simulate_climb(
            float(tourist["m_body"]), float(tourist["load_kg"]), float(tourist["speed_mps"]),
            terrain, battery_mass=mb,
            assist_policy=control.with_torque_limit(
                control.state_aware(), float(tourist["m_body"]),
                float(tourist["load_kg"]), terrain, p
            ),
            rest_policy=dict(tourist["rest_policy"]), p=p,
        )
        sweep.append({
            "battery_mass_kg": mb,
            "energy_wh": round(mb * p("battery_energy_density"), 0),
            "time_min": round(res.stop_time / 60.0, 1),
            "max_elevation_m": round(res.max_elevation, 1),
            "stop_reason": res.stop_reason,
            "soc_end": round(float(res.E[-1]), 1),
        })
    write_csv(sweep, TABLES / "q2_battery_sweep.csv")
    plotting.q2_battery_sweep(sweep)
    log.info("Q2 battery sweep written")

    return {
        "terrain_total_gain_m": round(terrain.total_gain, 1),
        "terrain_length_m": terrain.total_length,
        "scenarios": rows,
        "risks": risk_rows,
        "battery_sweep": sweep,
    }


def q2_f0_sweep(cfg: Config, log: RunLog) -> List[Dict[str, Any]]:
    p = cfg.params
    terrain = TerrainProfile.from_csv("baseline")
    rows = []
    for key, user in cfg["user_scenarios"].items():
        for f0 in (0.0, 0.05, 0.15):
            res = dynamics.simulate_climb(
                float(user["m_body"]), float(user["load_kg"]), float(user["speed_mps"]),
                terrain, battery_mass=float(user["battery_mass_kg"]),
                assist_policy=control.with_torque_limit(
                    control.state_aware(), float(user["m_body"]),
                    float(user["load_kg"]), terrain, p
                ),
                rest_policy=dict(user["rest_policy"]), p=p,
                fatigue_0=f0, stop_on_depletion=False,
            )
            rows.append({
                "scenario": key,
                "fatigue_0": f0,
                "stop_reason": res.stop_reason,
                "max_elevation_m": round(res.max_elevation, 1),
                "stop_time_min": round(res.stop_time / 60.0, 1),
                "fatigue_end": round(float(res.F[-1]), 3),
            })
    write_csv(rows, TABLES / "q2_f0_sweep.csv")
    for r in rows:
        log.info(
            f"F0 {r['scenario']} F0={r['fatigue_0']}: stop={r['stop_reason']} at "
            f"{r['stop_time_min']} min, H={r['max_elevation_m']} m, F_end={r['fatigue_end']}"
        )
    return rows


def q4_cost_preview(cfg: Config, log: RunLog) -> Dict[str, Any]:
    p = cfg.params
    sc = economics.scenarios_from_params(p)
    out = {}
    for name, s in sc.items():
        cost = economics.annual_cost(s, 2.0, p)
        bcr = economics.benefit_cost_ratio(cost, s.revenue_per_trip, metabolic_relief_kj=0.0)
        out[name] = {
            "cost_per_trip": round(cost["cost_per_trip"], 2),
            "annual_cost": round(cost["total_per_year"], 0),
            "bcr_revenue_only": round(bcr["bcr"], 3),
        }
        log.info(f"Q4 cost preview [{name}]: CNY {cost['cost_per_trip']:.2f}/trip, "
                 f"BCR(revenue only)={bcr['bcr']:.2f}")
    return out


def main() -> None:
    ensure_dirs()
    set_log_dir(LOGS)
    plotting.set_output_dir(FIGS)
    log = RunLog("baseline")
    cfg = Config()
    log.info(f"parameter version {cfg.version}")
    cfg.params.export_csv(TABLES / "parameter_master.csv")

    terrain_rows: List[Dict[str, Any]] = []
    for profile in available_profiles():
        terrain_rows.extend(TerrainProfile.from_csv(profile).to_rows())
    write_csv(terrain_rows, TABLES / "terrain_segments.csv")
    log.info(f"terrain: {len(terrain_rows)} segments over {len(available_profiles())} profiles")

    q1_sweep(cfg, log)
    q1_crosscheck(cfg, log)
    q1_figures(cfg, log)
    q2 = q2_runs(cfg, log)
    f0 = q2_f0_sweep(cfg, log)
    q4 = q4_cost_preview(cfg, log)

    summary = {"parameter_version": cfg.version, "q2": q2, "q2_f0_sweep": f0,
               "q4_cost_preview": q4}
    write_json(summary, TABLES / "baseline_summary.json")
    log.info("baseline summary -> tables/baseline_summary.json")
    log.close()


if __name__ == "__main__":
    main()
