"""chain_quadruped_passages on the synthetic quadruped: the actor gains and loses its speed at the declared rate, the
weight moves before the first paw, the paws keep to their beat, and the judge refuses a passage that breaks the movement."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import chain_quadruped_clips as cl  # noqa: E402
import chain_quadruped_passages as ps  # noqa: E402
import chain_quadruped_skeleton as cq  # noqa: E402
from test_chain_quadruped_skeleton import voxel_mesh  # noqa: E402

FEET = [('front', 'l'), ('front', 'r'), ('back', 'l'), ('back', 'r')]


class Passages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        V, T = voxel_mesh()
        sk, _, _ = cq.solve(V, T)
        cls.s = cl.Skeleton({b['name']: b for b in sk['bones']})
        cls.start, cls.stop = ps.start(cls.s, 'walk'), ps.stop(cls.s, 'walk', 0)
        cls.faster, cls.slower = ps.change(cls.s, 'walk', 'run', 0), ps.change(cls.s, 'run', 'walk', 2)
        cls.heads = {c.name: cl.evaluate(c)[2] for c in (cls.start, cls.stop, cls.faster, cls.slower)}

    def test_the_travel_is_that_of_a_constant_acceleration(self):
        for c, v0, v1 in ((self.start, 0, 130), (self.stop, 130, 0), (self.faster, 130, 400), (self.slower, 400, 130)):
            v = np.diff(c.travel) * cl.FPS
            rate = c.facts['passage']['acceleration_cm_s2']
            settled = c.facts['passage']['settled_frame']
            self.assertAlmostEqual(v[0], v0 + np.sign(v1 - v0) * rate / cl.FPS / 2, places=6)
            self.assertAlmostEqual(v[-1], v1, places=6)
            np.testing.assert_allclose(np.diff(v[:int(settled)]) * cl.FPS, np.sign(v1 - v0) * rate, atol=1e-6)
            self.assertLess(settled, c.frames)

    def test_the_weight_moves_before_the_first_paw(self):
        lift = min(int(np.flatnonzero(~self.start.planted[k])[0]) for k in FEET)
        self.assertGreaterEqual(lift, 4)
        pelvis = self.heads['walk_start'][:, self.s.index['pelvis']]
        self.assertLess(pelvis[lift, 2], pelvis[0, 2] - 0.002)      # it has sunk over the legs that will push

    def test_a_walk_keeps_two_paws_on_the_ground_and_a_stop_ends_on_four(self):
        for c in (self.start, self.stop):
            self.assertGreaterEqual(sum(c.planted[k].astype(int) for k in FEET).min(), 2, c.name)
        self.assertTrue(all(self.stop.planted[k][-8:].all() for k in FEET))

    def test_no_contact_and_no_swing_is_a_stutter(self):
        for c in (self.start, self.stop, self.faster, self.slower):
            for k in FEET:
                on = c.planted[k].astype(int)
                turns = np.flatnonzero(np.diff(on))
                self.assertTrue(len(turns) < 2 or np.diff(turns).min() >= 3, (c.name, k, turns))

    def test_the_place_in_the_loop_changes_the_clip(self):
        second = ps.stop(self.s, 'walk', 1)
        self.assertEqual((self.stop.joins['start'], second.joins['start']), (('walk', 1), ('walk', 8)))
        self.assertEqual(second.name, 'walk_stop_2')

    def test_an_impossible_push_is_refused(self):
        g = ps.gaits(self.s)
        with self.assertRaises(ValueError):
            ps.passage(self.s, 'leap', g['idle'], g['run'], 60.0, range(18, 24))

    def test_the_judge_refuses_a_cut(self):
        c = ps.stop(self.s, 'walk', 0)
        c.add('chest', x=np.where(np.arange(c.frames + 1) > c.frames - 4, 8.0, 0.0))   # far from any footfall
        D, G, H, _ = cl.evaluate(c)
        self.assertTrue(any('jolts' in f for f in cl.judge(c, cl.measure(c, D, G, H))))


if __name__ == '__main__':
    unittest.main()
