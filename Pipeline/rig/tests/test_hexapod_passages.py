"""hexapod_passages on the synthetic tick of test_hexapod_clips: the actor gains and loses its speed at the declared rate, a
tripod always carries the walk, the ends are the poses and the speeds of the loops, the sac stays behind when the body goes
and swings on when it stops, and the judge refuses a passage that breaks the movement."""
import copy
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import hexapod_clips as hc  # noqa: E402
import hexapod_passages as hp  # noqa: E402
from test_hexapod_clips import BONES, tick  # noqa: E402

LOOPS, MADE = ['idle', 'walk', 'run'], ['walk_start', 'run_start', 'walk_stop_2', 'run_stop', 'walk_to_run_3', 'run_to_walk']


class Passages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = hc.Skeleton(copy.deepcopy(BONES), tick())
        cls.records, cls.arrays = hc.author(cls.s, only=LOOPS + MADE)
        cls.by = {r['name']: r for r in cls.records}
        cls.raw = {p[1]: p[0](cls.s, *p[1:]) for p in hp.PASSAGES if p[1] in MADE}

    def test_the_set_has_every_passage_of_the_blueprint(self):
        names = [p[1] for p in hp.PASSAGES]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), {'walk_start', 'run_start', *(b + k for b in ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk') for k in ('', '_2', '_3', '_4'))})

    def test_the_travel_is_that_of_a_constant_acceleration(self):
        for name, c in self.raw.items():
            told = c.facts['passage']
            v0, v1, rate = told['from_cm_s'], told['to_cm_s'], told['acceleration_cm_s2'] * np.sign(told['to_cm_s'] - told['from_cm_s'])
            v = np.diff(c.travel) * hc.FPS
            self.assertAlmostEqual(v[0], v0 + rate / hc.FPS / 2, places=5, msg=name)
            self.assertAlmostEqual(v[-1], v1, places=5, msg=name)
            np.testing.assert_allclose(np.diff(v[:int(told['settled_frame'])]) * hc.FPS, rate, atol=1e-5, err_msg=name)

    def test_the_ends_are_the_loops(self):
        for name in MADE:
            joins = self.by[name]['measured']['joins']
            self.assertEqual(set(joins), {'start', 'end'}, name)
            for end, got in joins.items():
                self.assertLess(got['gap_m'], 0.002, (name, end))
                self.assertLess(got['excess_m_s'], 0.6, (name, end, got))

    def test_a_tripod_carries_the_walk_and_a_stop_ends_on_six(self):
        for name in ('walk_start', 'walk_stop_2'):
            self.assertGreaterEqual(sum(v.astype(int) for v in self.raw[name].planted.values()).min(), 3, name)
        for name in ('walk_stop_2', 'run_stop'):
            self.assertTrue(all(v[-7:].all() for v in self.raw[name].planted.values()), name)

    def test_claws_that_stand_do_not_slide(self):
        for name in MADE:
            self.assertLess(self.by[name]['measured']['worst_slip_cm_per_frame'], 0.15, name)

    def test_the_sac_is_late(self):
        lag = lambda c: c.bag[:, 0] - c.bag[0, 0]                  # about x: positive throws its top forward (-Y)
        go, halt = self.raw['run_start'], self.raw['run_stop']
        self.assertLess(lag(go)[2:9].min(), -1.0)
        self.assertGreater(lag(halt)[2:9].max(), 1.0)

    def test_an_impossible_push_is_refused(self):
        with self.assertRaises(ValueError):
            hp.passage(self.s, 'leap', hp.loop(self.s, 'idle'), hp.loop(self.s, 'run'), 40.0, range(14, 20))

    def test_the_judge_refuses_a_cut(self):
        r = self.by['walk_stop_2']
        c, m = self.raw['walk_stop_2'], copy.deepcopy(r['measured'])
        self.assertFalse([x for x in hc.judge(c, m, r['solve']) if 'speed' in x or 'misses' in x])
        m['joins']['end'].update(gap_m=0.01, excess_m_s=1.4)
        bad = hc.judge(c, m, r['solve'])
        self.assertEqual(sum('misses' in x or 'changes the speed' in x for x in bad), 2, bad)

    def test_every_clip_is_in_a_change_or_a_blend(self):
        made = {n for a, b, _ in hc.BLENDS for n in (a, b)}
        self.assertLessEqual({'walk_backward', 'turn_left', 'walk_turn_right', 'run_turn_left', 'swim_idle', 'swim_forward', 'swim_turn_left'}, made)


if __name__ == '__main__':
    unittest.main()
