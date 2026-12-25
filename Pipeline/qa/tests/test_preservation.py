import copy
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preservation_core import (aabb_candidates, array_hash, boundary_feature, faces_in_boxes, intersection_audit,
                               layer_feature, nearest_surface, topology,
                               triangle_intersection)


def cylinder(cap=False):
    vertices = [(math.cos(a), math.sin(a), z) for z in (0, 2)
                for a in np.linspace(0, 2*math.pi, 16, endpoint=False)]
    triangles = []
    for i in range(16):
        j = (i+1) % 16
        triangles.extend([(i, j, j+16), (i, j+16, i+16)])
    if cap:
        vertices.append((0, 0, 2))
        triangles.extend((i+16, (i+1) % 16+16, 32) for i in range(16))
    return np.array(vertices, dtype=float), np.array(triangles)


def sheets():
    v = np.array([(x, y, z) for z in (0, 1) for x, y in ((0, 0), (2, 0), (2, 2), (0, 2))], float)
    t = np.array([(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)])
    return v, t


class BoundaryOffsetTests(unittest.TestCase):
    def test_mean_offset_is_the_rim_width_whatever_the_region_size(self):
        from preservation_render import boundary_offset
        for size in (20, 80):
            high = np.zeros((200, 200), bool)
            high[50:50 + size, 50:50 + size] = True
            low = np.zeros_like(high)
            low[50:50 + size, 52:52 + size] = True                  # the same shape shifted 2 px
            result = boundary_offset(high, low, 1.5)
            self.assertAlmostEqual(result['mean_offset_mm'], 2 * 2 * size / (4 * size - 4) * 1.5, places=6)
        self.assertEqual(boundary_offset(high, high, 1.5)['mean_offset_mm'], 0.0)


class DeclaredBoxTests(unittest.TestCase):
    def test_faces_in_boxes_by_centroid_in_metres(self):
        v = np.array([(0, 0, 0), (10, 0, 0), (0, 10, 0), (1000, 0, 0), (1010, 0, 0), (1000, 10, 0)], float)   # mm
        t = np.array([(0, 1, 2), (3, 4, 5)])
        inside = faces_in_boxes(v, t, [0, 1], [[[-0.1, -0.1, -0.1], [0.1, 0.1, 0.1]]])
        self.assertEqual(inside.tolist(), [True, False])
        self.assertEqual(faces_in_boxes(v, t, [], [[[-1, -1, -1], [1, 1, 1]]]).tolist(), [])
        self.assertEqual(faces_in_boxes(v, t, [0, 1], []).tolist(), [False, False])


class OpeningTests(unittest.TestCase):
    def setUp(self):
        self.v, self.t = cylinder()
        self.high = topology(self.v, self.t, 1e-12)
        self.feature = dict(center_mm=[0, 0, 2], center_tolerance_mm=.1,
                            size_ratio_range=[.95, 1.05])

    def test_open_cylinder_preserved(self):
        self.assertEqual(boundary_feature(self.feature, self.high, self.high)['status'], 'pass')

    def test_cap_fails_named_opening_even_other_loop_remains(self):
        v, t = cylinder(cap=True)
        low = topology(v, t, 1e-12)
        self.assertEqual(len(low['boundary_loops']), 1)
        self.assertEqual(boundary_feature(self.feature, self.high, low)['status'], 'fail')

    def test_small_hole_does_not_replace_opening(self):
        v = self.v.copy()
        v[:, :2] *= .1
        self.assertEqual(boundary_feature(self.feature, self.high, topology(v, self.t, 1e-12))['status'], 'fail')

    def test_missing_high_label_is_spec_error(self):
        f = dict(self.feature, center_mm=[0, 0, 10])
        self.assertEqual(boundary_feature(f, self.high, self.high)['status'], 'spec_error')


