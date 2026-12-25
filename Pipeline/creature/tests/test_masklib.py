"""The texels of a sheet lie in the triangle that covers them, large triangles included."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from masklib import raster
except ImportError as error:
    raise unittest.SkipTest(f'numba or scipy is missing: {error}')


class Raster(unittest.TestCase):
    def test_margin_does_not_lie_over_the_neighbour(self):
        size, angle = 512, np.linspace(0, 2 * np.pi, 8)[:-1]
        ring, middle = .5 + .45 * np.c_[np.cos(angle), np.sin(angle)], np.array([.5, .5])
        uv = np.array([[middle, ring[i], ring[(i + 1) % 7]] for i in range(7)]); out = np.full((size, size, 3), -1.); raster(uv, size, out)
        r, x = np.nonzero(out[..., 0] >= 0); t = out[r, x]; w = np.clip(np.c_[t[:, 1:], 1 - t[:, 1:].sum(1)], 0, 1); w /= w.sum(1, keepdims=True)
        place = np.einsum('ni,nij->nj', w, uv[t[:, 0].astype(int)]) * size; real = np.c_[x + .5, size - r - .5]; inside = np.linalg.norm(real / size - .5, axis=1) < .38
        self.assertLess(np.linalg.norm(place - real, axis=1)[inside].max(), 1e-6)
        self.assertGreater((~inside).sum(), 0)


if __name__ == '__main__':
    unittest.main()
