import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mh_hand_math as hm  # noqa: E402


class RotationCase(unittest.TestCase):
    def test_rmin_takes_a_onto_b_and_is_a_rotation(self):
        rng = np.random.default_rng(0)
        for _ in range(20):
            a, b = rng.normal(size=3), rng.normal(size=3)
            R = hm.rmin(a, b)
            np.testing.assert_allclose(R @ (a / np.linalg.norm(a)), b / np.linalg.norm(b), atol=1e-9)
            np.testing.assert_allclose(R.T @ R, np.eye(3), atol=1e-9)
            self.assertAlmostEqual(np.linalg.det(R), 1.0, places=9)
        np.testing.assert_allclose(hm.rmin([1, 0, 0], [2, 0, 0]), np.eye(3))
        R = hm.rmin([0, 0, 1], [0, 0, -1])                      # opposite: a half turn, still a rotation
        np.testing.assert_allclose(R @ [0, 0, 1], [0, 0, -1], atol=1e-9)
        self.assertAlmostEqual(np.linalg.det(R), 1.0, places=9)

    def test_similarity_recovers_scale_rotation_translation(self):
        rng = np.random.default_rng(1)
        src = rng.normal(size=(50, 3))
        R = hm.rmin([1, 0, 0], [0.3, 0.9, 0.1])
        dst = 1.0228 * src @ R.T + [0.1, -0.2, 0.9]
        s, Rf, t = hm.similarity(src, dst)
        self.assertAlmostEqual(s, 1.0228, places=9)
        np.testing.assert_allclose(Rf, R, atol=1e-9)
        np.testing.assert_allclose(t, [0.1, -0.2, 0.9], atol=1e-9)


class StretchCase(unittest.TestCase):
    def test_stretch_scales_only_past_the_joint_and_moves_the_joint(self):
        f = hm.stretch(c=[0, 0, 0], a=[0, 1, 0], s=1.5, j=[0, 0.02, 0])
        np.testing.assert_allclose(f(np.array([0.0, 0.04, 0.005])), [0, 0.02 + 0.06, 0.005])      # past: scaled along the axis
        np.testing.assert_allclose(f(np.array([0.0, -0.01, 0.005])), [0, 0.01, 0.005])           # behind: translated only
        np.testing.assert_allclose(f(np.array([0.0, 0.0, 0.0])), [0, 0.02, 0])                    # the joint lands on j


# weighted left-hand groups of the wanderer MetaHuman donor (MH_Base.blend, 2026-10-13), one per helper kind
DONOR_GROUPS = ['hand_l', 'wrist_inner_l', 'wrist_outer_l', 'index_metacarpal_l', 'index_metacarpal_slide_l', 'index_01_l', 'index_01_bulge_l',
                'index_01_mcp_l', 'index_01_palmMid_l', 'index_01_palm_l', 'index_01_side_inn_l', 'index_01_side_out_l', 'index_02_l',
                'index_02_dip_l', 'index_02_in_l', 'index_02_pip_l', 'index_02_side_inn_l', 'index_02_side_out_l', 'index_03_l', 'index_03_bulge_l',
                'index_03_in_l', 'thumb_01_l', 'thumb_01_side_inn_l', 'thumb_01_side_out_l', 'thumb_02_mcp_l', 'thumb_03_pip_l',
                'thumb_03_side_inn_l', 'thumb_03_side_out_l', 'pinky_02_side_out_l', 'ring_metacarpal_slide_l']


class OwnsCase(unittest.TestCase):
    def test_every_finger_helper_maps_to_exactly_one_stem(self):
        stems = [f'{f}_0{i}' for f in ('thumb', 'index', 'middle', 'ring', 'pinky') for i in (1, 2, 3)]
        stems += [f'{f}_metacarpal' for f in ('index', 'middle', 'ring', 'pinky')]
        owners = {g: [st for st in stems if hm.owns(st, 'l', g)] for g in DONOR_GROUPS}
        self.assertEqual(sorted(g for g, o in owners.items() if not o), ['hand_l', 'wrist_inner_l', 'wrist_outer_l'])
        self.assertTrue(all(len(o) <= 1 for o in owners.values()), owners)
        self.assertEqual(owners['index_01_side_out_l'], ['index_01'])
        self.assertEqual(owners['thumb_03_side_inn_l'], ['thumb_03'])
        self.assertEqual(owners['index_metacarpal_slide_l'], ['index_metacarpal'])
        self.assertFalse(hm.owns('index_01', 'r', 'index_01_side_out_l'))


class MembraneCase(unittest.TestCase):
    def path(self, n):
        return np.arange(n - 1), np.arange(1, n)

    def test_all_weighted_with_tiny_stiffness_returns_the_targets(self):
        t = np.random.default_rng(2).normal(size=(6, 3))
        ia, ib = self.path(6)
        x = hm.membrane(t, np.ones(6), ia, ib, 1e-9, np.zeros((6, 3)))
        np.testing.assert_allclose(x, t, atol=1e-6)

    def test_free_vertices_take_the_harmonic_fill(self):
        t = np.zeros((5, 3)); t[0] = [0, 0, 1]; t[4] = [0, 0, 5]
        w = np.array([1.0, 0, 0, 0, 1.0]) * 1e6                # ends pinned, the middle free
        ia, ib = self.path(5)
        x = hm.membrane(t, w, ia, ib, 1.0, np.zeros((5, 3)))
        np.testing.assert_allclose(x[:, 2], [1, 2, 3, 4, 5], atol=1e-4)   # linear between the pins: no fold

    def test_an_edge_to_outside_the_region_holds_zero(self):
        t = np.array([[0, 0, 1.0]])
        x = hm.membrane(t, np.array([1.0]), np.array([0]), np.array([-1]), 1.0, np.zeros((1, 3)))
        np.testing.assert_allclose(x, [[0, 0, 0.5]], atol=1e-9)           # w(x - 1) + lam x = 0


if __name__ == '__main__':
    unittest.main()