class LayersTests(unittest.TestCase):
    def setUp(self):
        self.v, self.t = sheets()
        self.feature = dict(seeds_mm=[[1, 1, 0], [1, 1, 1]], seed_tolerance_mm=.1)

    def test_two_shells_pass(self):
        self.assertEqual(layer_feature(self.feature, self.v, self.t)['status'], 'pass')

    def test_bridge_fails(self):
        t = np.vstack((self.t, [0, 1, 4], [1, 5, 4]))
        r = layer_feature(self.feature, self.v, t)
        self.assertEqual(r['status'], 'fail')
        self.assertIn('new bridge', r['reason'])

    def test_point_bridge_fails(self):
        t = np.vstack((self.t, [0, 4, 7]))
        self.assertEqual(layer_feature(self.feature, self.v, t)['status'], 'fail')

    def test_deleted_layer_fails_presence(self):
        self.assertEqual(layer_feature(self.feature, self.v, self.t[:2])['reason'], 'missing layer seed')

    def test_regional_sheets_may_join_outside_region(self):
        t = np.vstack((self.t, [0, 4, 7]))
        f = dict(self.feature, region_mm=[[.2, -.1, -.1], [2.1, 2.1, 1.1]])
        self.assertEqual(layer_feature(f, self.v, t)['status'], 'pass')

    def test_nearest_interior_not_nearest_vertex(self):
        p, i, d = nearest_surface(self.v, self.t, [1, 1, .05])
        self.assertAlmostEqual(d, .05)
        np.testing.assert_allclose(p, [1, 1, 0])


class TopologyTests(unittest.TestCase):
    def test_face_reversal_detected(self):
        v, t = sheets()
        t[0] = t[0, ::-1]
        self.assertEqual(topology(v, t, 1e-12)['inconsistent_winding_edges'], 1)

    def test_zero_area_detected(self):
        v, t = sheets()
        t = np.vstack((t, [0, 1, 1]))
        self.assertEqual(topology(v, t, 1e-12)['zero_area_faces'], 1)

    def test_non_manifold_edge_detected(self):
        v, t = sheets()
        t = np.vstack((t, [0, 2, 4]))
        self.assertGreater(topology(v, t, 1e-12)['non_manifold_edges'], 0)

    def test_bow_tie_vertex_detected(self):
        v, t = sheets()
        t = np.array([[0, 1, 2], [0, 4, 7]])
        self.assertEqual(topology(v, t, 1e-12)['multi_fan_vertices'], 1)

    def test_input_buffers_unchanged(self):
        v, t = sheets()
        vh, th = array_hash(v, '<f8'), array_hash(t, '<i4')
        topology(v, t, 1e-12)
        layer_feature(dict(seeds_mm=[[1, 1, 0], [1, 1, 1]], seed_tolerance_mm=.1), v, t)
        self.assertEqual(vh, array_hash(v, '<f8'))
        self.assertEqual(th, array_hash(t, '<i4'))


