"""Bijective UV regression cases; no Blender or restricted triangulator required."""
import importlib.util
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'Tools/uv-relax-lib'))   # NumPy 2.3.5 (numba refuses 2.4) and libigl 2.6.3; before numpy
os.environ.setdefault('NUMBA_CACHE_DIR', str(ROOT / '_tmp/numba-cache'))

import numpy as np

from Pipeline.uv.uv_bijective_relax import count_self_overlaps, measure, relax


def rectangular_faces(nx, ny):
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.extend(((a, a + 1, a + nx + 1),
                          (a, a + nx + 1, a + nx)))
    return np.asarray(faces, dtype=np.int32)


def flat_grid(nx=7, ny=5):
    x, y = np.meshgrid(np.linspace(0, 2, nx), np.linspace(0, 1, ny))
    return np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size))), rectangular_faces(nx, ny)


def cut_cylinder(nx=17, ny=4):
    angle, height = np.meshgrid(np.linspace(0, 2 * np.pi, nx), np.linspace(0, 2, ny))
    vertices = np.column_stack((np.cos(angle).ravel(), np.sin(angle).ravel(), height.ravel()))
    return vertices, rectangular_faces(nx, ny)


def cone(n=24):
    angle = np.arange(n) * 2 * np.pi / n
    vertices = np.vstack(([0., 0., 1.], np.column_stack((np.cos(angle), np.sin(angle), np.zeros(n)))))
    faces = np.asarray([(0, i + 1, (i + 1) % n + 1) for i in range(n)], dtype=np.int32)
    return vertices, faces


def disc_with_spike(n=32, steps=40):
    """Disk plus tapered curved strip lifted above it; xy is locally valid but overlaps.

    This models the supplied failure mode: plain SLIM receives an already
    overlapping, flip-free map. It does not claim SLIM always overlaps when
    initialized on a convex circle.
    """
    angle = (np.arange(n) - .5) * 2 * np.pi / n
    vertices = [[0., 0., 0.]] + np.column_stack((np.cos(angle), np.sin(angle), np.zeros(n))).tolist()
    faces = [[0, i + 1, (i + 1) % n + 1] for i in range(n)]
    previous = [1, 2]
    width, x0 = np.sin(np.pi / n), np.cos(np.pi / n)
    length, bend = 6., 5.8
    for j in range(1, steps + 1):
        t = j / steps
        a = bend * t
        center = np.array([x0 + length / bend * np.sin(a), length / bend * (1 - np.cos(a)), .15 * t])
        side = np.array([-np.sin(a), np.cos(a), 0.])
        half_width = width * (1 - .85 * t)
        q = len(vertices)
        vertices.extend((center - half_width * side, center + half_width * side))
        faces.extend(((previous[0], q, q + 1), (previous[0], q + 1, previous[1])))
        previous = [q, q + 1]
    return np.asarray(vertices, dtype=float), np.asarray(faces, dtype=np.int32)


class ExactOverlapTests(unittest.TestCase):
    def check_pair(self, first, second, expected):
        uv = np.asarray(first + second, dtype=float)
        faces = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.int32)
        self.assertEqual(count_self_overlaps(uv, faces), expected)

    def test_disjoint(self):
        self.check_pair([[0, 0], [1, 0], [0, 1]], [[2, 0], [3, 0], [2, 1]], 0)

    def test_containment(self):
        self.check_pair([[0, 0], [4, 0], [0, 4]], [[.2, .2], [.4, .2], [.2, .4]], 1)

    def test_crossing_without_contained_vertex(self):
        self.check_pair([[-2, -1], [2, -1], [0, 2]], [[-2, 1], [0, -2], [2, 1]], 1)

    def test_coincident_triangles(self):
        self.check_pair([[0, 0], [1, 0], [0, 1]], [[0, 0], [1, 0], [0, 1]], 1)

    def test_shared_edge_is_not_overlap(self):
        uv = np.array([[0., 0.], [1., 0.], [0., 1.], [1., 1.]])
        faces = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.int32)
        self.assertEqual(count_self_overlaps(uv, faces), 0)

    def test_shared_vertex_is_not_overlap(self):
        self.check_pair([[0, 0], [1, 0], [0, 1]], [[1, 0], [2, 0], [2, 1]], 0)

    def test_adjacent_faces_must_not_be_skipped(self):
        uv = np.array([[0., 0.], [1., 0.], [0., 1.], [.2, .2]])
        faces = np.array([[0, 1, 2], [0, 1, 3]], dtype=np.int32)
        self.assertEqual(count_self_overlaps(uv, faces), 1)

    def test_counts_pairs_not_faces(self):
        uv = np.tile(np.array([[0., 0.], [1., 0.], [0., 1.]]), (3, 1))
        self.assertEqual(count_self_overlaps(uv, np.arange(9, dtype=np.int32).reshape(-1, 3)), 3)


