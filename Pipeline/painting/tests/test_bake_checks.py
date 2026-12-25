import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bake_checks as stage  # noqa: E402


class PairTests(unittest.TestCase):
    def test_relief_ratio_drops_when_the_low_is_smoother(self):
        rng = np.random.default_rng(0)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base = np.full((64, 64), 90, np.uint8)
            high = base.copy()
            high[8:56, 8:56] = 160 + rng.integers(-40, 40, (48, 48))
            low = base.copy()
            low[8:56, 8:56] = 160 + rng.integers(-10, 10, (48, 48))
            Image.fromarray(high).save(tmp / 'h.png')
            Image.fromarray(low).save(tmp / 'l.png')
            out = stage.compose_pair(tmp / 'h.png', tmp / 'l.png', tmp / 'board.png')
            self.assertLess(out['relief_ratio'], 0.5)
            self.assertEqual(Image.open(tmp / 'board.png').size, (128, 64 + 48))
            same = stage.compose_pair(tmp / 'h.png', tmp / 'h.png', tmp / 'b2.png')
            self.assertEqual(same['relief_ratio'], 1.0)

    def test_relief_ignores_the_background(self):
        gray = np.zeros((10, 10), np.float32)
        gray[0, :] = 255                                 # an edge outside the subject
        mask = np.zeros((10, 10), bool)
        mask[3:8, 3:8] = True
        self.assertEqual(stage.relief(gray, mask), 0.0)

    def test_empty_exports_are_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            Image.new('RGB', (64, 64), (127, 127, 255)).save(tmp / 'flat.png')
            Image.fromarray(np.zeros((64, 64), np.uint16)).save(tmp / 'ao0.png')
            ramp = np.tile(np.arange(64, dtype=np.uint8) * 3, (64, 1))
            Image.fromarray(ramp).save(tmp / 'ao.png')
            self.assertFalse(stage.map_varies(tmp / 'flat.png'))
            self.assertFalse(stage.map_varies(tmp / 'ao0.png'))
            self.assertTrue(stage.map_varies(tmp / 'ao.png'))
            bumps = np.zeros((64, 64, 3), np.uint8)
            bumps[8:56, 8:56] = (128, 128, 250)
            bumps[8:56:4, 8:56] = (150, 110, 235)
            Image.fromarray(bumps).save(tmp / 'tangent.png')
            world = np.zeros((64, 64, 3), np.uint8)
            world[8:56, 8:56, 0] = np.linspace(40, 240, 48).astype(np.uint8)
            world[8:56, 8:56, 1] = 60
            world[8:56, 8:56, 2] = np.linspace(10, 250, 48).astype(np.uint8)[:, None]
            Image.fromarray(world).save(tmp / 'world.png')
            self.assertTrue(stage.map_varies(tmp / 'tangent.png', tangent=True))
            self.assertFalse(stage.map_varies(tmp / 'world.png', tangent=True))


if __name__ == '__main__':
    unittest.main()
