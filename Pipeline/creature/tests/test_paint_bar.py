"""A sheet of narrow strips is judged by its strips, not by the empty sheet beside them; flat stays flat and rich stays rich."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import scipy                                                                # noqa: F401
    import paint_bar as B
except ImportError as error:
    raise unittest.SkipTest(f'scipy is missing: {error}')

ROOT = Path(__file__).resolve().parents[3]


def sheet(paint):
    """Strips 40 texels wide with 120 texels of black between them, and the UV of the strips."""
    a, uv = np.zeros((B.SIZE, B.SIZE), np.float32), []
    for x in range(60, B.SIZE - 60, 160):
        a[:, x:x + 40] = paint[:, x:x + 40]
        l, r = x / B.SIZE, (x + 40) / B.SIZE
        uv += [[[l, 0], [r, 0], [r, 1]], [[l, 0], [r, 1], [l, 1]]]
    return a, np.array(uv, float)


class Strips(unittest.TestCase):
    def bar(self, paint, mesh):
        a, uv = sheet(paint)
        (ROOT / '_tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as d:
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGB')
            im.save(Path(d) / 'T_BaseColor.png'); im.save(Path(d) / 'T_ORM.png'); np.savez(Path(d) / 'low.npz', uv=uv)
            return B.measure(d, B.covered(Path(d) / 'low.npz') if mesh else None)

    def test_one_tone_is_flat(self):
        flat = np.full((B.SIZE, B.SIZE), 120.)
        _, c, r = self.bar(flat, True)
        self.assertLess(max(c + r), 1.)
        self.assertGreater(max(self.bar(flat, False)[1]), 10.)                  # what the empty sheet did to it before

    def test_the_spread_of_the_strips_is_found(self):
        y = np.arange(B.SIZE)[:, None] * np.ones(B.SIZE)
        _, c, _ = self.bar(120 + 28 * np.sin(y * 2 * np.pi / 130), True)        # waves of 130 texels: the band `broad`, spread 19.8
        self.assertGreater(c[2], 14)
        self.assertLess(c[2], 22)
        self.assertLess(c[0], 3)


class Wet(unittest.TestCase):
    """The same amount of dark, light and shine, laid in the folds or beside them."""

    def paint(self, rough_in_folds, dark=20, pale=150):
        fold = (np.arange(B.SIZE)[None, :] // 128 % 2 == 0) * np.ones((B.SIZE, 1))
        colour = np.where(fold > 0, dark, pale)
        ao, rough = np.where(fold > 0, 90, 250), np.where(fold > 0, rough_in_folds, 290 - rough_in_folds)
        (ROOT / '_tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as d:
            Image.fromarray(np.dstack([colour] * 3).astype(np.uint8)).save(Path(d) / 'T_BaseColor.png')
            Image.fromarray(np.dstack([ao, rough, 0 * ao]).astype(np.uint8)).save(Path(d) / 'T_ORM.png')
            return B.where(d)

    def test_shine_hidden_in_the_folds_is_found(self):
        d, p, g = self.paint(40)
        self.assertLess(d, B.WET[0]); self.assertGreater(p, B.WET[1]); self.assertGreater(g, B.WET[2])
        self.assertLess(self.paint(250)[2], 0)

    def test_an_even_sheet_has_neither_dark_nor_light(self):
        d, p, _ = self.paint(40, 70, 80)
        self.assertGreater(d, B.WET[0]); self.assertLess(p, B.WET[1])


if __name__ == '__main__':
    unittest.main()
