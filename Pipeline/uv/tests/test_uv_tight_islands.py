import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uv_tight_islands  # noqa: E402


def square(x, y, s, v0):
    """Two triangles of one island (shared edge, shared vertices v0..v0+3), lower left at (x, y), side s (0-1 units)."""
    p = np.array([[x, y], [x + s, y], [x + s, y + s], [x, y + s]])
    return [p[[0, 1, 2]], p[[0, 2, 3]]], [[v0, v0 + 1, v0 + 2], [v0, v0 + 2, v0 + 3]]


class TightCase(unittest.TestCase):
    def test_diagonal_neighbour_closer_than_the_gap_is_found_and_the_smaller_moves(self):
        t1, v1 = square(0.1, 0.1, 0.2, 0)
        t2, v2 = square(0.3 + 10 / 4096, 0.3 + 10 / 4096, 0.01, 10)     # diagonal: about 14 px from the corner
        t3, v3 = square(0.7, 0.7, 0.1, 20)                              # far away
        tris = np.array(t1 + t2 + t3, float)
        vid = np.array(v1 + v2 + v3)
        report, move = uv_tight_islands.tight(tris, vid, 4096, 17.0)
        self.assertEqual(len(report), 1)
        self.assertAlmostEqual(report[0]['px'], 10 * 2 ** 0.5, delta=0.6)
        self.assertEqual(move, [[2, 3]])
        self.assertEqual(uv_tight_islands.tight(tris, vid, 4096, 12.0), ([], []))


if __name__ == '__main__':
    unittest.main()
