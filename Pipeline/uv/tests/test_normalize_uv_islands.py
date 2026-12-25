"""Island scale of normalize_uv_islands.py: the target ratio, raised to the density floor for compressed islands."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import normalize_uv_islands as norm  # noqa: E402


class IslandFactorTests(unittest.TestCase):
    def test_target_scale_without_floor_or_when_the_floor_holds(self):
        self.assertAlmostEqual(norm.island_factor(4.0, 1.0, 1.0)[0], 2.0)
        factor, boosted = norm.island_factor(4.0, 1.0, 1.0, min_density_px_cm=20.0, floor_px_cm=30.0)
        self.assertEqual((factor, boosted), (2.0, False))                  # 20 x 2 = 40 >= 30.6

    def test_compressed_island_is_raised_to_the_floor_with_margin(self):
        factor, boosted = norm.island_factor(1.0, 1.0, 1.0, min_density_px_cm=25.0, floor_px_cm=30.0)
        self.assertTrue(boosted)
        self.assertAlmostEqual(25.0 * factor, 30.0 * norm.FLOOR_MARGIN)

    def test_boost_is_capped(self):
        factor, boosted = norm.island_factor(1.0, 1.0, 1.0, min_density_px_cm=1.0, floor_px_cm=30.0)
        self.assertTrue(boosted)
        self.assertAlmostEqual(factor, norm.MAX_BOOST)
        self.assertTrue(math.isclose(norm.island_factor(1.0, 1.0, 1.0, None, 30.0)[0], 1.0))


if __name__ == '__main__':
    unittest.main()
