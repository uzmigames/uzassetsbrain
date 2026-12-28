"""dome_quadruped_clips on a synthetic body: the joints of the plan in round numbers and one closed box of skin per bone. The foot
reaches its place, a foot that carries holds still in the world, straight and in a turn, every clip meets the one it joins in
pose and speed, the pits push in step with the worm that comes out, a fall rests on the ground with its bones whole and lies
there like a corpse, and judge refuses what must not pass."""
import copy
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dome_quadruped_clips as dc  # noqa: E402
import limb_contacts  # noqa: E402
from hexapod_anim_stage import change_frames  # noqa: E402

ASKED = ['idle', 'walk', 'start', 'jump_loop', 'jump_land', 'attack_spawn', 'turn_in_place', 'death_collapse']

STANDING = {                                                         # the last frames of the third set of the dome quadruped, which the review sent back: dead, on bent legs
    'death': (0.6, (77.5, 76.7, 60.0, 56.2)), 'death_right': (0.6, (77.7, 75.9, 59.6, 55.8)), 'death_forward': (1.6, (56.3, 59.2, 74.2, 82.9)),
    'death_back': (1.7, (56.3, 59.6, 81.0, 89.2)), 'death_collapse': (0.6, (76.8, 75.1, 59.9, 58.7))}
HEIGHT = 2.55


def bones():
    out = {}

    def add(name, parent, head, tail, deform=True):
        out[name] = {'parent': parent, 'head': [float(v) for v in head], 'tail': [float(v) for v in tail], 'deform': deform}
    add('root', None, (0, 0, 0), (0, -0.25, 0), False)
    add('pelvis', 'root', (0, 1.45, 0.97), (0, 0.85, 0.97))
    add('spine_01', 'pelvis', (0, 0.85, 0.97), (0, -0.18, 0.97))
    add('chest', 'spine_01', (0, -0.18, 0.97), (0, -0.75, 0.97))
    add('neck', 'chest', (0, -0.75, 0.97), (0, -1.38, 1.14))
    add('head', 'neck', (0, -1.38, 1.14), (0, -2.08, 0.40))
    add('dome_01', 'spine_01', (0, 0.4, 0.97), (0, 0.4, 1.76))
    add('dome_02', 'dome_01', (0, 0.4, 1.76), (0, 0.4, 2.55))
    add('belly', 'spine_01', (0, 0.4, 0.97), (0, 0.4, 0.18))
    for side, d in (('l', 1), ('r', -1)):
        for stems, parent, joints in ((dc.STEMS['front'], 'chest', ((0.85, -0.65, 0.98), (1.27, -0.77, 0.63), (1.18, -0.96, 0.33), (1.19, -1.15, 0.18))),
                                      (dc.STEMS['rear'], 'pelvis', ((1.00, 1.20, 0.87), (1.42, 1.31, 0.66), (1.42, 1.28, 0.40), (1.48, 1.04, 0.16)))):
            points = [np.array(p) * [d, 1, 1] for p in joints]
            for k, stem in enumerate(stems):
                add(f'{stem}_{side}', parent if not k else f'{stems[k - 1]}_{side}', points[k], points[k + 1])
            for n, x in enumerate((-0.15, 0.0, 0.15), 1):
                foot = points[3] + [x, 0, 0]
                add(f"toe_{'front' if parent == 'chest' else 'rear'}_{n}_{side}", f'{stems[2]}_{side}', foot, foot + [x * 0.6, -0.30, -0.13])
    pits = {'pit_01': ('dome_02', (0.0, 1.1, 2.45), (0, 0.2, 1), 0.17), 'pit_02': ('dome_02', (-0.9, 0.0, 2.2), (-0.7, -0.2, 0.7), 0.25), 'pit_03': ('dome_01', (0.7, 1.7, 1.5), (0.6, 0.8, 0.2), 0.3),
            'pit_right': ('dome_01', (-1.1, 0.45, 1.5), (-1, 0.3, 0.15), 0.32), 'pit_right_top': ('dome_02', (-0.95, 0.9, 1.85), (-0.75, 0.4, 0.55), 0.30),
            'pit_front': ('dome_01', (0, -0.85, 1.65), (0, -0.85, 0.53), 0.19), 'pit_left_top': ('dome_02', (0.43, 0.03, 2.1), (0.3, -0.15, 0.94), 0.28),
            'pit_left': ('dome_01', (0.9, 0.45, 1.5), (1, 0.25, 0.12), 0.31)}
    for name, (parent, at, way, radius) in pits.items():
        add(name, parent, at, np.array(at) + 0.35 * radius * dc.unit(np.array(way, float)))
    return out


