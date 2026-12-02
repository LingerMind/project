from __future__ import annotations

import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import Config
from src.reference_impl import metabolism as met
from src.reference_impl.dynamics import simulate_climb
from src.terrain import TerrainProfile

HAVE_SCIPY = find_spec("scipy") is not None


class TestMetabolism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Config().params

    def test_resting_rate_matches_acsm(self):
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

    def test_rk4_matches_solve_ivp(self):
        from src.reference_impl.crosscheck import compare

        row = compare("baseline", dt=1.0)
        self.assertEqual(row["rk4_reason"], row["scipy_reason"])
        self.assertLess(row["time_dev_min"], 0.05, row)
        self.assertLess(row["elev_dev_m"], 1.0, row)


if __name__ == "__main__":
    unittest.main(verbosity=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
