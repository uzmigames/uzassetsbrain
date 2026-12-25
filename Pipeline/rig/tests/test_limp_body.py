"""limp_body: a dead animal is heavy bones, not rubber; fall_quality tells the two apart."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import chain_quadruped_clips as cl  # noqa: E402
import chain_quadruped_skeleton as cq  # noqa: E402
import fall_quality  # noqa: E402
import limp_body  # noqa: E402
from test_chain_quadruped_skeleton import voxel_mesh  # noqa: E402

FRAMES = 60


class LimpBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        V, T = voxel_mesh()
        sk, (rows, cols, vals), _ = cq.solve(V, T)
        s = cls.s = cl.Skeleton({b['name']: b for b in sk['bones']}, (V, T, rows, cols, vals, sk['deform_bones']))
        c = cl.Clip('fall', FRAMES, False, s)
        cl.lay(c, cl.idle_start(s))
        cl.keep_feet(c)
        _, cls.G, cls.H, _ = cl.evaluate(c)
        tone = np.zeros((FRAMES + 1, len(limp_body.Body(s, cl.TRUNK).bones)))
        cls.turns, cls.pelvis, cls.body, cls.facts = limp_body.fall(s, cl.TRUNK, cls.G, cls.H, 2, tone, kick=((0.8, 0, 0), (0, 1.0, 0)))

    def test_a_dead_body_falls_once_and_lies(self):
        m = fall_quality.measure(self.body, self.turns, self.pelvis, 2, FRAMES, self.facts['impact'])
        self.assertEqual(fall_quality.judge(m), [])
        self.assertLess(self.pelvis[-1, 2], 0.6 * self.pelvis[0, 2])
        self.assertLess(self.facts['speed_at_end_m_s'], 0.10)

    def test_the_joints_keep_their_limits(self):
        b = self.body
        rel = limp_body.log_map(np.swapaxes(self.turns[2:, b.up], -1, -2) @ self.turns[2:, b.joints])
        room = np.radians(4)                                       # and the room the authored pose already took
        low, high = np.minimum(b.low, rel[0]) - room, np.maximum(b.high, rel[0]) + room
        self.assertTrue(((rel > low) & (rel < high)).all())

    def test_the_hock_folds_with_the_knee(self):
        b = self.body
        self.assertEqual(len(b.ties), 2)
        rel = np.degrees(limp_body.log_map(np.swapaxes(self.turns[2:, b.up], -1, -2) @ self.turns[2:, b.joints]))[..., 0]
        both = np.abs(rel[:, b.ties].sum(2))
        self.assertLess(both.max(), max(limp_body.TENDON, both[0].max()) + 4)

    def test_the_masses_are_those_of_the_mesh(self):
        b = self.body
        volume, _, _ = limp_body.solid(self.s.mesh, b.carrier[self.s.mesh['owner']], len(b.bones), self.s.height)
        heavy = volume > 0.05 * volume.sum()
        self.assertTrue(heavy.any())
        np.testing.assert_allclose(b.mass[heavy], limp_body.DENSITY * volume[heavy], rtol=1e-6)

    def test_a_filled_ball_has_the_volume_of_a_ball_and_a_sheet_has_none(self):
        n, m = 48, 24
        u, v = np.meshgrid(np.arange(n) * 2 * np.pi / n, np.pi * (np.arange(m) + 0.5) / m, indexing='ij')
        V = np.stack([np.cos(u) * np.sin(v), np.sin(u) * np.sin(v), np.cos(v)], -1).reshape(-1, 3)
        at = lambda i, j: (i % n) * m + j
        T = [t for i in range(n) for j in range(m - 1) for t in ((at(i, j), at(i, j + 1), at(i + 1, j + 1)), (at(i, j), at(i + 1, j + 1), at(i + 1, j)))]
        for pole, j, way in ((len(V), 0, 1), (len(V) + 1, m - 1, -1)):
            T += [(pole, at(i, j), at(i + 1, j))[::way] for i in range(n)]
        V = np.vstack([V, [[0, 0, 1], [0, 0, -1]]])
        T, h = np.array(T), 0.05
        self.assertAlmostEqual(len(limp_body.filled(V, T, h)) * h ** 3, 4 / 3 * np.pi, delta=0.08)
        sheet = np.array([[x, y, 3.0] for x in np.linspace(-1, 1, 9) for y in np.linspace(-1, 1, 9)])
        tiles = np.array([t for i in range(8) for j in range(8) for t in ((9 * i + j, 9 * i + j + 1, 9 * i + j + 10), (9 * i + j, 9 * i + j + 10, 9 * i + j + 9))])
        both = limp_body.filled(np.vstack([V, sheet]), np.vstack([T, tiles + len(V)]), h)
        self.assertAlmostEqual(len(both) * h ** 3, 4 / 3 * np.pi, delta=0.08)

    def test_the_measure_sees_rubber(self):
        turns = self.turns.copy()                                  # the same fall with a trunk that swings after the impact
        at = self.facts['impact']
        swing = np.radians(40) * np.sin(np.arange(FRAMES + 1 - at) * 0.9)
        chest = self.body.names.index('chest')
        turns[at:, chest] = turns[at:, chest] @ limp_body.exp_map(np.stack([swing, 0 * swing, 0 * swing], 1))
        m = fall_quality.measure(self.body, turns, self.pelvis, 2, FRAMES, at)
        self.assertTrue(any(k.startswith('trunk_bend_deg') for k in fall_quality.judge(m)))
        sound = fall_quality.measure(self.body, self.turns, self.pelvis, 2, FRAMES, at)
        self.assertGreater(m['reversals'], sound['reversals'])
        self.assertGreater(m['energy_rise'], fall_quality.LIMITS['energy_rise'])


if __name__ == '__main__':
    unittest.main()
