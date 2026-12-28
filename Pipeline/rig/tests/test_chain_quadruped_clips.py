"""chain_quadruped_clips on the synthetic quadruped of test_chain_quadruped_skeleton: every clip meets the bands of the
the AAA reference study, and the judge refuses a clip that does not."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import chain_quadruped_clips as cl  # noqa: E402
import chain_quadruped_skeleton as cq  # noqa: E402
import limb_contacts  # noqa: E402
from test_chain_quadruped_skeleton import voxel_mesh  # noqa: E402

MMO = {'stretch', 'walk_backward', 'walk_turn_left', 'walk_turn_right', 'run_turn_left', 'run_turn_right', 'turn_left',
       'turn_right', 'jump_start', 'jump_loop', 'jump_land', 'swim_idle', 'swim_forward', 'swim_turn_left',
       'swim_turn_right', 'sleep_enter', 'sleep_loop', 'sleep_exit', 'death_start'}
IDLE_BREAKS = {'idle_look', 'idle_sniff', 'idle_roar'}
ATTACKS = {'attack_claw_left', 'attack_claw_right', 'attack_stab', 'attack_sweep', 'attack_pounce'}
DEATHS = {'death_right', 'death_forward', 'death_back', 'death_collapse'}
DEATH_STARTS = {'death_start_right', 'death_start_forward', 'death_start_back'}
PASSAGES = {'walk_start', 'run_start'} | {f'{kind}{n}' for kind in ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk')
                                          for n in ('', '_2', '_3', '_4')}


@unittest.skipUnless(limb_contacts.LIBRARY.is_file(), 'uzasset_rig of UzToolbox is not built')
class ChainQuadrupedClips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        V, T = voxel_mesh()
        sk, (rows, cols, vals), _ = cq.solve(V, T)
        cls.s = cl.Skeleton({b['name']: b for b in sk['bones']}, (V, T, rows, cols, vals, sk['deform_bones']))
        cls.records, cls.arrays = cl.author(cls.s)
        cls.by_name = {r['name']: r for r in cls.records}

    def test_the_set_is_complete_and_passes(self):
        self.assertEqual(set(self.by_name), {'idle', 'walk', 'run', 'attack_lash', 'attack_bite', 'flinch_front', 'flinch_back',
                                             'flinch_left', 'flinch_right', 'hit_reaction', 'death', 'knockdown_forward',
                                             'knockdown_back'} | MMO | IDLE_BREAKS | ATTACKS | DEATHS | DEATH_STARTS | PASSAGES)
        # not how deep its legs go in: they are capsules that start half inside the trunk capsule, and it has no ribs for the
        # elbow to go round. That gate has tests of its own below, and the stage applies it to the real creature
        found = {r['name']: [f for f in r['failures'] if ' cm deep at frame ' not in f] for r in self.records}
        self.assertEqual({name: f for name, f in found.items() if f}, {})

    def test_a_part_of_the_set_is_named_by_its_clips(self):
        self.assertEqual([n for part in cl.parts() for n in cl.clips_of(part)], [r['name'] for r in self.records])

    def test_a_pilot_authors_the_clips_it_is_asked_for_and_the_same_ones(self):
        records, arrays = cl.author(self.s, 2, ['claw_left', 'walk_stop_2'])
        self.assertEqual([r['name'] for r in records], ['attack_claw_left', 'walk_stop_2'])
        for r in records:
            self.assertNotIn('joins', {k for k, v in r['measured'].items() if v})         # nothing to meet: the loops are not in it
            np.testing.assert_allclose(arrays[f"{r['name']}__head"], self.arrays[f"{r['name']}__head"], atol=1e-9)

    def test_the_changes_the_game_makes_are_between_clips_of_the_set_that_do_not_join(self):
        for a, b, seconds in cl.BLENDS:
            self.assertTrue(a in self.by_name and b in self.by_name, (a, b))
            self.assertTrue(seconds == cl.SPACE or 0 < seconds <= 0.4, (a, b))
            joined = {end: other for end, (other, _) in (self.by_name[b]['joins'] or {}).items()}
            self.assertFalse(joined.get('start') == a and a != 'walk_backward', (a, b))
        met = {n for r in self.records if r['joins'] for n in (r['name'], *(o for o, _ in r['joins'].values()))} | {n for x in cl.BLENDS for n in x[:2]}
        self.assertEqual(set(self.by_name) - met, set())                                  # no clip whose changes nobody looks at

    def test_locomotion_does_not_slide(self):
        for name, speed in (('walk', 130.0), ('run', 400.0)):
            measured = self.by_name[name]['measured']
            self.assertEqual(self.by_name[name]['speed_cm_s'], speed)
            self.assertLess(measured['worst_slip_cm_per_frame'], 0.05)
            for foot in measured['feet'].values():
                self.assertAlmostEqual(foot['planted_speed_cm_s'] / speed, 1.0, delta=0.01)

    def test_footfall_order(self):
        order = [m['name'] for m in self.by_name['walk']['markers']]
        self.assertEqual(order, ['footstep_back_l', 'footstep_front_l', 'footstep_back_r', 'footstep_front_r'])

    def test_rotations_are_unit_and_only_the_pelvis_translates(self):
        for name in self.by_name:
            q, shift = self.arrays[f'{name}__turn'], self.arrays[f'{name}__shift']
            np.testing.assert_allclose(np.linalg.norm(q, axis=-1), 1.0, atol=1e-6)
            self.assertEqual(shift.shape, (*q.shape[:2], 3))
            self.assertLessEqual(set(np.flatnonzero(np.abs(shift).max((0, 2)))), {self.s.index['pelvis']}, name)

    def test_bones_keep_their_length(self):
        s = self.s
        for name in self.by_name:
            H = self.arrays[f'{name}__head']
            for b, p in enumerate(s.parent):
                if p > 0:                                      # a child of the root moves with the pelvis translation
                    rest = np.linalg.norm(s.head[b] - s.head[p])
                    np.testing.assert_allclose(np.linalg.norm(H[:, b] - H[:, p], axis=1), rest, atol=1e-6)

    def test_travel_is_a_curve_beside_the_clip(self):
        self.assertEqual(self.by_name['knockdown_forward']['travel_cm'][0], 0)
        self.assertTrue(60 < self.by_name['knockdown_forward']['travel_cm'][-1] < 220)     # where the fall slides to
        self.assertTrue(-220 < self.by_name['knockdown_back']['travel_cm'][-1] < -40)
        self.assertIsNone(self.by_name['attack_bite']['travel_cm'])   # the bite lunges and returns in place
        self.assertIsNone(self.by_name['idle']['travel_cm'])

    def test_judge_refuses_a_sliding_walk(self):
        clip = cl.walk(self.s)
        clip.speed *= 1.3                                      # the declared speed no longer matches the feet
        D, G, H, _ = cl.evaluate(clip)
        failures = cl.judge(clip, cl.measure(clip, D, G, H))
        self.assertTrue(any('slips' in f for f in failures) and any('speed ratio' in f for f in failures), failures)

    def test_judge_refuses_an_open_loop(self):
        clip = cl.idle(self.s)
        clip.add('neck', x=np.linspace(0, 5, clip.frames + 1))
        D, G, H, _ = cl.evaluate(clip)
        self.assertTrue(any('close' in f for f in cl.judge(clip, cl.measure(clip, D, G, H))))

    def test_turn_in_place_feet_turn_at_the_declared_rate(self):
        for name, sign in (('turn_left', 1), ('turn_right', -1)):
            r = self.by_name[name]
            self.assertEqual(np.sign(r['turn_rate_deg_s']), sign)
            self.assertEqual(r['speed_cm_s'], 0.0)
            self.assertLess(r['measured']['worst_slip_cm_per_frame'], 0.05)
            for foot in r['measured']['feet'].values():
                self.assertAlmostEqual(foot['planted_turn_deg_s'] / -r['turn_rate_deg_s'], 1.0, delta=0.01)

    def test_moving_turns_keep_the_base_cycle(self):
        for kind in ('walk', 'run'):
            base = self.by_name[kind]
            for side, sign in (('left', 1), ('right', -1)):
                r = self.by_name[f'{kind}_turn_{side}']
                self.assertEqual((r['frames'], r['speed_cm_s'], r['direction']), (base['frames'], base['speed_cm_s'], side))
                self.assertGreater(sign * r['turn_rate_deg_s'], 0)
                self.assertLess(r['measured']['worst_slip_cm_per_frame'], 0.05)
                lo, hi = r['measured']['turn_ratio']
                self.assertTrue(0.99 <= lo <= hi <= 1.01, (lo, hi))

    def test_backpedal_feet_move_forward_at_the_declared_speed(self):
        r = self.by_name['walk_backward']
        self.assertLess(r['speed_cm_s'], 0)
        self.assertEqual(r['direction'], 'backward')
        for foot in r['measured']['feet'].values():
            self.assertAlmostEqual(foot['planted_speed_cm_s'] / r['speed_cm_s'], 1.0, delta=0.01)

    def test_loops_close_and_swims_carry_a_water_line(self):
        for name in ('turn_left', 'walk_turn_left', 'run_turn_right', 'jump_loop', 'sleep_loop', 'swim_idle', 'swim_forward',
                     'swim_turn_left', 'swim_turn_right'):
            self.assertTrue(self.by_name[name]['loop'])
            self.assertLess(self.by_name[name]['measured']['closure'], 1e-6, name)
        for name in ('swim_idle', 'swim_forward', 'swim_turn_left', 'swim_turn_right'):
            r = self.by_name[name]
            self.assertIsNotNone(r['water_line_m'])
            self.assertGreaterEqual(r['measured']['head_above_water_m'], 0.04 * self.s.height)

    def test_one_shots_meet_the_poses_they_join(self):
        for name in ('stretch', 'jump_start', 'jump_land', 'sleep_enter', 'sleep_loop', 'sleep_exit', 'death_start',
                     *IDLE_BREAKS, *ATTACKS, *DEATHS, *DEATH_STARTS):
            joins = self.by_name[name]['measured']['joins']
            self.assertTrue(joins and max(j['gap_m'] for j in joins.values()) <= 1e-6 * self.s.height, (name, joins))
            if name in IDLE_BREAKS | ATTACKS:
                self.assertEqual(set(joins), {'start', 'end'}, name)
        for name in ('death_start', *DEATH_STARTS):
            ragdoll = [m['frame'] for m in self.by_name[name]['markers'] if m['name'] == 'ragdoll']
            self.assertEqual(ragdoll, [self.by_name[name]['frames']], name)

    def test_a_passage_has_the_pose_and_the_speed_of_the_loops_it_joins(self):
        for name in PASSAGES:
            r = self.by_name[name]
            self.assertEqual(set(r['joins']), {'start', 'end'}, name)
            for end, join in r['measured']['joins'].items():
                self.assertEqual(join['to'], r['joins'][end][0], name)
                self.assertLessEqual(join['gap_m'], 1e-6 * self.s.height, name)
                self.assertLessEqual(join['excess_m_s'], 1.0, name)
            self.assertLess(r['measured']['worst_slip_cm_per_frame'], 0.3, name)

    def test_a_death_start_is_the_beginning_of_its_death_and_still_moves(self):
        for name in DEATH_STARTS:
            start, whole = (self.arrays[f'{n}__head'] for n in (name, name.replace('_start', '')))
            np.testing.assert_allclose(start, whole[:len(start)], atol=1e-9, err_msg=name)
            last = np.linalg.norm(start[-1] - start[-2], axis=1).max() * cl.FPS
            self.assertGreater(last, 0.3, name)                         # m/s: the ragdoll inherits a fall, not a pose

    def test_judge_refuses_a_wrong_turn_rate_and_exempts_swim_from_the_ground(self):
        clip = cl.turn_left(self.s)
        clip.turn_rate *= 1.3
        D, G, H, _ = cl.evaluate(clip)
        self.assertTrue(any('turn ratio' in f for f in cl.judge(clip, cl.measure(clip, D, G, H))))
        clip = cl.swim_idle(self.s)
        clip.move[:, 2] -= 0.5                                 # far under the rest ground: swimming has no ground
        D, G, H, _ = cl.evaluate(clip)
        failures = cl.judge(clip, cl.measure(clip, D, G, H))
        self.assertFalse(any('sinks' in f or 'slips' in f for f in failures), failures)

    def test_judge_holds_the_new_timing_bands(self):
        clip = cl.death_start(self.s)
        m = {'closure': 0.0, 'chains_move': True, 'root_still': True, 'worst_slip_cm_per_frame': 0.0, 'worst_drag_cm': 0.0,
             'seconds': 1.5, 'feet': {}}
        self.assertTrue(any('outside (0.4, 1.0)' in f for f in cl.judge(clip, m)))

    def test_judge_refuses_a_paw_that_slides_to_its_place(self):
        clip = cl.idle(self.s)
        key = ('front', 'l')
        clip.ball[key][:, 1] -= 0.4 * np.sin(np.pi * clip.t) ** 2       # there and back along the ground, never lifted
        clip.planted[key][:] = False                                    # and not even declared as planted
        D, G, H, _ = cl.evaluate(clip)
        self.assertTrue(any('dragged' in f for f in cl.judge(clip, cl.measure(clip, D, G, H))))

    def test_judge_refuses_a_leg_in_the_trunk_and_in_the_head(self):
        for part, place in (('trunk', (0.0, 0.1, 1.15)), ('head', (0.0, -1.0, 1.0))):
            clip = cl.idle(self.s)
            leg = self.s.legs['front', 'l']
            clip.ball['front', 'l'] += np.array(place) - leg['ball']         # the paw in the middle of the body
            clip.planted['front', 'l'][:] = False
            D, G, H, _ = cl.evaluate(clip)
            failures = cl.judge(clip, cl.measure(clip, D, G, H))
            self.assertTrue(any(f.startswith(f'front_l in {part}') for f in failures), failures)

    def test_a_leg_that_is_in_the_body_for_one_frame_is_found(self):
        clip = cl.idle(self.s)
        self.assertGreater(clip.frames, 100)
        leg, f = self.s.legs['front', 'l'], 47
        clip.ball['front', 'l'][f] += np.array((0.0, 0.1, 1.15)) - leg['ball']
        clip.planted['front', 'l'][f] = False
        _, G, H, _ = cl.evaluate(clip)
        depth, frame = cl.legs_inside(clip, G, H)['front_l in trunk']
        self.assertEqual(frame, f)
        self.assertGreater(depth, 100 * cl.INSIDE * self.s.height)

    def thrown(self, turned):
        """A creature whose left foreleg a simulation has turned into its body: (clip, its largest depth in cm)."""
        s = self.s
        clip = cl.Clip('death', 40, False, s)
        cl.lay(clip, cl.idle_start(s))
        leg = s.legs['front', 'l']
        _, G, _, _ = cl.evaluate(clip)
        into = cl.limp_body.exp_map(np.radians(np.outer(cl.bump(clip.t, 0.2, 1.8), turned)))
        bones = [s.index[b] for b in cl.TRUNK] + [b for one in s.legs.values() for b in (*one['solved'], one['foot'], one['toe'])]
        mine = {*leg['solved'], leg['foot'], leg['toe']}
        clip.physics = (4, 40, {b: into @ G[:, b] if b in mine else G[:, b].copy() for b in bones})
        for planted in clip.planted.values():
            planted[4:] = False
        return clip, lambda: max((cm for pair, (cm, _) in cl.legs_inside(clip, *cl.evaluate(clip)[1:3]).items()
                                  if pair in ('front_l in trunk', 'front_l in head')), default=0.0)

    def test_the_judge_looks_at_a_fall_too(self):
        clip, depth = self.thrown((45.0, 25.0, 0.0))
        limit = 100 * cl.INSIDE * self.s.height
        self.assertGreater(depth(), limit)
        D, G, H, _ = cl.evaluate(clip)
        self.assertTrue(any(f.startswith('front_l in') for f in cl.judge(clip, cl.measure(clip, D, G, H))))

    def test_a_thrown_leg_is_turned_out_of_the_body(self):
        clip, depth = self.thrown((45.0, 25.0, 0.0))
        self.assertGreater(depth(), 5.0)
        before = {b: t.copy() for b, t in clip.physics[2].items()}
        cl.legs_out(clip)
        self.assertLess(depth(), 100 * cl.INSIDE * self.s.height)
        leg = self.s.legs['front', 'l']
        for b, t in clip.physics[2].items():
            if b not in (*leg['solved'], leg['foot'], leg['toe']):
                np.testing.assert_array_equal(t, before[b])                                # nothing else moves
        for a, b in zip(leg['solved'], leg['solved'][1:]):                                 # it turns as one piece: no joint bends
            now, then = (np.swapaxes(x[a], 1, 2) @ x[b] for x in (clip.physics[2], before))
            np.testing.assert_allclose(now[4:], then[4:], atol=1e-9)
        heads = cl.evaluate(clip)[2][:, leg['toe']]
        self.assertLess(np.linalg.norm(np.diff(heads, 2, axis=0), axis=1).max(), 0.06 * self.s.height)   # and does not jump

    def test_a_leg_thrown_into_another_leg_is_turned_out_of_it(self):
        s = self.s
        clip = cl.Clip('death', 40, False, s)
        cl.lay(clip, cl.idle_start(s))
        _, G, _, _ = cl.evaluate(clip)
        bones = [s.index[b] for b in cl.TRUNK] + [b for one in s.legs.values() for b in (*one['solved'], one['foot'], one['toe'])]
        turns = {b: G[:, b].copy() for b in bones}
        for key, lean in ((('back', 'l'), 13.0), (('back', 'r'), -13.0)):                  # up to the middle of each other
            leg = s.legs[key]
            into = cl.limp_body.exp_map(np.radians(np.outer(cl.bump(clip.t, 0.2, 1.8), (0.0, lean, 0.0))))
            for b in (*leg['solved'], leg['foot'], leg['toe']):
                turns[b] = into @ G[:, b]
        clip.physics = (4, 40, turns)
        for planted in clip.planted.values():
            planted[4:] = False

        def depth():
            found = cl.legs_inside(clip, *cl.evaluate(clip)[1:3])
            return max((cm for pair, (cm, _) in found.items() if set(pair.split(' in ')) == {'back_l', 'back_r'}), default=0.0)
        limit = 100 * cl.INSIDE * s.height
        self.assertGreater(depth(), limit)
        cl.legs_out(clip)
        self.assertLess(depth(), limit)

    def test_a_hind_leg_gets_up_round_the_belly(self):
        """The paw goes out to the side of both places it steps between, and its shin is not folded on into the belly."""
        s, real, seen = self.s, cl.stand_up, {}

        def spy(c, at, steps, *rest):
            real(c, at, steps, *rest)
            seen['clip'], seen['steps'], seen['H'] = c, steps, cl.evaluate(c)[2]
        cl.stand_up = spy
        try:
            cl.knockdown(s, True)
        finally:
            cl.stand_up = real
        for key, (a, b) in seen['steps'].items():
            if key[0] == 'back':
                out = s.legs[key]['side'] * seen['clip'].ball[key][:, 0]
                self.assertGreater(out[(a + b) // 2], max(out[a], out[b]) + 0.05 * s.height, key)

    def test_the_body_rides_over_the_root_of_a_chain_it_fell_on(self):
        s = self.s
        clip = cl.Clip('death', 40, False, s)
        cl.lay(clip, cl.idle_start(s))
        own = s.verts([ch['bones'][0] for ch in s.chains])

        def low():
            _, G, H, _ = cl.evaluate(clip)
            return np.array([cl.skin(s, G, H, f, own)[:, 2].min() for f in range(clip.frames + 1)])
        clip.move[:, 2] -= (low()[0] + 0.04 * s.height) * cl.bump(clip.t, 0.2, 0.8)
        turned = {b: r.copy() for b, r in clip.rot.items()}
        before = clip.move[:, 2].copy()
        self.assertLess(low().min(), -0.03 * s.height)
        cl.over_roots(clip)
        self.assertGreater(low().min(), -0.014 * s.height - 0.0045)
        self.assertLess(np.abs(np.diff(clip.move[:, 2] - before)).max(), 0.01 * s.height)  # no jolt
        for b, r in turned.items():
            np.testing.assert_array_equal(clip.rot[b], r)

    def test_the_trunk_that_falls_is_as_wide_as_its_skin(self):
        s, body, plain = self.s, cl.Flesh(self.s, cl.TRUNK), cl.limp_body.Body(self.s, cl.TRUNK)
        for i, name in enumerate(body.names):
            if name in cl.TRUNK:
                self.assertGreaterEqual(body.radius[i], plain.radius[i], name)
            else:
                self.assertEqual(body.radius[i], plain.radius[i], name)
        i = body.names.index('chest')
        P = s.mesh['V'][body.carrier[s.mesh['owner']] == i]
        self.assertGreater(body.radius[i], 0.8 * np.abs(P[:, 0]).max())

    def test_a_dead_knee_stops_before_the_calf_is_in_the_haunch(self):
        body, plain = cl.Flesh(self.s, cl.TRUNK), cl.limp_body.Body(self.s, cl.TRUNK)
        for i, j in enumerate(body.joints):
            knee = body.names[j].startswith('shin')
            np.testing.assert_allclose(np.degrees(body.high[i]), [cl.KNEE, *np.degrees(plain.high[i])[1:]] if knee else np.degrees(plain.high[i]))
            np.testing.assert_array_equal(body.low[i], plain.low[i])

    def test_the_elbow_goes_round_the_ribs_and_the_paw_stays(self):
        V, W = self.s.mesh['V'], self.s.mesh['W']
        cage = (np.abs(V[:, 1] + 0.1) < 0.35) & (np.abs(V[:, 0]) < 0.31) & (V[:, 2] > 0.85) & (V[:, 2] < 1.35)
        c = W.tocoo()
        ribbed = cl.Skeleton({n: {'head': self.s.head[i], 'tail': self.s.tail[i], 'deform': True,
                                  'parent': self.s.names[self.s.parent[i]] if self.s.parent[i] >= 0 else None}
                              for i, n in enumerate(self.s.names)}, (V, self.s.mesh['T'], c.row, c.col, c.data, self.s.names, cage))
        found = {}
        for name, s in (('open', self.s), ('ribbed', ribbed)):
            clip = cl.idle(s)
            clip.ball['front', 'l'] += (-0.12, 0.25, 0.45)                  # the elbow folds back along the chest
            clip.planted['front', 'l'][:] = False
            found[name] = cl.evaluate(clip)[2]
        paw, elbow = self.s.legs['front', 'l']['foot'], self.s.legs['front', 'l']['solved'][1]
        self.assertGreater((found['ribbed'] - found['open'])[:, elbow, 0].min(), 0.02)      # further out
        self.assertLess(np.abs(found['ribbed'] - found['open'])[:, paw].max(), 1e-3)

    def test_the_falls_are_physics_and_the_way_up_is_steps(self):
        for name in ('death', 'knockdown_forward', 'knockdown_back', *DEATHS):
            r = self.by_name[name]
            self.assertIsNotNone(r['physics'], name)
            self.assertLess(r['physics']['joint_gap_mm'], 60, name)     # the bones stay together through the blow
            self.assertLessEqual(set(cl.fall_quality.LIMITS), set(r['fall']), name)          # whether it reads as rubber is in the record
            self.assertEqual([m['frame'] for m in r['markers'] if m['name'] == 'land'], [int(r['physics']['impact'])])
        for name in ('death', *DEATHS):
            self.assertLess(self.by_name[name]['physics']['speed_at_end_m_s'], 0.15, name)  # dead is at rest
        for name in ('knockdown_forward', 'knockdown_back'):
            steps = [m['name'] for m in self.by_name[name]['markers'] if m['name'].startswith('footstep')]
            self.assertEqual({n: steps.count(n) for n in steps}, {'footstep_front_l': 1, 'footstep_front_r': 1,        # a hind paw comes
                                                                  'footstep_back_l': 2, 'footstep_back_r': 2}, name)   # down beside the belly first
            self.assertLess(self.by_name[name]['measured']['worst_drag_cm'], 3.0, name)
            self.assertLess(self.by_name[name]['measured']['seam_step_m'], 0.04 * self.s.height, name)   # no jump at the seam

    def test_the_chains_lie_down_when_it_sleeps(self):
        clip = cl.sleep_loop(self.s)
        _, _, H, _ = cl.evaluate(clip)
        for ch in self.s.chains:
            bones = [self.s.index[b] for b in ch['bones']]
            high = H[0, bones, 2]
            self.assertLess(high[len(high) // 2:].max(), 0.35 * self.s.height, ch['name'])   # its outer half is down

    def test_unreachable_speed_is_refused(self):
        with self.assertRaises(ValueError):
            cl.run(self.s, speed=1500.0)


if __name__ == '__main__':
    unittest.main()
