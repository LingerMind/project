"""Unit tests for the physics layer. Run with: python -m unittest discover -s tests -v

Deliberately dependency-free (stdlib unittest) so a clean machine can run the
test suite without installing pytest.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import metabolism as met  # noqa: E402
from src import units as u  # noqa: E402
from src.config import Config  # noqa: E402
from src.dynamics import simulate_climb  # noqa: E402
from src.terrain import TerrainProfile, repeat_profile, tobler_speed_mps  # noqa: E402

try:
    import scipy  # noqa: F401
    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False


class TestUnits(unittest.TestCase):
    def test_deg_grade_percent(self):
        self.assertAlmostEqual(u.grade_from_deg(45.0), 1.0, places=9)
        self.assertAlmostEqual(u.percent_from_deg(26.565051177), 50.0, places=3)

    def test_vertical_component(self):
        self.assertAlmostEqual(u.vertical_speed(1.0, 30.0), 0.5, places=6)
        self.assertAlmostEqual(u.horizontal_speed(1.0, 60.0), 0.5, places=6)

    def test_roundtrip(self):
        self.assertAlmostEqual(u.path_speed_from_vertical(0.5, 30.0), 1.0, places=6)

    def test_wh_conversion(self):
        self.assertAlmostEqual(u.w_to_wh_per_s(3600.0), 1.0, places=9)
        self.assertAlmostEqual(u.wh_to_j(1.0), 3600.0, places=6)


class TestConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = Config()

    def test_all_params_have_metadata(self):
        for r in self.cfg.params.to_rows():
            self.assertTrue(r["unit"], f"{r['id']} has no unit")
            self.assertIn(r["type"], {"given", "literature", "assumption", "decision"})
            self.assertTrue(r["source"], f"{r['id']} has no source")

    def test_scenario_refs_resolved(self):
        t = self.cfg["user_scenarios"]["tourist"]
        self.assertIsInstance(t["m_body"], float)
        self.assertEqual(t["m_body"], 65.0)

    def test_missing_param_raises(self):
        with self.assertRaises(KeyError):
            self.cfg.params("does_not_exist")


class TestTerrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.terrain = TerrainProfile.from_csv("baseline")

    def test_clean_profile(self):
        self.assertEqual(self.terrain.validate(), [])

    def test_continuity(self):
        for a, b in zip(self.terrain.segments, self.terrain.segments[1:]):
            self.assertAlmostEqual(a.s_end, b.s_start, places=6)

    def test_elevation_endpoint(self):
        expected = sum(s.length * math.sin(math.radians(s.slope_deg)) for s in self.terrain.segments)
        self.assertAlmostEqual(self.terrain.elevation_at(self.terrain.total_length), expected, places=6)

    def test_elevation_monotone(self):
        prev = -1.0
        for s in range(0, int(self.terrain.total_length) + 1, 50):
            h = self.terrain.elevation_at(s)
            self.assertGreaterEqual(h + 1e-9, prev)
            prev = h

    def test_inverse_mapping(self):
        for h in (0.0, 100.0, 500.0):
            s = self.terrain.position_of_elevation(h)
            self.assertAlmostEqual(self.terrain.elevation_at(s), h, places=6)

    def test_repeat_profile_stacks_continuously(self):
        ext = repeat_profile(self.terrain, times=3)
        self.assertEqual(ext.validate(), [])
        self.assertAlmostEqual(ext.total_length, 3 * self.terrain.total_length, places=6)
        self.assertAlmostEqual(ext.total_gain, 3 * self.terrain.total_gain, places=4)

    def test_tobler_speed_decreases_with_slope(self):
        speeds = [tobler_speed_mps(t) for t in (0, 10, 20, 30)]
        self.assertTrue(all(a > b for a, b in zip(speeds, speeds[1:])))


class TestMetabolism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Config().params

    def test_resting_rate_matches_acsm(self):
        """Cross-check: 3.5 ml/kg/min * 20.1 J/ml / 60 = 1.17 W/kg ~ 1.2 W/kg (given)."""
        p = self.p
        p_rest = p("acsm_rest") * 65.0 * p("o2_energy_equivalent") / 60.0
        self.assertAlmostEqual(p_rest / 65.0, p("rmr_w_per_kg"), delta=0.05)

    def test_monotone_in_slope(self):
        vals = [met.metabolic_power(65.0, 2.0, 1.0, t, p=self.p) for t in (0, 10, 20, 30)]
        self.assertTrue(all(a < b for a, b in zip(vals, vals[1:])))

    def test_monotone_in_speed_and_load(self):
        self.assertLess(
            met.metabolic_power(65.0, 2.0, 0.8, 15.0, p=self.p),
            met.metabolic_power(65.0, 2.0, 1.2, 15.0, p=self.p),
        )
        self.assertLess(
            met.metabolic_power(65.0, 0.0, 1.0, 15.0, p=self.p),
            met.metabolic_power(65.0, 18.0, 1.0, 15.0, p=self.p),
        )

    def test_steps_increase_cost(self):
        no_step = met.metabolic_power(65.0, 2.0, 1.0, 20.0,
                                      step_height=0.0, step_fraction=0.0, p=self.p)
        with_step = met.metabolic_power(65.0, 2.0, 1.0, 20.0,
                                        step_height=0.15, step_fraction=1.0, p=self.p)
        self.assertLess(no_step, with_step)

    def test_assist_reduces_cost(self):
        base = met.metabolic_power(65.0, 2.0, 0.6, 20.0, carrying_device=True,
                                   battery_mass=2.0, p=self.p)
        assist = met.metabolic_power(65.0, 2.0, 0.6, 20.0, carrying_device=True,
                                     battery_mass=2.0, assist_level=0.8, p=self.p)
        self.assertLess(assist, base)

    def test_saving_never_exceeds_cap(self):
        p = self.p
        bd = met.power_breakdown(
            65.0, 2.0, 1.0, 25.0, carrying_device=True, battery_mass=4.0,
            assist_level=1.0, p=p,
        )
        self.assertLessEqual(bd["P_save"], p("max_saving_fraction") * bd["P_loco"] + 1e-9)
        self.assertGreaterEqual(bd["P_met"], bd["P_rest"] - 1e-9)

    def test_assist_power_zero_on_flat(self):
        bd = met.power_breakdown(65.0, 2.0, 1.0, 0.0, carrying_device=True,
                                 battery_mass=2.0, assist_level=1.0, p=self.p)
        self.assertAlmostEqual(bd["P_mech"], 0.0, places=9)

    def test_fatigue_increases_cost(self):
        self.assertLess(
            met.metabolic_power(65.0, 2.0, 1.0, 15.0, fatigue=0.0, p=self.p),
            met.metabolic_power(65.0, 2.0, 1.0, 15.0, fatigue=1.0, p=self.p),
        )

    def test_models_agree_within_order_of_magnitude(self):
        for t in (0.0, 10.0, 20.0):
            vals = [met.metabolic_power(65.0, 2.0, 1.0, t, model=m, p=self.p)
                    for m in met.BASE_MODELS]
            self.assertLess(max(vals) / min(vals), 1.6, f"models disagree at {t} deg: {vals}")

    def test_invalid_model_rejected(self):
        with self.assertRaises(ValueError):
            met.power_breakdown(65, 2, 1.0, 10.0, model="nope", p=self.p)


class TestDynamics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Config().params
        cls.terrain = TerrainProfile.from_csv("steep")

    def test_energy_never_negative(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=0.5,
                             stop_on_depletion=False, p=self.p)
        self.assertGreaterEqual(min(res.E), -1e-9)

    def test_fatigue_bounded(self):
        res = simulate_climb(75, 18, 1.0, self.terrain, battery_mass=4.0, p=self.p)
        self.assertLessEqual(max(res.F), 1.0 + 1e-9)
        self.assertGreaterEqual(min(res.F), 0.0)

    def test_elevation_consistent_with_distance(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p)
        for s, h in zip(res.S[::50], res.H[::50]):
            self.assertAlmostEqual(h, self.terrain.elevation_at(s), delta=1.0)

    def test_small_battery_depletes_first(self):
        res = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=0.2, p=self.p)
        self.assertEqual(res.stop_reason, "battery_depleted")

    def test_reproducible(self):
        a = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p)
        b = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p)
        self.assertAlmostEqual(a.stop_time, b.stop_time, places=9)
        self.assertAlmostEqual(a.max_elevation, b.max_elevation, places=9)

    def test_step_size_stability(self):
        coarse = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=2.0)
        fine = simulate_climb(65, 2, 1.0, self.terrain, battery_mass=2.0, p=self.p, dt=0.5)
        self.assertAlmostEqual(coarse.max_elevation, fine.max_elevation, delta=5.0)


@unittest.skipUnless(HAVE_SCIPY, "scipy not installed; cross-check skipped")
class TestIntegratorCrossCheck(unittest.TestCase):
    """Our fixed-step RK4 must reproduce an independent adaptive solver."""

    def test_rk4_matches_solve_ivp(self):
        from src.crosscheck import compare

        row = compare("baseline", dt=1.0)
        self.assertEqual(row["rk4_reason"], row["scipy_reason"])
        self.assertLess(row["time_dev_min"], 0.05, row)
        self.assertLess(row["elev_dev_m"], 1.0, row)


if __name__ == "__main__":
    unittest.main(verbosity=2)
