"""dome_quadruped_skeleton and its ROM poses on a small synthetic body: a dome with one sealed and one open pit, a belly, four
legs with two toes each, a head plate and a side plate, in one voxel surface with the part map the low carries."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import dome_quadruped_skeleton as dome  # noqa: E402
import rom_contract  # noqa: E402
from chain_quadruped_skeleton import seg_dist  # noqa: E402
from dome_quadruped_rig_stage import poses  # noqa: E402

STEP = 0.04
OPEN = np.array([0.5, 0.2, 1.48])
SEALED = {'centre': [0, 0.45, 1.78], 'normal': [0, 0.3, 0.95], 'up': [0, -0.95, 0.3], 'radius': [0.2] * 24}


def body():
    """(V, T, part, names) of the voxel surface; a face belongs to the shape that holds its voxel."""
    shapes = [('dome', (0, 0.1, 1.25), (0, 0.3, 1.25), 0.55), ('belly', (0, -0.35, 0.85), (0, 0.7, 0.85), 0.36), ('plate_head', (0, -0.62, 1.0), (0, -1.05, 0.7), 0.2),
              ('plate_left', (0.62, -0.1, 1.0), (0.62, 0.5, 1.0), 0.1)]
    for s, name in ((1, 'left'), (-1, 'right')):
        for end, y in (('front', -0.35), ('rear', 0.75)):
            key = f'{end}_{name}'
            shapes += [(f'leg_{key}', (0.42 * s, y, 0.8), (0.55 * s, y + 0.06, 0.5), 0.13), (f'leg_{key}', (0.55 * s, y + 0.06, 0.5), (0.5 * s, y, 0.24), 0.12),
                       (f'foot_{key}', (0.5 * s, y, 0.13), (0.5 * s, y - 0.12, 0.13), 0.13)]
            shapes += [(f'claw_{key}_{k}', ((0.5 + dx) * s, y - 0.24, 0.1), ((0.5 + 1.3 * dx) * s, y - 0.4, 0.07), 0.055) for k, dx in ((1, -0.08), (2, 0.08))]
    names = list(dict.fromkeys(n for n, *_ in shapes)) + ['pit_left']
    axes = [np.arange(a, b, STEP) + STEP / 2 for a, b in ((-0.9, 0.9), (-1.4, 1.2), (0, 2.0))]
    P = np.stack(np.meshgrid(*axes, indexing='ij'), -1)
    d = np.stack([seg_dist(P.reshape(-1, 3), np.array(a, float), np.array(b, float)) - r for _, a, b, r in shapes])
    best = np.array([names.index(n) for n, *_ in shapes])[d.argmin(0)].reshape(P.shape[:3])
    F = np.pad((d.min(0) < 0).reshape(P.shape[:3]), 1)
    best = np.pad(best, 1)
    quads, own = [], []
    for axis in range(3):
        for sign in (1, -1):
            at = np.argwhere(F & ~np.roll(F, -sign, axis))
            u, v = [a for a in range(3) if a != axis]
            quad = np.repeat(at[:, None], 4, 1)
            quad[:, :, axis] += sign > 0
            quad[:, [1, 2], u] += 1
            quad[:, [2, 3], v] += 1
            quads.append(quad if (axis == 1) != (sign > 0) else quad[:, ::-1])
            own.append(best[tuple(at.T)])
    Q, own = np.concatenate(quads), np.concatenate(own)
    grid, Q = np.unique(Q.reshape(-1, 3), axis=0, return_inverse=True)
    Q = Q.reshape(-1, 4)
    V = (grid - 1) * STEP + [a[0] - STEP / 2 for a in axes]
    T = np.vstack([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    part = np.r_[own, own]
    part[(part == names.index('dome')) & (np.linalg.norm(V[T].mean(1) - OPEN, axis=1) < 0.2)] = names.index('pit_left')
    return V, T, part, names


class DomeQuadruped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.V, cls.T, cls.part, cls.names = body()
        cls.bones, cls.info, cls.of, like, joints, pits = dome.measure(cls.V, cls.T, cls.part, cls.names, [SEALED])
        cls.deform, cls.W, _ = dome.weights(cls.V, cls.T, cls.part, cls.names, cls.bones, cls.info, cls.of, like, joints, pits, 8)
        cls.by = {b['name']: b for b in cls.bones}

    def share(self, bone, *parts):
        return self.W[self.of(*parts), self.deform.index(bone)]

    def test_bones(self):
        self.assertEqual((self.info['open_pits'], self.info['sealed_pits']), (1, 1))
        for name in ('pelvis', 'chest', 'head', 'dome_02', 'belly', 'pit_01', 'pit_left', 'toe_front_2_l', 'toe_rear_1_r', 'mount_socket'):
            self.assertIn(name, self.by)
        self.assertEqual(self.by['socket_left']['parent'], self.by['pit_left']['parent'])          # the mouth stays when the floor heaves
        self.assertFalse(self.by['socket_left']['deform'])
        listed = set()
        for b in self.bones:                                        # a parent comes before its children
            self.assertTrue(b['parent'] is None or b['parent'] in listed, b['name'])
            listed.add(b['name'])

    def test_legs_stand_under_the_body(self):
        for key, leg in self.info['legs'].items():
            z = [p[2] for p in leg['joints']]
            self.assertEqual(z, sorted(z, reverse=True), key)
            self.assertEqual(leg['toes'], 2)

    def test_pits_point_out(self):
        for name, centre in (('pit_01', SEALED['centre']), ('pit_left', OPEN)):
            p = self.info['pits'][name]
            self.assertLess(np.linalg.norm(np.array(p['centre']) - centre), 0.16, name)
            self.assertGreater(np.dot(p['normal'], np.array(p['centre']) - [0, 0.2, 1.2]), 0, name)

    def test_weights(self):
        np.testing.assert_allclose(self.W.sum(1), 1, atol=1e-9)
        self.assertLessEqual((self.W > 0).sum(1).max(), 8)
        self.assertEqual(self.share('head', 'plate_head').min(), 1.0)                       # a plate does not bend
        self.assertEqual(self.share('spine_01', 'plate_left').min(), 1.0)
        self.assertEqual(self.share('toe_front_1_l', 'claw_front_left_1').min(), 1.0)
        self.assertGreater(self.share('pit_01', 'dome').max(), 0.9)                         # a membrane swells in its middle
        for bone in self.deform:
            self.assertGreater(self.W[:, self.deform.index(bone)].max(), 0.3, bone)

    def test_poses(self):
        found = poses(self.by, self.info)
        self.assertEqual(tuple(found), rom_contract.POSE_SETS['dome_quadruped'])
        for pose, turns in found.items():
            self.assertLessEqual(set(turns), set(self.by), pose)


if __name__ == '__main__':
    unittest.main()
