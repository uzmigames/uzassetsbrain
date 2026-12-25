"""winged_biped_passages on the skeleton measured on the winged biped (fixtures/winged_biped_report.json): on the ground of
the game no foot slides or sinks, where a passage meets a loop pose and speed are the loop's, no leg flips or bends the other
way, a passage in the air is no wilder than the loops it joins, and the Animation Blueprint finds everything it reads."""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / 'engine'), str(HERE)]
import animbp_graph  # noqa: E402
import motion_continuity as mc  # noqa: E402
import winged_biped_clips as wc  # noqa: E402
import winged_biped_passages as wb  # noqa: E402
import winged_biped_pose as wp  # noqa: E402
from test_winged_biped import skeleton  # noqa: E402

SPEED = {'idle': 0.0, 'walk': 1.3, 'run': 4.4}


class Passages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = skeleton()
        records, cls.arrays = wb.author(cls.s)
        cls.records = {r['name']: r for r in records}
        cls.ground = {n: r for n, r in cls.records.items() if r['travel_cm']}
        cls.loops = {}
        for name, (make, _) in wb.MADE.items():                     # solved here, not by the module that is tested
            c = make(cls.s)
            cls.loops[name] = c, cls.points(*wc.evaluate(c)[:2])

    @classmethod
    def points(cls, G, H):
        return np.concatenate([H, H + wp.mul(G, cls.s.tails - cls.s.heads)], 1)

    def world(self, name):
        """The points of a passage where the game has them: every bone's head, then every bone's tail."""
        q, shift = self.arrays[name + '__turn'], self.arrays[name + '__shift']
        w, x, y, z = np.moveaxis(q, -1, 0)
        D = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                      np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                      np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)
        P = self.points(*wb.assembled(self.s, D, shift))
        way = self.records[name]['travel_cm']
        return P if way is None else P - np.array([0, 1, 0]) * (np.array(way) / 100)[:, None, None]

    def ball(self, P, q):
        return P[:, len(self.s.order) + self.s.at['foot_' + q]]

    def test_the_set_is_whole_and_nothing_is_refused(self):
        many = lambda base: [base, *(f'{base}_{k}' for k in (2, 3, 4))]
        self.assertEqual(set(self.records), {'walk_start', 'run_start', 'glide_stop', *sum(map(many, ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk',
                                                                                                    'fly_start', 'fly_stop', 'glide_start')), [])})
        self.assertEqual({n: r['failures'] for n, r in self.records.items() if r['failures']}, {})
        self.assertEqual([wb.name_of(p) for p in wb.PASSAGES], list(self.records))

    def test_the_actor_gains_its_speed_at_the_rate_of_the_manifest(self):
        for n, r in self.ground.items():
            v = np.diff(r['travel_cm']) * wc.FPS / 100
            v0, v1 = (SPEED[r['joins'][e][0]] for e in ('start', 'end'))
            push, settled = r['passage']['acceleration_cm_s2'] / 100, r['passage']['settled_frame']
            self.assertAlmostEqual(v[0], v0 + np.sign(v1 - v0) * push / wc.FPS / 2, delta=0.004, msg=n)
            self.assertAlmostEqual(v[-1], v1, delta=0.004, msg=n)
            np.testing.assert_allclose(np.diff(v[:int(settled)]) * wc.FPS, np.sign(v1 - v0) * push, atol=0.2, err_msg=n)
            self.assertLessEqual(settled, r['frames'], n)

    def test_no_foot_slides_on_the_ground_or_sinks_into_it(self):
        for n in self.ground:
            P, stood = self.world(n), 0
            for q in 'lr':
                ball = self.ball(P, q)
                on = ball[:, 2] < self.s.ball[q][2] + 1e-4           # the way the engine sees it: on the ground or not
                self.assertLess(mc.slip(ball, on), 0.05, (n, q))     # cm in a frame
                self.assertGreater(ball[:, 2].min(), self.s.ball[q][2] - 1e-3, (n, q))
                stood += on.sum()
            self.assertGreater(stood, 0.6 * len(P), n)

    def test_a_walk_always_has_a_foot_down_and_a_stop_ends_on_both(self):
        for n in self.ground:
            on = np.array([self.ball(self.world(n), q)[:, 2] < self.s.ball[q][2] + 1e-4 for q in 'lr'])
            if 'run' not in n:
                self.assertTrue(on.any(0).all(), n)
            if '_stop' in n:
                self.assertTrue(on[:, -10:].all(), n)

    def test_pose_and_speed_are_those_of_the_loop_at_both_ends(self):
        for n, r in self.records.items():
            mine = self.world(n) if not r['travel_cm'] else self.world(n) + np.array([0, 1, 0]) * (np.array(r['travel_cm']) / 100)[:, None, None]
            for end, (other, frame) in r['joins'].items():
                gap, excess, joint = mc.join(mine, end, self.loops[other][1], frame)
                self.assertLess(gap, 1e-3, (n, end))
                self.assertLess(excess, 0.15, (n, end, joint))

    def test_no_knee_and_no_hock_bends_the_other_way(self):
        s, folds = self.s, {}
        for q in 'lr':
            J = np.array([s.head[b + '_' + q] for b in ('thigh', 'shin', 'hock', 'foot')])
            at = np.degrees(np.unwrap(np.arctan2(*np.diff(J, axis=0)[:, 1:].T)))
            folds[q] = abs(at[1] - at[0]), abs(at[2] - at[1])        # degrees each has to turn from rest to be straight
        bend = lambda name, b, q: np.degrees(-2 * np.arctan2(self.arrays[name + '__turn'][:, s.at[b + '_' + q], 1], self.arrays[name + '__turn'][:, s.at[b + '_' + q], 0]))
        for n in self.ground:
            for q in 'lr':
                self.assertLess(bend(n, 'shin', q).max(), folds[q][0] - 5, (n, q))
                self.assertGreater(bend(n, 'hock', q).min(), 5 - folds[q][1], (n, q))

    def test_the_middle_has_no_jump(self):
        s, legs = self.s, [i for i, b in enumerate(self.s.order) if b.startswith(('thigh', 'shin', 'hock', 'foot', 'pelvis', 'spine', 'chest', 'neck', 'head'))]
        change = lambda P: np.linalg.norm(np.diff(P, 2, axis=0), axis=2).max()
        for n, r in self.records.items():
            P = self.world(n)
            loops = [self.loops[r['joins'][e][0]][1] for e in ('start', 'end')]
            if r['travel_cm']:
                self.assertLess(change(P[:, legs]), 0.20, n)
            else:
                self.assertLess(change(P), 1.35 * max(map(change, loops)), n)
                self.assertLess(np.linalg.norm(np.diff(P, axis=0), axis=2).max(), 1.2 * max(np.linalg.norm(np.diff(L, axis=0), axis=2).max() for L in loops), n)

    def test_the_weight_moves_before_the_first_foot(self):
        for n, least in (('walk_start', 0.01), ('run_start', 0.03)):
            P = self.world(n)
            lift = min(int(np.argmax(self.ball(P, q)[:, 2] > self.s.ball[q][2] + 1e-3)) for q in 'lr')
            self.assertGreaterEqual(lift, 5, n)
            pelvis = P[:, self.s.at['pelvis'], 2]
            self.assertLess(pelvis[lift], pelvis[0] - least, n)      # it has gathered over the legs that will push

    def test_the_body_rears_to_stop_in_the_air(self):
        pitch = lambda P: P[:, self.s.at['chest'], 2] - P[:, self.s.at['pelvis'], 2]
        for k in range(4):
            P = self.world('fly_stop' + wb.ps.suffix(k))
            self.assertGreater(pitch(P).max(), pitch(self.loops['hover'][1]).max() + 0.01, k)

    def test_the_animation_blueprint_leaves_the_loops_through_them(self):
        loops = [{'name': n, 'fps': 30, 'frames': c.frames, 'speed_cm_s': c.speed, 'turn_rate_deg_s': 0.0, 'joins': None} for n, (c, _) in self.loops.items()]
        clips = {'clips': loops + list(self.records.values())}
        known = animbp_graph.Clips({c['name']: '/Game/X/' + c['name'] for c in clips['clips']}, {c['name']: c['frames'] / 30 for c in clips['clips']}, clips)
        self.assertTrue(known.gaited() and known.sweeps())
        states = animbp_graph.Machine(known, {'walk': '/Game/X/W', 'run': '/Game/X/R'}).text()[1]
        self.assertLessEqual({'WalkStart', 'RunStop4', 'WalkToRun3', 'FlyStart2', 'FlyStop4', 'GlideStart', 'GlideStop'}, set(states))

    def test_an_impossible_push_and_a_broken_passage_are_refused(self):
        with self.assertRaises(ValueError):
            wb.passage(self.s, 'leap', 'idle', 'run', 40.0, range(12, 16))
        c = wb.stop(self.s, 'walk', 1)
        self.assertEqual(wb.judge(c, wb.measure(c)), [])
        G, H, miss = c.posed
        H = H.copy()
        H[-1] += [0, 0, 0.05]
        c.posed = G, H, miss
        self.assertTrue(any('misses idle' in b for b in wb.judge(c, wb.measure(c))))


if __name__ == '__main__':
    unittest.main()