class RelaxTests(unittest.TestCase):
    def assert_clean(self, vertices, faces, uv, report):
        self.assertEqual(uv.shape, (len(vertices), 2))
        self.assertTrue(np.isfinite(uv).all())
        checked = measure(vertices, faces, uv)
        for key in ('flips', 'zero_area', 'overlap_pairs'):
            self.assertEqual(checked[key], 0, (key, checked))
            self.assertEqual(report[key], checked[key])
        for key in ('p50', 'p90', 'p95', 'p99'):
            self.assertAlmostEqual(report['sigma_ratio'][key], checked['sigma_ratio'][key])
        self.assertGreaterEqual(report['seconds'], 0.)

    def test_flat_grid_isometric(self):
        vertices, faces = flat_grid()
        uv, report = relax(vertices, faces, iterations=100)
        self.assert_clean(vertices, faces, uv, report)
        self.assertAlmostEqual(report['sigma_ratio']['p99'], 1., delta=1e-5)

    def test_cut_cylinder_isometric(self):
        vertices, faces = cut_cylinder()
        uv, report = relax(vertices, faces, iterations=150)
        self.assert_clean(vertices, faces, uv, report)
        self.assertLessEqual(report['sigma_ratio']['p99'], 1.02)

    def test_cone(self):
        vertices, faces = cone()
        uv, report = relax(vertices, faces, iterations=100)
        self.assert_clean(vertices, faces, uv, report)
        self.assertLessEqual(report['sigma_ratio']['p95'], 2.)

    def test_overlapping_plain_slim_disc_spike(self):
        import igl

        vertices, faces = disc_with_spike()
        overlapping_start = vertices[:, :2].copy()
        data = igl.slim_precompute(vertices, faces, overlapping_start,
                                   igl.MappingEnergyType.SYMMETRIC_DIRICHLET,
                                   np.empty(0, dtype=np.int32), np.empty((0, 2)), 0.)
        plain = igl.slim_solve(data, 30)
        plain_report = measure(vertices, faces, plain)
        self.assertEqual(plain_report['flips'], 0)
        self.assertGreater(plain_report['overlap_pairs'], 0, 'Fixture must reproduce plain SLIM overlap')
        self.assertLessEqual(plain_report['sigma_ratio']['p95'], 2.)
        original = plain.copy()
        uv, report = relax(vertices, faces, uv0=plain, iterations=200)
        np.testing.assert_array_equal(plain, original)
        self.assert_clean(vertices, faces, uv, report)
        self.assertLessEqual(report['sigma_ratio']['p95'], 2.)

    def test_area_weighted_distortion(self):
        vertices = np.array([[0., 0., 0.], [10., 0., 0.], [0., 10., 0.],
                             [20., 0., 0.], [20.1, 0., 0.], [20., .1, 0.]])
        faces = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.int32)
        uv = vertices[:, :2].copy()
        uv[4, 0] = 21.
        report = measure(vertices, faces, uv)
        self.assertAlmostEqual(report['sigma_ratio']['p99'], 1., delta=1e-10)


if __name__ == '__main__':
    unittest.main()
