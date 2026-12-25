"""Geodesic bone labels: the region constraint keeps a bone from walking through a contact into another bone's piece."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import geodesic_labels  # noqa: E402


def strip(n):
    """A chain of n vertices along x, unit steps, flat edges."""
    V = np.c_[np.arange(n, dtype=float), np.zeros(n), np.zeros(n)]
    E = np.c_[np.arange(n - 1), np.arange(1, n)]
    return V, E, np.zeros(n - 1)


class GeodesicLabelsTest(unittest.TestCase):
    def test_unconstrained_takes_the_nearest_seed(self):
        V, E, C = strip(10)
        label, _ = geodesic_labels.labels(V, E, C, np.array([0, 9]), np.array([0, 1]))
        self.assertEqual(label.tolist(), [0] * 5 + [1] * 5)

    def test_region_stops_a_bone_at_its_border(self):
        # bone 1 (a leg) seeds next to the far end, bone 0 (the trunk) at vertex 0: without a region the leg takes the
        # vertices closer to it (the sternum through the elbow contact); with its region it stops at vertex 7
        V, E, C = strip(10)
        S, L = np.array([0, 9]), np.array([0, 1])
        M = np.ones((10, 2), bool)
        M[:7, 1] = False
        label, dist = geodesic_labels.labels(V, E, C, S, L, M=M)
        self.assertEqual(label.tolist(), [0] * 7 + [1] * 3)
        self.assertTrue(np.isfinite(dist).all())

    def test_vertex_outside_every_region_stays_unreached(self):
        V, E, C = strip(6)
        M = np.ones((6, 2), bool)
        M[3] = False
        label, _ = geodesic_labels.labels(V, E, C, np.array([0, 5]), np.array([0, 1]), M=M)
        self.assertEqual(label[3], -1)

    def test_concave_crease_costs_more(self):
        V, E, _ = strip(10)
        C = np.zeros(9)
        C[2] = -1.0                                         # a concave crease between vertices 2 and 3
        label, _ = geodesic_labels.labels(V, E, C, np.array([0, 9]), np.array([0, 1]), crease=6.0)
        self.assertEqual(label[3], 1)                      # crossing the crease costs 7 units: bone 1 arrives first


if __name__ == '__main__':
    unittest.main()