def crate(low, high):
    """A closed box with its faces out."""
    V = np.array([[x, y, z] for z in (low[2], high[2]) for y in (low[1], high[1]) for x in (low[0], high[0])], float)
    T = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]
    return V, np.array(T)


def body(rig):
    size = {'pelvis': ((-0.7, 0.9, 0.35), (0.7, 1.95, 1.0)), 'spine_01': ((-0.7, -0.2, 0.25), (0.7, 0.9, 1.0)), 'chest': ((-0.6, -0.7, 0.35), (0.6, -0.2, 1.0)),
            'neck': ((-0.3, -1.3, 0.6), (0.3, -0.75, 1.2)), 'head': ((-0.5, -2.1, 0.22), (0.5, -1.4, 1.2)), 'belly': ((-0.5, -0.1, 0.18), (0.5, 0.9, 0.24)),
            'dome_01': ((-1.0, -0.8, 1.05), (1.0, 1.8, 1.75)), 'dome_02': ((-0.8, -0.6, 1.8), (0.8, 1.5, 2.55))}
    groups = [n for n, b in rig.items() if b['deform']]
    V, T, rows, cols = [], [], [], []
    for g in groups:
        a, b = np.array(rig[g]['head']), np.array(rig[g]['tail'])
        thick = 0.02 if g.startswith(('toe', 'pit')) else 0.07
        low, high = size.get(g, (np.minimum(a, b) - thick, np.maximum(a, b) + thick))
        v, t = crate(low, high)
        v[:, 2] = np.maximum(v[:, 2], 0.0)
        at = sum(map(len, V))
        V.append(v)
        T.append(t + at)
        rows += range(at, at + len(v))
        cols += [groups.index(g)] * len(v)
    return np.vstack(V), np.vstack(T), np.array(rows), np.array(cols), np.ones(len(rows)), groups


