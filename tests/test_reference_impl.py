from __future__ import annotations

import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import Config
from src.reference_impl import metabolism as met
from src.reference_impl import risks
from src.reference_impl.dynamics import simulate_climb
from src.terrain import TerrainProfile

HAVE_SCIPY = find_spec("scipy") is not None


class TestMetabolismQ1(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = Config().params

    def test_resting_term_is_rmr(self):
        for f in (0.0, 0.5, 1.0):
            bd = met.power_breakdown(65.0, 2.0, 1.0, 15.0, fatigue=f, p=self.p)
            self.assertAlmostEqual(bd["P_rest"] / 65.0, self.p("rmr_w_per_kg"), delta=0.05)
            self.assertAlmostEqual(bd["P_rest"] / 65.0, 1.2, delta=0.05)

    def test_rest_share_independent_of_fatigue(self):
        a = met.power_breakdown(65.0, 2.0, 1.0, 15.0, fatigue=0.0, p=self.p)
        b = met.power_breakdown(65.0, 2.0, 1.0, 15.0, fatigue=1.0, p=self.p)
        self.assertAlmostEqual(a["P_rest"], b["P_rest"], places=9)

    def test_steps_do_not_change_gravity_work(self):
        flat = met.power_breakdown(65.0, 2.0, 1.0, 20.0, assist_level=0.8,
                                    step_height=0.0, step_fraction=0.0,
                                    battery_mass=2.0, carrying_device=True, p=self.p)
        stairs = met.power_breakdown(65.0, 2.0, 1.0, 20.0, assist_level=0.8,
                                      step_height=0.15, step_fraction=1.0,
                                      battery_mass=2.0, carrying_device=True, p=self.p)
        self.assertAlmostEqual(flat["P_mech"], stairs["P_mech"], places=9)
        self.assertLess(flat["P_met"], stairs["P_met"])

    def test_flat_ground_no_assist(self):
        bd = met.power_breakdown(65.0, 2.0, 1.0, 0.0, carrying_device=True,
                                 battery_mass=2.0, assist_level=1.0, p=self.p)
        self.assertAlmostEqual(bd["P_mech"], 0.0, places=9)
        self.assertAlmostEqual(bd["P_elec"], self.p("p_electronics_idle"), places=9)

    def test_saving_bounded_and_above_rest(self):
        for theta in (0.0, 10.0, 25.0):
            bd = met.power_breakdown(65.0, 2.0, 1.0, theta, carrying_device=True,
                                     battery_mass=4.0, assist_level=1.0, p=self.p)
            cap = min(self.p("chi_metabolic_replacement") * bd["P_mech"],
                      self.p("max_saving_fraction") * bd["P_loco"],
                      bd["P_loco"])
            self.assertLessEqual(bd["P_save"], cap + 1e-9)
            self.assertGreaterEqual(bd["P_met"], bd["P_rest"] - 1e-9)

    def test_phase_mismatch_penalty_only_above_reference(self):
        common = dict(carrying_device=True, battery_mass=2.0, assist_level=0.8, p=self.p)
        base = met.power_breakdown(65.0, 2.0, 1.0, 20.0, phase_error=0.0, **common)
        below = met.power_breakdown(65.0, 2.0, 1.0, 20.0, phase_error=0.10, **common)
        above = met.power_breakdown(65.0, 2.0, 1.0, 20.0, phase_error=0.16, **common)
        self.assertAlmostEqual(below["P_met"], base["P_met"], places=9)
        self.assertEqual(below["P_mismatch"], 0.0)
        self.assertGreater(above["P_met"], base["P_met"])
        self.assertGreater(above["P_mismatch"], 0.0)
        self.assertAlmostEqual(above["P_met"] - base["P_met"], above["P_mismatch"], places=6)

    def test_phase_mismatch_needs_assistance(self):
        off = met.power_breakdown(65.0, 2.0, 1.0, 20.0, phase_error=0.20,
                                  carrying_device=True, battery_mass=2.0,
                                  assist_level=0.0, p=self.p)
        self.assertEqual(off["P_mismatch"], 0.0)

    def test_electrical_and_metabolic_saving_are_distinct(self):
        low = met.power_breakdown(65.0, 2.0, 1.0, 20.0, carrying_device=True,
                                  battery_mass=2.0, assist_level=0.4, p=self.p)
        high = met.power_breakdown(65.0, 2.0, 1.0, 20.0, carrying_device=True,
                                   battery_mass=2.0, assist_level=0.8, p=self.p)
        self.assertGreater(high["P_elec"], low["P_elec"])
        self.assertGreater(high["P_save"], low["P_save"])
        self.assertNotAlmostEqual(high["P_elec"], high["P_save"], places=3)

    def test_monotonicity(self):
        base = met.metabolic_power(65.0, 2.0, 1.0, 10.0, p=self.p)
        self.assertLess(base, met.metabolic_power(65.0, 2.0, 1.0, 20.0, p=self.p))
        self.assertLess(base, met.metabolic_power(65.0, 2.0, 1.2, 10.0, p=self.p))
        self.assertLess(base, met.metabolic_power(65.0, 10.0, 1.0, 10.0, p=self.p))
        self.assertLess(
            met.metabolic_power(65.0, 2.0, 1.0, 20.0, assist_level=0.8,
                                carrying_device=True, battery_mass=2.0, p=self.p),
            met.metabolic_power(65.0, 2.0, 1.0, 20.0, assist_level=0.2,
                                carrying_device=True, battery_mass=2.0, p=self.p),
        )

    def test_models_agree_within_order_of_magnitude(self):
        for t in (0.0, 10.0, 20.0):
            vals = [met.metabolic_power(65.0, 2.0, 1.0, t, model=m, p=self.p)
                    for m in met.BASE_MODELS]
            self.assertLess(max(vals) / min(vals), 1.9, f"{t} deg: {vals}")

    def test_invalid_model_rejected(self):
        with self.assertRaises(ValueError):
            met.power_breakdown(65, 2, 1.0, 10.0, model="nope", p=self.p)


class TestDynamicsQ2(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = Config().params
        cls.terrain = TerrainProfile.from_csv("steep")

    def test_initial_energy_includes_efficiency(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0,
                             rest_policy={"mode": "none"}, p=self.p, dt=2.0)
        expected = (2.0 * self.p("battery_energy_density")
                    * self.p("battery_usable_fraction") * self.p("battery_round_trip"))
        self.assertAlmostEqual(res.meta["E0"], expected, places=6)

    def test_bounds_and_elevation_consistency(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=2.0)
        self.assertGreaterEqual(min(res.E), -1e-9)
        self.assertGreaterEqual(min(res.F), 0.0)
        self.assertLessEqual(max(res.F), 1.0 + 1e-6)
        for s, h in zip(res.S[::40], res.H[::40]):
            self.assertAlmostEqual(h, self.terrain.elevation_at(s), delta=1.0)

    def test_rest_turns_device_off(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=4.0, p=self.p, dt=1.0,
                             rest_policy={"mode": "fatigue_triggered",
                                          "trigger_fatigue": 0.3, "duration_min": 5})
        rests = [i for i, m in enumerate(res.mode) if m == "rest"]
        self.assertTrue(rests, "expected at least one rest phase")
        for i in rests:
            self.assertEqual(res.P_elec[i], 0.0)

    def test_depletion_keeps_device_and_stops_assist(self):
        res = simulate_climb(75, 18, 1.0, self.terrain, battery_mass=0.2,
                             stop_on_depletion=False, p=self.p, dt=1.0)
        self.assertIsNotNone(res.battery_depleted_at)
        after = [i for i in range(len(res.t)) if res.t[i] > res.battery_depleted_at]
        if after:
            self.assertTrue(all(res.u[i] == 0.0 for i in after))
            self.assertEqual(res.E[-1], 0.0)

    def test_extreme_batteries(self):
        tiny = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=0.2, p=self.p, dt=2.0)
        big = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=4.0, p=self.p, dt=2.0)
        self.assertEqual(tiny.stop_reason, "battery_depleted")
        self.assertGreater(big.max_elevation, tiny.max_elevation)

    def test_reproducible_and_step_stable(self):
        a = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=2.0)
        b = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=0.5)
        c = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=2.0)
        self.assertAlmostEqual(a.stop_time, c.stop_time, places=9)
        self.assertAlmostEqual(a.max_elevation, b.max_elevation, delta=5.0)


