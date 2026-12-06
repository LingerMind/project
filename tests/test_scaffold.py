from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import units as u
from src.config import Config
from src.terrain import TerrainProfile, repeat_profile, tobler_speed_mps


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
            self.assertIn(r["type"], {"given", "literature", "derived", "assumption", "decision", "numerical"})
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