class IntersectionTests(unittest.TestCase):
    def setUp(self):
        self.a = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0]], float)

    def test_noncoplanar_crossing(self):
        b = [[.5, .5, -1], [.5, .5, 1], [1.5, .5, 0]]
        self.assertEqual(triangle_intersection(self.a, b)['kind'], 'crossing')

    def test_disjoint(self):
        self.assertIsNone(triangle_intersection(self.a, self.a+[0, 0, 1]))

    def test_coplanar_overlap(self):
        self.assertEqual(triangle_intersection(self.a, self.a+[.2, .2, 0])['kind'], 'coplanar_overlap')

    def test_legal_shared_edge(self):
        b = [[0, 0, 0], [0, -2, 0], [2, 0, 0]]
        self.assertIsNone(triangle_intersection(self.a, b, self.a[:2]))

    def test_adjacent_coplanar_overlap_is_not_skipped(self):
        b = [[0, 0, 0], [2, 0, 0], [1, 1, 0]]
        self.assertEqual(triangle_intersection(self.a, b, self.a[:2])['kind'], 'coplanar_overlap')

    def test_fold_with_shared_edge_is_legal(self):
        b = [[0, 0, 0], [2, 0, 0], [0, 0, 2]]
        self.assertIsNone(triangle_intersection(self.a, b, self.a[:2]))

    def test_shared_vertex_crossing_is_not_skipped(self):
        b = [[0, 0, 0], [1, 1, -1], [1, 1, 1]]
        self.assertEqual(triangle_intersection(self.a, b, self.a[:1])['kind'], 'crossing')

    def test_adjacent_pairs_added_even_when_broad_phase_omits_them(self):
        v = np.vstack((self.a, [1, 1, 0]))
        t = np.array([[0, 1, 2], [0, 1, 3]])
        r = intersection_audit(v, t, [], 1e-6)
        self.assertEqual(r['adjacent_intersection_pairs'], 1)

    def test_touch_at_legal_shared_vertex(self):
        b = [[0, 0, 0], [-1, 0, 1], [0, -1, 1]]
        self.assertIsNone(triangle_intersection(self.a, b, self.a[:1]))

    def test_coplanar_inclusive_broad_phase(self):
        v=np.vstack((self.a,self.a+[.2,.2,0]))
        t=np.array([[0,1,2],[3,4,5]])
        r=intersection_audit(v,t,aabb_candidates(v,t,1e-6),1e-6)
        self.assertEqual(r['coplanar_pairs'],1)

    def test_broad_phase_skips_distant_faces(self):
        v=np.vstack((self.a,self.a+[0,0,10]))
        t=np.array([[0,1,2],[3,4,5]])
        self.assertEqual(list(aabb_candidates(v,t,1e-6)),[])

    def test_near_plane_shared_vertex_does_not_invent_crossing(self):
        b = np.array([[0, 0, 0], [1, 1, .005], [1, 2, .009]])
        for shift in ([0, 0, 0], [1e6, -2e6, 3e6]):
            with self.subTest(shift=shift):
                self.assertIsNone(triangle_intersection(self.a+shift, b+shift, self.a[:1]+shift, .01))

    def test_true_crossing_with_vertices_inside_physical_plane_tolerance(self):
        b = np.array([[.5, .5, -.005], [.5, .5, .005], [1.5, .5, .001]])
        for shift in ([0, 0, 0], [1e6, -2e6, 3e6]):
            with self.subTest(shift=shift):
                hit = triangle_intersection(self.a+shift, b+shift, epsilon_mm=.01)
                self.assertEqual(hit['kind'], 'crossing')
                self.assertGreater(hit['length_mm'], .01)
                self.assertTrue(np.allclose(np.array(hit['segment_mm'])[:, 2], shift[2], atol=1e-8))

    def test_nearly_parallel_real_crossing_survives(self):
        b = np.array([[.5, .5, -1e-8], [.5, 1.5, 1e-8], [1.5, .5, 1e-8]])
        self.assertEqual(triangle_intersection(self.a, b, epsilon_mm=.01)['kind'], 'crossing')

    def test_physical_near_contact_is_not_promoted_to_crossing(self):
        b = [[.5, .5, .005], [.5, .5, 1], [1.5, .5, .005]]
        self.assertEqual(triangle_intersection(self.a, b, epsilon_mm=.01)['kind'], 'unshared_contact')
        self.assertIsNone(triangle_intersection(self.a, b, epsilon_mm=.001))

    def test_physical_positive_length_threshold_unchanged(self):
        b = [[.5, .5, -1], [.5, .5, 1], [.505, .5, 0]]
        self.assertEqual(triangle_intersection(self.a, b, epsilon_mm=.01)['kind'], 'unshared_contact')
        self.assertEqual(triangle_intersection(self.a, b, epsilon_mm=.001)['kind'], 'crossing')

    def test_shared_vertex_real_crossing_at_canonical_tolerance(self):
        b = [[0, 0, 0], [1, 1, -.005], [1, 1, .005]]
        self.assertEqual(triangle_intersection(self.a, b, self.a[:1], .01)['kind'], 'crossing')

    def test_shared_edge_remains_legal_at_canonical_tolerance(self):
        b = [[0, 0, 0], [2, 0, 0], [0, -2, .005]]
        self.assertIsNone(triangle_intersection(self.a, b, self.a[:2], .01))


if __name__ == '__main__':
    unittest.main()
