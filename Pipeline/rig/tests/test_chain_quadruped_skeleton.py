"""chain_quadruped_skeleton.solve on a synthetic quadruped with six straight back appendages (a voxel surface of capsules)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chain_quadruped_skeleton as cq  # noqa: E402

VOXEL = 0.03
LEAN = np.array([0.15, 0.25, 1.0]) / np.linalg.norm([0.15, 0.25, 1.0])
CHAINS = [(-0.35, 1.0), (0.1, 0.85), (0.55, 0.7)]          # base y, length (m), front pair first


def capsules():
    c = [((0, 0.7, 1.15), (0, -0.5, 1.25), 0.28), ((0, -0.5, 1.25), (0, -1.15, 0.95), 0.16)]
    for s in (1, -1):
        x = 0.3 * s
        c += [((x, -0.45, 1.0), (x, -0.4, 0.5), 0.09), ((x, -0.4, 0.5), (x, -0.5, 0.1), 0.08),
              ((x, -0.5, 0.05), (x, -0.65, 0.05), 0.06),
              ((x, 0.6, 1.0), (x, 0.75, 0.55), 0.10), ((x, 0.75, 0.55), (x, 0.6, 0.1), 0.08),
              ((x, 0.6, 0.05), (x, 0.45, 0.05), 0.06)]
        for y, length in CHAINS:
            base = np.array([0.12 * s, y, 1.4])
            c.append((tuple(base), tuple(base + LEAN * [s, 1, 1] * length), 0.06))
    return c


def voxel_mesh(extra=()):
    xs = np.arange(-0.9, 0.9, VOXEL) + VOXEL / 2
    ys = np.arange(-1.5, 1.6, VOXEL) + VOXEL / 2
    zs = np.arange(0.0, 2.6, VOXEL) + VOXEL / 2
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)
    inside = np.zeros(len(P), bool)
    for a, b, r in [*capsules(), *extra]:
        inside |= cq.seg_dist(P, np.array(a, float), np.array(b, float)) < r
    F = np.pad(inside.reshape(X.shape), 1)
    quads = []
    corners = {0: [(0, 0), (1, 0), (1, 1), (0, 1)]}
    for axis in range(3):
        for sign in (1, -1):
            face = F & ~np.roll(F, -sign, axis)
            ijk = np.argwhere(face)
            others = [a for a in range(3) if a != axis]
            quad = []
            for du, dv in corners[0]:
                corner = ijk.copy()
                corner[:, axis] += 1 if sign > 0 else 0
                corner[:, others[0]] += du
                corner[:, others[1]] += dv
                quad.append(corner)
            quads.append(np.stack(quad if (axis == 1) != (sign > 0) else quad[::-1], 1))    # all faces point out
    Q = np.concatenate(quads)                                    # (faces, 4, 3) corner grid indices
    flat, inverse = np.unique(Q.reshape(-1, 3), axis=0, return_inverse=True)
    Q = inverse.reshape(-1, 4)
    V = (flat - 1) * VOXEL + np.array([xs[0], ys[0], zs[0]]) - VOXEL / 2
    T = np.vstack([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    return V, T


class ChainQuadruped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.V, cls.T = voxel_mesh()
        cls.skeleton, cls.weights, cls.label = cq.solve(cls.V, cls.T)
        cls.bones = {b['name']: b for b in cls.skeleton['bones']}

    def test_bone_inventory(self):
        self.assertEqual(self.skeleton['bone_count'], 86)
        self.assertEqual(len(self.skeleton['deform_bones']), 77)
        for row in ('01', '02', '03'):
            for side in 'lr':
                for k in range(1, 9):
                    self.assertIn(f'chain_{row}_{side}_{k:02d}', self.bones)
                self.assertFalse(self.bones[f'chain_{row}_{side}_tip']['deform'])
        for name in ('scapula_l', 'toe_front_r', 'thigh_l', 'toe_back_r', 'jaw', 'mouth_socket', 'position_marker'):
            self.assertIn(name, self.bones)

    def test_parents_come_first(self):
        seen = set()
        for bone in self.skeleton['bones']:
            self.assertTrue(bone['parent'] is None or bone['parent'] in seen, bone['name'])
            seen.add(bone['name'])

    def test_chain_joints_follow_the_axis(self):
        for row, (y, length) in zip(('01', '02', '03'), CHAINS):
            for side, s in (('l', 1), ('r', -1)):
                base = np.array([0.12 * s, y, 1.4])
                tip = base + LEAN * [s, 1, 1] * length
                for k in range(1, 9):
                    bone = self.bones[f'chain_{row}_{side}_{k:02d}']
                    for end in ('head', 'tail'):
                        off = cq.seg_dist(np.array([bone[end]]), base - LEAN * [s, 1, 1] * 0.3, tip + LEAN * [s, 1, 1] * 0.1)[0]
                        self.assertLess(off, 0.04, f'{row}{side} bone {k} {end}')
                top = np.array(self.bones[f'chain_{row}_{side}_08']['tail'])
                self.assertLess(np.linalg.norm(top - tip), 0.10)
                self.assertGreater(self.skeleton['chains'][f'chain_{row}_{side}']['length_m'], 0.7 * length)

    def test_weights(self):
        rows, cols, vals = self.weights
        n = len(self.V)
        total = np.bincount(rows, vals, n)
        np.testing.assert_allclose(total, 1.0, atol=1e-5)
        self.assertLessEqual(np.bincount(rows, minlength=n).max(), 8)
        names = self.skeleton['deform_bones']
        tip = int(np.argmax(self.V[:, 2]))
        own = {names[c] for c in cols[rows == tip]}
        self.assertEqual(own, {'chain_01_l_08'} if self.V[tip, 0] > 0 else {'chain_01_r_08'})

    def test_feet_follow_their_own_leg(self):
        names = self.skeleton['deform_bones']
        ground = np.flatnonzero(self.V[:, 2] < 0.02)
        for i in ground:
            name = names[self.label[i]]
            end = 'front' if self.V[i, 1] < 0 else 'back'
            side = 'l' if self.V[i, 0] > 0 else 'r'
            self.assertIn(name, (f'toe_{end}_{side}', f'{"hand" if end == "front" else "foot"}_{side}'))

    def test_limb_columns(self):
        for side, s in (('l', 1), ('r', -1)):
            for name in ('forearm', 'wrist', 'hand', 'shin', 'hock', 'foot'):
                bone = self.bones[f'{name}_{side}']
                self.assertLess(abs(bone['head'][0] - 0.3 * s), 0.05, name)
            self.assertLess(self.bones[f'toe_front_{side}']['tail'][1], self.bones[f'toe_front_{side}']['head'][1])
        for leg in self.skeleton['legs'].values():
            self.assertTrue(0.05 < leg['radius_m'] < 0.2, leg)
            self.assertGreater(leg['top_z'], 0.8)

    def test_plan_joint_override(self):
        skeleton, _, _ = cq.solve(self.V, self.T, plan={'joints': {'jaw': {'head': [0, -0.9, 1.0]}}})
        jaw = next(b for b in skeleton['bones'] if b['name'] == 'jaw')
        self.assertEqual(jaw['head'], [0.0, -0.9, 1.0])
        self.assertEqual(skeleton['plan_joints'], ['jaw'])

    def test_a_chain_lower_than_the_hump_is_found(self):
        # a hump as high as the tips of the last pair: no horizontal cut separates the six chains (chain quadruped low)
        V, T = voxel_mesh([((0, -0.75, 1.3), (0, -0.75, 1.95), 0.2)])
        tips = [1.4 + LEAN[2] * length for _, length in CHAINS]
        self.assertLess(tips[2] - 0.12 * V[:, 2].max(), V[np.abs(V[:, 1] + 0.75) < 0.1, 2].max())
        skeleton, _, _ = cq.solve(V, T, chains=7)               # the hump itself is the seventh tall piece here
        chains = skeleton['chains']
        self.assertGreaterEqual(sum(0.6 < c['length_m'] < 0.8 for c in chains.values()), 2, chains)

    def test_folds_are_removed_and_the_rest_of_the_weights_stays(self):
        # a strip bent by two bones with a hard border and one sliver across it folds; the far ends must not change
        V = np.array([[x * 0.02, y * 0.1, 0.0] for x in range(56) for y in range(3)])
        T = np.array([t for x in range(55) for y in range(2) for a in [3 * x + y] for t in ((a, a + 3, a + 1), (a + 1, a + 3, a + 4))])
        bones = {'a': [np.zeros(3), np.array([0.5, 0, 0]), None, True], 'b': [np.array([0.5, 0.1, 0]), np.array([1.1, 0, 0]), 'a', True]}
        W = np.zeros((len(V), 2))
        W[:, 1] = V[:, 0] > 0.5
        W[:, 0] = 1 - W[:, 1]
        A = cq.graph(len(V), T).astype(float)
        A = cq.diags(1 / np.asarray(A.sum(1)).ravel()) @ A
        out, before, after = cq.relax_folds(V, T, A, W, bones, ['a', 'b'], {'fold': {'b': ('Z', 45)}}, lambda w: w / w.sum(1, keepdims=True))
        self.assertGreater(before, 0)
        self.assertEqual(after, 0)
        np.testing.assert_allclose(out.sum(1), 1)
        np.testing.assert_array_equal(out[V[:, 0] < 0.05], W[V[:, 0] < 0.05])

    def test_the_blend_is_as_wide_on_small_triangles_as_on_large_ones(self):
        def width(step):                                        # distance over which the weight goes from 10 % to 90 %
            nx, ny = round(1.0 / step) + 1, round(0.2 / step) + 1
            V = np.array([[x * step, y * step, 0.0] for x in range(nx) for y in range(ny)])
            T = np.array([t for x in range(nx - 1) for y in range(ny - 1) for a in [ny * x + y]
                          for t in ((a, a + ny, a + 1), (a + 1, a + ny, a + ny + 1))])
            W = np.zeros((len(V), 2))
            W[:, 1] = V[:, 0] > 0.5
            W[:, 0] = 1 - W[:, 1]
            out = cq.blend_labels(V, T, W, 0.2)
            np.testing.assert_allclose(out.sum(1), 1)
            self.assertGreaterEqual(out.min(), 0)
            return float(np.diff(np.interp([0.1, 0.9], out[::ny, 1], V[::ny, 0]))[0])
        fine, coarse = width(0.01), width(0.04)
        self.assertGreater(fine, 0.1)
        self.assertLess(abs(fine - coarse), 0.15 * fine)

    def test_the_upper_limb_bones_take_the_skin_of_their_own_column(self):
        names = self.skeleton['deform_bones']
        for bone, below in (('upperarm', 'forearm'), ('thigh', 'shin')):
            for side, s in (('l', 1), ('r', -1)):
                a, b = (np.array(self.bones[f'{n}_{side}']['head']) for n in (bone, below))
                u = (self.V - a) @ (b - a) / ((b - a) @ (b - a))
                free = np.flatnonzero((self.V[:, 0] * s > 0.2) & (u > 0.6) & (u < 0.85)
                                      & (np.linalg.norm(self.V - a - u[:, None] * (b - a), axis=1) < 0.15))
                self.assertGreater(len(free), 5)
                own = np.mean([names[self.label[i]] == f'{bone}_{side}' for i in free])
                self.assertGreater(own, 0.9, f'{bone}_{side}')

    def test_ribs_follow_the_trunk_and_no_limb(self):
        ribs = (np.abs(self.V[:, 1]) < 0.25) & (np.abs(self.V[:, 0]) < 0.31) & (self.V[:, 2] > 0.85) & (self.V[:, 2] < 1.3)
        claw = (self.V[:, 2] < 0.05) & (self.V[:, 1] < 0)
        skeleton, (rows, cols, vals), _ = cq.solve(self.V, self.T, rigid=ribs | claw)
        names = np.array(skeleton['deform_bones'])
        W = np.zeros((len(self.V), len(names)))
        W[rows, cols] = vals
        np.testing.assert_allclose(W.sum(1), 1, atol=1e-5)
        trunk = np.isin(names, ['pelvis', 'spine_01', 'spine_02', 'chest'])
        self.assertLess(W[ribs][:, ~trunk].sum(1).max(), 1e-6, set(names[W[ribs].argmax(1)]))
        self.assertEqual(skeleton['rigid']['on_a_wrong_bone'], 0)
        self.assertEqual(sorted(skeleton['rib_vertices']), np.flatnonzero(ribs).tolist())
        self.assertGreater(W[claw][:, np.isin(names, ['hand_l', 'hand_r', 'toe_front_l', 'toe_front_r'])].sum(1).min(), 0.5)
        ring = ribs & (np.abs(self.V[:, 1] - self.V[ribs, 1].min()) < 1e-9)    # one ring of the cage moves as one
        self.assertLess(np.ptp(W[ring], axis=0).max(), 1e-6)

    def test_wrong_chain_count_is_refused(self):
        with self.assertRaises(cq.Unfit):
            cq.solve(self.V, self.T, chains=7)


if __name__ == '__main__':
    unittest.main()
