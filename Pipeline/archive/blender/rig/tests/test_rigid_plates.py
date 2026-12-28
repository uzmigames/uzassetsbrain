"""rigid_plates.joint_caps: a hard plate whose weight is split over a joint is bound to the joint's parent bone and
skins as one solid; soft regions, one-bone plates and mixed regions are left alone. Pure numpy, no Blender."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rigid_plates import joint_caps  # noqa: E402

NAMES = ['spine_05', 'clavicle_l', 'upperarm_l']
PARENTS = {'spine_05': 'spine_04', 'spine_04': None, 'clavicle_l': 'spine_05', 'upperarm_l': 'clavicle_l'}
STEEL, CLOTH = 5, 3


def grid(n, x0, z0, size=0.1):
    """n x n vertices of a flat plate in XZ, two triangles per cell, vertex ids from 0."""
    xs = np.linspace(x0, x0 + size, n)
    zs = np.linspace(z0, z0 + size, n)
    V = np.array([[x, 0.0, z] for z in zs for x in xs])
    faces = []
    for r in range(n - 1):
        for c in range(n - 1):
            a = r * n + c
            faces += [np.array([a, a + 1, a + n + 1]), np.array([a, a + n + 1, a + n])]
    return V, faces


def shoulder_gradient(V, x_joint=0.15, width=0.1):
    """Bone-heat-like weights across the shoulder: clavicle on the inner side, upper arm on the outer side."""
    t = np.clip((V[:, 0] - (x_joint - width / 2)) / width, 0, 1)
    W = np.zeros((len(V), len(NAMES)))
    W[:, 1], W[:, 2] = 1 - t, t
    return W


def rot_y(deg):
    a = np.radians(deg)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def skin(V, W, pivot, R):
    """Linear blend skinning: spine and clavicle stay, the upper arm turns by R about the shoulder pivot."""
    moved = (V - pivot) @ R.T + pivot
    return W[:, :2].sum(1, keepdims=True) * V + W[:, 2:3] * moved


def pairwise(P):
    return np.linalg.norm(P[:, None] - P[None], axis=2)


class JointCaps(unittest.TestCase):
    def setUp(self):
        self.V, self.faces = grid(6, 0.10, 0.70)
        self.W = shoulder_gradient(self.V)
        self.region = np.zeros(len(self.faces), int)

    def test_hard_plate_over_the_shoulder_binds_to_the_clavicle(self):
        material = np.full(len(self.faces), STEEL)
        W, caps = joint_caps(self.W, NAMES, PARENTS, self.region, material, self.faces, [STEEL, 6])
        self.assertEqual(len(caps), 1)
        self.assertEqual(caps[0]['bone'], 'clavicle_l')
        self.assertEqual(caps[0]['joint'], ['clavicle_l', 'upperarm_l'])
        np.testing.assert_array_equal(W[:, 1], 1.0)
        np.testing.assert_array_equal(W.sum(1), 1.0)

    def test_bound_plate_keeps_its_shape_when_the_arm_goes_up(self):
        material = np.full(len(self.faces), STEEL)
        W, _ = joint_caps(self.W, NAMES, PARENTS, self.region, material, self.faces, [STEEL])
        pivot, R = np.array([0.15, 0.0, 0.75]), rot_y(-140)          # arms_up: the upper arm turns about 140 degrees
        rest = pairwise(self.V)
        before = np.abs(pairwise(skin(self.V, self.W, pivot, R)) - rest).max()
        after = np.abs(pairwise(skin(self.V, W, pivot, R)) - rest).max()
        self.assertGreater(before, 0.02)                              # the split weights fold the plate (> 2 cm)
        self.assertLess(after, 1e-9)                                  # bound: a rigid solid

    def test_soft_region_with_the_same_split_is_left_alone(self):
        material = np.full(len(self.faces), CLOTH)
        W, caps = joint_caps(self.W, NAMES, PARENTS, self.region, material, self.faces, [STEEL])
        self.assertEqual(caps, [])
        np.testing.assert_array_equal(W, self.W)

    def test_plate_mostly_on_one_bone_is_left_alone(self):
        W0 = np.zeros_like(self.W)
        W0[:, 2], W0[:, 1] = 0.8, 0.2                                 # an arm guard: below the 0.3 share on the parent
        material = np.full(len(self.faces), STEEL)
        W, caps = joint_caps(W0, NAMES, PARENTS, self.region, material, self.faces, [STEEL])
        self.assertEqual(caps, [])
        np.testing.assert_array_equal(W, W0)

    def test_region_with_soft_faces_is_not_a_plate(self):
        material = np.full(len(self.faces), STEEL)
        material[: len(self.faces) // 4] = CLOTH                     # a tabard with gold trim is cloth, not a plate
        W, caps = joint_caps(self.W, NAMES, PARENTS, self.region, material, self.faces, [STEEL])
        self.assertEqual(caps, [])

    def test_only_the_cap_region_changes(self):
        V2, faces2 = grid(4, 0.40, 0.70)                              # a second, soft region beside it
        faces = self.faces + [f + len(self.V) for f in faces2]
        W0 = np.vstack([self.W, shoulder_gradient(V2, x_joint=0.45)])
        region = np.array([0] * len(self.faces) + [1] * len(faces2))
        material = np.array([STEEL] * len(self.faces) + [CLOTH] * len(faces2))
        W, caps = joint_caps(W0, NAMES, PARENTS, region, material, faces, [STEEL])
        self.assertEqual([c['region'] for c in caps], [0])
        np.testing.assert_array_equal(W[len(self.V):], W0[len(self.V):])

    def test_cloth_welded_to_the_rim_blends_back_over_the_band(self):
        V2, faces2 = grid(6, 0.20, 0.70)                              # cloth welded to the plate's outer edge
        V2 = V2[[i for i in range(len(V2)) if i % 6]]                 # drop its first column: the plate's edge
        index = {}
        for i in range(36):
            index[i] = 6 * (i // 6) + 5 if i % 6 == 0 else len(self.V) + [j for j in range(36) if j % 6].index(i)
        faces = self.faces + [np.array([index[int(v)] for v in f]) for f in faces2]
        V = np.vstack([self.V, V2])
        W0 = shoulder_gradient(V)
        region = np.array([0] * len(self.faces) + [1] * len(faces2))
        material = np.array([STEEL] * len(self.faces) + [CLOTH] * len(faces2))
        W, caps = joint_caps(W0, NAMES, PARENTS, region, material, faces, [STEEL], V, band=0.2)
        width = caps[0]['band_m']
        self.assertAlmostEqual(width, 0.2 * np.linalg.norm([0.1, 0.0, 0.1]), places=4)
        cloth = np.arange(len(self.V), len(V))
        dist = V[cloth, 0] - 0.20                                     # along the edges straight out from the rim
        np.testing.assert_allclose(W[cloth].sum(1), 1.0)
        inside = cloth[dist < width - 1e-9]
        outside = cloth[dist > width + 1e-9]
        self.assertTrue(len(inside) and len(outside))
        self.assertTrue(np.all(W[inside, 1] > W0[inside, 1]))         # pulled toward the plate's clavicle
        np.testing.assert_array_equal(W[outside], W0[outside])        # beyond the band: untouched

    def test_parent_found_through_unweighted_bones(self):
        names = ['clavicle_l', 'upperarm_l']
        parents = {'upperarm_l': 'shoulder_helper', 'shoulder_helper': 'clavicle_l', 'clavicle_l': None}
        material = np.full(len(self.faces), STEEL)
        W, caps = joint_caps(self.W[:, 1:], names, parents, self.region, material, self.faces, [STEEL])
        self.assertEqual(caps[0]['bone'], 'clavicle_l')
        np.testing.assert_array_equal(W[:, 0], 1.0)


if __name__ == '__main__':
    unittest.main()