class TestRisksQ3(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = Config().params

    def test_circular_coefficient_removed(self):
        self.assertNotIn("knee_torque_coeff", self.p.ids())
        self.assertIn("knee_torque_flat", self.p.ids())
        self.assertIn("knee_torque_step", self.p.ids())

    def test_flat_benchmark(self):
        tau = risks.joint_torque(0.0, 65.0, 2.0, 0.0, 0.0, self.p)
        self.assertAlmostEqual(tau, 67.0 * self.p("knee_torque_flat"), places=6)

    def test_stair_benchmark_with_assist(self):
        m, load, u = 75.0, 18.0, 0.5
        tau = risks.joint_torque(0.0, m, load, u, 1.0, self.p)
        expected = (m + load) * (self.p("knee_torque_flat") + self.p("knee_torque_step")) \
            * (1.0 - self.p("exo_torque_share") * u)
        self.assertAlmostEqual(tau, expected, places=6)

    def test_r3_continuous_margin_penalty(self):
        weights = {"R3": 1.0}
        base = dict(scenario="t", r1_depleted=0.0, r1_energy_margin=2.0,
                    r1_passive_overload=0.05, r2_mismatch_event=0.0, r2_severity=0.5,
                    r3_peak_torque_nm=0.0)
        at_limit = risks.RiskReport(r3_exceedance=1.0, **base)
        at_08 = risks.RiskReport(r3_exceedance=0.8, **base)
        at_15 = risks.RiskReport(r3_exceedance=1.5, **base)
        s_limit = risks.weighted_components(at_limit, weights)["R3"]
        self.assertGreater(s_limit, 0.0)
        self.assertAlmostEqual(s_limit, (1.0 - 0.8) / 0.7, places=9)
        self.assertAlmostEqual(risks.weighted_components(at_08, weights)["R3"], 0.0, places=9)
        self.assertAlmostEqual(risks.weighted_components(at_15, weights)["R3"], 1.0, places=9)

    def test_torque_monotonicity(self):
        a = risks.joint_torque(10.0, 65.0, 2.0, 0.5, 0.5, self.p)
        self.assertLess(a, risks.joint_torque(20.0, 65.0, 2.0, 0.5, 0.5, self.p))
        self.assertLess(a, risks.joint_torque(10.0, 65.0, 2.0, 0.5, 1.0, self.p))
        self.assertLess(a, risks.joint_torque(10.0, 75.0, 18.0, 0.5, 0.5, self.p))
        self.assertGreater(a, risks.joint_torque(10.0, 65.0, 2.0, 1.0, 0.5, self.p))

    def test_units_are_newton_metres(self):
        tau = risks.joint_torque(26.0, 75.0, 18.0, 0.7, 0.9, self.p)
        self.assertTrue(20.0 < tau < 400.0)

    def test_r2_is_event_plus_severity(self):
        terrain = TerrainProfile.from_csv("baseline")
        res = simulate_climb(65, 2, 1.0, terrain, battery_mass=2.0, p=self.p, dt=2.0,
                             rest_policy={"mode": "none"})
        ok = risks.evaluate_risks(res, "tourist", m_body=65, load_kg=2, battery_mass=2.0,
                                  phase_error=0.08, p=self.p)
        bad = risks.evaluate_risks(res, "tourist", m_body=65, load_kg=2, battery_mass=2.0,
                                   phase_error=0.15, p=self.p)
        self.assertEqual(ok.r2_mismatch_event, 0.0)
        self.assertEqual(bad.r2_mismatch_event, 1.0)
        self.assertGreater(bad.r2_severity, 0.0)
        ok.composite = risks.composite_score(ok, risks.scenario_weights("tourist"))
        bad.composite = risks.composite_score(bad, risks.scenario_weights("tourist"))
        self.assertGreater(bad.composite, ok.composite)


class TestControlAndOptimisationQ4(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.p = Config().params

    def test_policy_bounds(self):
        from src.reference_impl import control
        pol = control.state_aware()
        for theta in (0.0, 10.0, 30.0):
            for f in (0.0, 0.5, 1.0):
                for soc in (0.0, 0.5, 1.0):
                    u = pol(theta, f, soc, 0.0)
                    self.assertGreaterEqual(u, 0.0)
                    self.assertLessEqual(u, 1.0)

    def test_torque_guard_raises_to_need_never_lowers(self):
        from src.reference_impl import control
        terrain = TerrainProfile.from_csv("baseline")
        guarded = control.with_torque_limit(control.constant(0.0), 75.0, 18.0, terrain, self.p)
        steep = guarded(26.0, 0.9, 0.8, 2100.0)
        self.assertGreater(steep, 0.0)
        tau = risks.joint_torque(26.0, 75.0, 18.0, steep, 0.9, self.p)
        self.assertLessEqual(tau, self.p("torque_limit") + 1e-6)
        mild = control.with_torque_limit(control.constant(0.3), 65.0, 2.0, terrain, self.p)
        for s in np.linspace(0.0, 100.0, 11):
            self.assertGreaterEqual(mild(5.0, 0.0, 1.0, s), 0.3 - 1e-12)

    def test_torque_cap_respected(self):
        from src.reference_impl import control
        terrain = TerrainProfile.from_csv("baseline")
        guarded = control.with_torque_limit(control.state_aware(), 75.0, 18.0, terrain, self.p)
        for theta in (10.0, 20.0, 30.0):
            u = guarded(theta, 0.9, 0.8, 100.0)
            tau = risks.joint_torque(theta, 75.0, 18.0, u, 1.0, self.p)
            self.assertLessEqual(tau, self.p("torque_limit") + 1e-6)

    def test_cost_scenarios_are_labelled(self):
        r = self.p.record("cost_exo_unit")
        self.assertEqual(r["type"], "assumption")
        self.assertIn("情景", r["source"])

    def test_joint_not_worse_than_hierarchical(self):
        from src.reference_impl import optimization
        terrain = TerrainProfile.from_csv("baseline")
        grid = [
            {"name": "state_aware", "theta_on": 6.0, "u_max": 0.85},
            {"name": "state_aware", "theta_on": 10.0, "u_max": 0.6},
            {"name": "constant", "level": 0.5},
        ]
        out = optimization.compare_joint_vs_hierarchical(
            65.0, 2.0, 1.0, terrain, [1.0, 2.0, 3.0], grid, p=self.p, dt=2.0,
            rest_policy={"mode": "none"},
        )
        self.assertGreaterEqual(out["gap_battery_first"], -1e-9)
        self.assertGreaterEqual(out["gap_policy_first"], -1e-9)
        self.assertFalse(np.isnan(out["joint"].objective))


@unittest.skipUnless(HAVE_SCIPY, "scipy not installed; cross-check skipped")
class TestIntegratorCrossCheck(unittest.TestCase):

    def test_rk4_matches_solve_ivp(self):
        from src.reference_impl.crosscheck import compare

        row = compare("baseline", dt=1.0)
        self.assertEqual(row["rk4_reason"], row["scipy_reason"])
        self.assertLess(row["time_dev_min"], 0.05, row)
        self.assertLess(row["elev_dev_m"], 1.0, row)


if __name__ == "__main__":
    unittest.main(verbosity=2)
