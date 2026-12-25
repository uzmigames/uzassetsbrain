import unittest

import numpy as np

from Pipeline.rig.rom_skin_metrics import edge_metrics, normal_metrics


def rotation_x(degrees):
    a = np.radians(degrees)
    m = np.eye(4)
    m[1:3, 1:3] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
    return m


class SkinMetricTests(unittest.TestCase):
    def setUp(self):
        self.rest = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
        self.tri = np.array([[0, 1, 2]])

    def measure(self, posed, weights=None, matrices=None):
        return normal_metrics(self.rest, posed, self.tri,
            np.ones((3, 1)) if weights is None else weights,
            np.array([np.eye(4)]) if matrices is None else matrices)

    def test_large_rigid_rotation_is_not_inversion(self):
        matrix = rotation_x(170)
        posed = self.rest @ matrix[:3, :3].T
        self.assertFalse(self.measure(posed, matrices=np.array([matrix]))['failed'][0])

    def test_true_flip_is_detected(self):
        posed = self.rest.copy()
        posed[2, 1] = -1
        self.assertTrue(self.measure(posed)['flipped'][0])

    def test_blended_rotation_is_not_false_inversion(self):
        matrices = np.array([rotation_x(150), rotation_x(170)])
        weights = np.tile([0.4, 0.6], (3, 1))
        linear = np.einsum('vb,bij->vij', weights, matrices[:, :3, :3])
        posed = np.einsum('vij,vj->vi', linear, self.rest)
        self.assertFalse(self.measure(posed, weights, matrices)['failed'][0])

    def test_blend_never_excuses_actual_flip(self):
        matrices = np.array([rotation_x(10), rotation_x(30)])
        weights = np.tile([0.4, 0.6], (3, 1))
        posed = self.rest.copy()
        posed[2, 1] = -1
        self.assertTrue(self.measure(posed, weights, matrices)['flipped'][0])

    def test_first_vertex_dominant_reference_would_falsely_invert(self):
        matrices = np.array([np.eye(4), rotation_x(170)])
        weights = np.array([[1., 0], [0., 1.], [0., 1.]])
        linear = np.einsum('vb,bij->vij', weights, matrices[:, :3, :3])
        posed = np.einsum('vij,vj->vi', linear, self.rest)
        normal = np.cross(posed[1] - posed[0], posed[2] - posed[0])
        self.assertLess(normal[2] / np.linalg.norm(normal), -0.5)
        self.assertFalse(self.measure(posed, weights, matrices)['failed'][0])

    def test_reflection_fails_even_if_geometry_is_unchanged(self):
        matrix = np.diag([-1., 1., 1., 1.])
        self.assertTrue(self.measure(self.rest, matrices=np.array([matrix]))['invalid_skin'][0])

    def test_collapsed_triangle_fails(self):
        posed = self.rest.copy()
        posed[2] = [0.5, 0, 0]
        result = self.measure(posed)
        self.assertTrue(result['degenerate'][0])
        self.assertTrue(result['failed'][0])

    def test_singular_blend_fails(self):
        matrices = np.array([np.eye(4), rotation_x(180)])
        result = self.measure(self.rest, np.tile([0.5, 0.5], (3, 1)), matrices)
        self.assertTrue(result['invalid_skin'][0])
        self.assertTrue(result['failed'][0])

    def test_nonuniform_scale_uses_inverse_transpose(self):
        self.rest[2] = [0, 1, 1]
        matrix = rotation_x(150) @ np.diag([2., 0.5, 3., 1.])
        posed = self.rest @ matrix[:3, :3].T
        result = self.measure(posed, matrices=np.array([matrix]))
        self.assertFalse(result['failed'][0])
        self.assertAlmostEqual(result['cosine'][0], 1.0)

    def test_rigid_edges_exclude_blend_strip_but_keep_raw_stretch(self):
        rest = np.array([[0., 0, 0], [1., 0, 0], [2., 0, 0]])
        posed = rest.copy()
        posed[2, 0] = 3
        weights = np.array([[1., 0], [1., 0], [0.5, 0.5]])
        result = edge_metrics(rest, posed, np.array([[0, 1], [1, 2]]), weights, np.array([True, True]))
        self.assertEqual(result['edges_over_25pct'], 0)
        self.assertEqual(result['raw_all_bone_edges_over_25pct'], 0.5)
        self.assertEqual(result['joint_strip_edges_over_25pct'], 1)
        self.assertEqual(result['rigid_edge_count'], 1)

    def test_cross_bone_edge_is_not_rigid(self):
        result = edge_metrics(self.rest, self.rest, np.array([[0, 1]]),
                              np.array([[1., 0], [0, 1.], [0, 1.]]), np.array([True]))
        self.assertEqual(result['rigid_edge_count'], 0)
        self.assertEqual(result['joint_strip_edge_count'], 1)


if __name__ == '__main__':
    unittest.main()