@unittest.skipUnless(limb_contacts.LIBRARY.is_file(), 'uzasset_rig of UzToolbox is not built')
class Dome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rig = bones()
        cls.s = dc.Skeleton(cls.rig, body(cls.rig))
        cls.records, cls.arrays = dc.author(cls.s, workers=4, only=ASKED)
        cls.by = {r['name']: r for r in cls.records}

    def test_the_foot_reaches_its_place_and_the_elbow_keeps_its_side(self):
        s = self.s
        c = dc.Clip('reach', 20, False, s)
        for key in s.legs:
            c.ball[key] += np.outer(c.t, [0.05, -0.15, 0.12])
            c.pitch[key] += 15 * c.t
        c.add('pelvis', x=3 * c.t, y=2 * c.t)
        _, G, H, log = dc.evaluate(c)
        self.assertEqual(log['reach_clamped_frames'], {})
        for key, sole in dc.balls_of(s, G, H).items():
            np.testing.assert_allclose(sole, s.legs[key]['ball'] + c.ball[key], atol=1e-9)
            elbow = H[:, s.legs[key]['ids'][1]]
            self.assertTrue((elbow[:, 0] * s.legs[key]['side'] > H[:, s.legs[key]['ids'][0], 0] * s.legs[key]['side']).all())

    def test_a_leg_that_is_too_short_is_reported(self):
        c = dc.Clip('far', 4, False, self.s)
        c.ball[('front', 'l')][:, 1] -= 0.9
        self.assertIn('front_l', dc.evaluate(c)[3]['reach_clamped_frames'])

    def test_loops_close_with_the_swing_of_the_dome(self):
        for name in ('idle', 'walk', 'jump_loop'):
            c = dc.loop_of(self.s, name)
            np.testing.assert_allclose(c.swing[0], c.swing[-1], atol=1e-9)
            self.assertGreater(np.ptp(c.swing[:, :6], axis=0).max(), 0.002)
            self.assertLess(self.by[name]['measured']['closure'], 1e-4)

    def test_a_carrying_foot_holds_still_straight_and_in_a_turn(self):
        for name in ('walk', 'walk_turn_left', 'turn_left', 'walk_start'):
            self.assertLess(self.by[name]['measured']['worst_slip_cm_per_frame'], 0.3, name)
        self.assertAlmostEqual(self.by['walk']['measured']['speed_ratio'][0], 1.0, 2)
        self.assertAlmostEqual(self.by['turn_left']['measured']['turn_ratio'][0], 1.0, 2)

    def test_clips_meet_in_pose_and_speed(self):
        met = 0
        for r in self.records:
            for end, got in r['measured'].get('joins', {}).items():
                self.assertLess(got['gap_m'], 0.002, (r['name'], end))
                self.assertLess(got['excess_m_s'], 1.0, (r['name'], end))
                met += 1
        self.assertGreater(met, 7)
        self.assertTrue(change_frames(self.records))

    def test_a_passage_says_how_the_game_moves_the_actor(self):
        r = self.by['walk_start']
        self.assertEqual(r['passage']['to_cm_s'], dc.WALK)
        ramp = dc.WALK / 100 / dc.WALK_PUSH
        self.assertAlmostEqual(r['travel_cm'][-1], dc.WALK * (r['frames'] / dc.FPS - 0.5 * ramp), 1)
        self.assertEqual({m['name'] for m in r['markers']}, {f'footstep_{a}_{b}' for a, b in dc.LEGS})

    def test_the_pits_push_with_the_worm(self):
        k = np.arange(0, 130)
        push = dc.birth(k)
        self.assertLess(abs(push[:7]).max(), 0.02)                  # it bears down from 0.10 of spawn_emerge
        for share in (0.30, 0.50, 0.68):
            at = share * dc.SPAWN
            top = np.argmax(np.where(abs(k - at) < 7, push, -1))
            self.assertLess(abs(top - at), 2)
        self.assertLess(push[dc.SPAWN + 5], 0)                       # it falls back when the worm lets go
        self.assertLess(abs(push[-1]), 1e-6)
        r = self.by['attack_spawn']
        births = [m for m in r['markers'] if m['name'].startswith('spawn_')]
        self.assertEqual([m['name'] for m in births], [f'spawn_{p[4:]}' for p in dc.SPAWN_ORDER])
        self.assertLess(births[-1]['frame'] + dc.SPAWN, r['frames'])
        self.assertTrue(all(b['frame'] > a['frame'] for a, b in zip(births, births[1:])))

    def test_no_pit_leaves_its_range(self):
        for r in self.records:
            dead = r['name'] in dc.DEATHS                           # the skins of a corpse sink past the limits of life
            for kind, (low, high) in (('sealed', (-0.42, dc.SEALED[1]) if dead else dc.SEALED), ('open', (-0.25, dc.OPEN[1]) if dead else dc.OPEN)):
                got = r['measured']['pits_out'][kind]
                self.assertTrue(low - 1e-9 <= got[0] and got[1] <= high + 1e-9, (r['name'], kind, got))

    def test_a_fall_rests_on_the_ground_with_whole_bones(self):
        r, H = self.by['death_collapse'], self.arrays['death_collapse__head']
        s = self.s
        for key, leg in s.legs.items():
            a, b, w = (H[:, i] for i in leg['ids'])
            np.testing.assert_allclose(np.linalg.norm(b - a, axis=1), np.linalg.norm(leg['v'][0]), atol=1e-6)
            np.testing.assert_allclose(np.linalg.norm(w - b, axis=1), np.linalg.norm(leg['v'][1]), atol=1e-6)
        self.assertGreater(r['measured']['lowest_point_cm'], -3.0)
        spine = H[:, s.index['spine_01'], 2]
        self.assertLess(spine[-1], spine[0] - 0.08)                  # it lies
        self.assertLess(np.linalg.norm(np.diff(H[-6:], axis=0), axis=2).max() * dc.FPS, 0.12)     # and it is still

    def test_a_corpse_does_not_look_like_a_standing_animal(self):
        legs = ['_'.join(k) for k in dc.LEGS]
        for name, (roll, knees) in STANDING.items():
            was = {'roll_deg': roll, 'knees_cm': dict(zip(legs, knees)), 'soles_cm': dict.fromkeys(legs, 2.0), 'sealed_out': -0.089, 'dome_down_cm': 0.0}
            wrong = ' '.join(dc.looks_dead(name, was, HEIGHT))
            for word in ('bent legs' if name in ('death_forward', 'death_collapse') else 'on its side', 'still full', 'does not sag'):
                self.assertIn(word, wrong, name)
        good = {'roll_deg': 62.0, 'knees_cm': dict(zip(legs, (24, 190, 36, 210))), 'soles_cm': dict(zip(legs, (25, 140, 22, 160))), 'sealed_out': -0.33, 'dome_down_cm': 12.0}
        self.assertEqual(dc.looks_dead('death', good, HEIGHT), [])
        for change in ({'roll_deg': 30.0}, {'roll_deg': -62.0}, {'roll_deg': 100.0}, {'soles_cm': {**good['soles_cm'], 'rear_r': 20.0}}, {'knees_cm': {**good['knees_cm'], 'rear_l': 75.0}},
                       {'sealed_out': -0.1}, {'dome_down_cm': 3.0}):
            self.assertEqual(len(dc.looks_dead('death', {**good, **change}, HEIGHT)), 1, change)
        self.assertIn('on its side', ' '.join(dc.looks_dead('death_right', good, HEIGHT)))         # it must fall to the side of its name

    def test_the_life_goes_out_of_a_dead_body(self):
        lies = self.by['death_collapse']['measured']['lies']
        self.assertLess(lies['sealed_out'], dc.EMPTIED)
        self.assertGreater(lies['dome_down_cm'], 100 * dc.SUNK)
        self.assertNotIn('lies', self.by['idle']['measured'])
        c = dc.Clip('death_collapse', 90, False, self.s)             # and not all at once
        dc.emptied(c, 10, long=62)
        half = [int(np.argmax(c.empty[:, k] > 0.5 * c.empty[-1, k])) for k in self.s.sealed]
        self.assertGreater(max(half) - min(half), 8)
        self.assertEqual(c.empty[:11].max(), 0)

    def test_the_clip_runs_into_the_fall_without_a_step_in_speed(self):
        self.assertEqual(self.by['death_collapse']['measured']['jolts'], [])
        s, at, step = self.s, 20, 1.5
        c = dc.Clip('death', 40, False, s)
        c.move[:, 0] = step * np.maximum(c.f - at, 0) / dc.FPS       # a blow that gives the whole body its speed in one sample
        c.physics = (at, 40, {b: np.tile(np.eye(3), (41, 1, 1)) for b in s.legs[('front', 'l')]['ids']})
        before = c.move.copy()
        dc.eased(c, at)
        change = lambda x: np.abs(np.diff(x[:, 0], 2)).max() * dc.FPS
        self.assertAlmostEqual(change(before), step, 6)
        self.assertLess(change(c.move), 0.4 * step)
        np.testing.assert_allclose(c.move[[0, at - 6, at + 6, 40]], before[[0, at - 6, at + 6, 40]], atol=1e-9)
        self.assertFalse(any(on[at - 5:].any() for on in c.planted.values()))

    def test_judge_refuses_what_must_not_pass(self):
        r = self.by['walk']
        c = dc.Clip('walk', r['frames'], True, self.s, speed=dc.WALK, gait='walk', markers=r['markers'])
        log = {'reach_clamped_frames': {}, 'leg_error_mm': 0.0}
        good = {**copy.deepcopy(r['measured']), 'inside_cm': {}, 'edges_over_25pct': {'share': 0.0, 'frame': 0}}
        self.assertEqual(dc.judge(c, good, log), [])
        for change, word in (({'worst_slip_cm_per_frame': 1.0}, 'slips'), ({'worst_drag_cm': 9.0}, 'dragged'), ({'lowest_point_cm': -6.0}, 'sinks'),
                             ({'inside_cm': {'front_l in body': [8.0, 3]}}, 'cm deep'), ({'closure': 0.01}, 'close'), ({'still_frames': 9}, 'nothing moves'),
                             ({'joins': {'end': {'to': 'idle', 'gap_m': 0.05, 'excess_m_s': 0.0, 'joint': 'head'}}}, 'misses'),
                             ({'joins': {'end': {'to': 'idle', 'gap_m': 0.0, 'excess_m_s': 1.4, 'joint': 'head'}}}, 'changes the speed'),
                             ({'speed_ratio': [0.8, 1.0]}, 'speed_ratio'), ({'root_still': False}, 'root'),
                             ({'feet': {**good['feet'], 'rear_r': {**good['feet']['rear_r'], 'reach': 0.98}}}, 'pulled straight')):
            c.joins = {'end': ('idle', 0)}
            self.assertTrue(any(word in f for f in dc.judge(c, {**good, **change}, log)), word)
        self.assertTrue(dc.judge(c, good, {'reach_clamped_frames': {'front_l': 2}, 'leg_error_mm': 30.0}))

    def test_the_set_has_what_the_animation_blueprint_asks_for(self):
        self.assertEqual(len(dc.PASSAGES), 18)
        names = [p[0].__name__ if len(p) == 1 else p[1] for p in dc.parts() if p[0] not in (dc.turn_in_place, dc.hit_reaction, dc.knockdown, dc.start, dc.stop, dc.change)]
        for name in ('idle', 'walk', 'run', 'walk_backward', 'walk_turn_left', 'run_turn_right', 'jump_start', 'jump_loop', 'jump_land', 'swim_idle', 'swim_forward',
                     'sleep_enter', 'sleep_loop', 'sleep_exit', 'attack_spawn', 'death', 'death_right', 'death_forward', 'death_back', 'death_collapse',
                     'death_start', 'death_start_right', 'death_start_forward', 'death_start_back'):
            self.assertIn(name, names)


if __name__ == '__main__':
    unittest.main()
