"""hooked_serpent_clips on a synthetic body (the bones of test_hooked_serpent_rig.py, a round band of skin per bone): the bones never
stretch, no joint and no hook passes the limit measured on the mesh, a hook on the ground does not slip, straight, in a turn and
through a change of gait, and every clip meets the one it joins."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'Pipeline/rig'), str(Path(__file__).resolve().parent)]
import hexapod_anim_stage as stage  # noqa: E402
import hooked_serpent_clips as hs  # noqa: E402
import motion_continuity as flow  # noqa: E402
from test_hooked_serpent_rig import body  # noqa: E402
from test_serpent_clips import tube  # noqa: E402

ASKED = ['idle', 'walk', 'run', 'turn_left', 'turn_right', 'passage', 'attack_bite', 'attack_leap', 'death', 'knockdown', 'spawn_emerge', 'burrow', 'sleep', 'swim', 'jump_start', 'jump_loop', 'jump_land']


def creature():
    """The body with a head that has two mandibles of two bones and a flap; mesh: a tube round every bone."""
    bones, info = body(count=21, hub=10)
    x, y, z = bones['head']['head']
    for s, sign in (('l', 1), ('r', -1)):
        bones[f'mandible_01_{s}'] = {'head': [0.10 * sign, y - 0.12, 0.16], 'tail': [0.16 * sign, y - 0.30, 0.10], 'parent': 'head'}
        bones[f'mandible_02_{s}'] = {'head': [0.16 * sign, y - 0.30, 0.10], 'tail': [0.10 * sign, y - 0.45, 0.03], 'parent': f'mandible_01_{s}'}
    bones['flap_01'] = {'head': [0, y - 0.02, 0.12], 'tail': [0, y - 0.04, 0.09], 'parent': 'head'}
    bones['flap_02'] = {'head': [0, y - 0.04, 0.09], 'tail': [0, y - 0.05, 0.06], 'parent': 'flap_01'}
    ordered, todo = {}, dict(bones)
    while todo:
        for n in [n for n, b in todo.items() if b['parent'] is None or b['parent'] in ordered]:
            ordered[n] = {**todo.pop(n), 'deform': n != 'root'}
    groups = [n for n in ordered if n != 'root']
    V, T, rows, cols = [], [], [], []
    for g in groups:
        r = 0.15 if g.startswith('body') or g in ('head', 'tail') else 0.006
        v, t = tube(ordered[g]['head'], ordered[g]['tail'], r, 0.5 * r if g == 'tail' else r)
        at = sum(map(len, V))
        V.append(v)
        T.append(t + at)
        rows += range(at, at + len(v))
        cols += [groups.index(g)] * len(v)
    return ordered, (np.vstack(V), np.vstack(T), np.array(rows), np.array(cols), np.ones(len(rows)), groups), info


class HookedSerpentClips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bones, mesh, cls.info = creature()
        cls.s = hs.Skeleton(bones, mesh).respect(cls.info)
        cls.records, cls.arrays = hs.author(cls.s, workers=2, only=ASKED)
        cls.by = {r['name']: r for r in cls.records}

    def test_the_whole_set_has_its_clips(self):
        named = [n for p in hs.parts() for n in hs.called(p)]
        for name in ('idle', 'stretch', 'idle_look', 'idle_sniff', 'idle_roar', 'walk_backward', 'walk_start', 'run_start', 'walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk',
                     'hit_reaction_left', 'hit_reaction_right', 'flinch_front', 'sleep_enter', 'sleep_loop', 'sleep_exit', 'swim_idle', 'swim_forward', 'spawn_emerge', 'burrow', 'jump_start', 'jump_loop', 'jump_land'):
            self.assertIn(name, named)
        self.assertEqual((len([n for n in named if n.startswith('attack_')]), len(hs.parts())), (5, 63))

    def test_the_bones_never_stretch_and_the_limits_hold(self):
        for r in self.records:
            m = r['measured']
            self.assertTrue(m['root_still'], r['name'])
            self.assertLess(max(abs(v - 1) for v in m['ring_length']), 1e-3, r['name'])
            self.assertLessEqual(m['bend_share_of_limit'][0], 1.0, r['name'])
            self.assertLessEqual(m['hook_swing_share_of_limit'], 1.0, r['name'])

    def test_a_hook_on_the_ground_does_not_slip(self):
        for name in ('walk', 'walk_backward', 'walk_turn_left', 'walk_turn_right', 'run', 'run_turn_left', 'turn_left', 'turn_right', 'walk_start', 'walk_stop_3', 'walk_to_run_2', 'run_to_walk', 'run_stop_4', 'attack_bite'):
            m = self.by[name]['measured']
            self.assertLess(m['planted_slip_cm_per_frame'], 0.05, name)
            self.assertGreater(m['hooks_on_the_ground'][2], 1, name)
        self.assertGreater(self.by['walk']['measured']['hooks_on_the_ground'][0], 6)      # it is carried all the time

    def test_the_steps_run_in_a_wave_with_the_sides_apart(self):
        s = self.s
        c = hs.gait(s, 'walk')
        rows = hs.tread(c)
        down = lambda i: np.array([a for a, _, _ in rows[i][1:-1]])
        cycle = hs.WALK_S * hs.FPS / hs.STEPS
        at = {s.names[b]: down(i) for i, b in enumerate(s.hook)}
        late = lambda a, b: float((at[b][:, None] - at[a][None]).ravel()[np.abs(at[b][:, None] - at[a][None]).argmin()])
        self.assertAlmostEqual(abs(late('hook_12_l', 'hook_12_r')), cycle / 2, delta=1.0)
        self.assertGreater(late('hook_12_l', 'hook_13_l'), 0.5)                         # the next one steps later: head to tail

    def test_a_point_is_put_where_it_is_wanted(self):
        s = self.s
        c = hs.Clip('_', 3, False, s)
        c.yaw[:, 5:] += np.linspace(0, 20, s.n - 3)
        R, P = hs.body(c)
        at = hs.roots(s, R, P)
        want = hs.hanging_points(s, R, at) + [0.01, -0.02]
        sweep, fan, z = hs.aimed(s, R, at, want)
        got = at + np.einsum('fmij,mj->fmi', hs.hang(s, R, sweep, fan), s.r)
        self.assertLess(np.abs(got[..., :2] - want).max(), 1e-6)
        self.assertLess(np.abs(got[..., 2] - z).max(), 1e-6)

    def test_clips_pass_their_own_judge_and_meet(self):
        for name in ('idle', 'walk', 'walk_turn_left', 'run', 'turn_right', 'walk_stop', 'walk_to_run_3', 'death', 'death_start', 'sleep_loop', 'jump_loop', 'jump_land', 'spawn_emerge', 'burrow'):
            own = [f for f in self.by[name]['failures'] if 'skin stretch' not in f and 'sinks' not in f]      # bands are not a skin
            self.assertEqual(own, [], name)
        for r in self.records:
            for end, join in r['measured']['joins'].items():
                self.assertLess(join['gap_m'], 0.004, (r['name'], end))

    def test_only_the_two_ground_clips_pass_the_ground(self):
        for name, r in self.by.items():
            if (r['solve'] or {}).get('through_the_ground'):
                self.assertIn(name, ('spawn_emerge', 'burrow'))
                self.assertLess(r['measured']['lowest_point_cm'], -100)
        self.assertEqual({r['name'] for r in self.records if r['solve'].get('through_the_ground')}, {'spawn_emerge', 'burrow'})

    def test_the_blueprint_can_use_the_set(self):
        from Pipeline.engine import animbp_graph as graph
        known = graph.Clips({n: n for n in self.by}, {n: c['frames'] / c['fps'] for n, c in self.by.items()}, {'clips': self.records})
        self.assertTrue(known.gaited())
        for base in ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk'):
            made = known.variants(base)
            self.assertEqual(len(made), 4, base)
            for (_, at), quarter in zip(made, (0, 0.25, 0.5, 0.75)):
                self.assertAlmostEqual(at, quarter, delta=0.04)

    def test_the_blends_of_the_game_are_soft(self):
        b_ = flow.Body(self.s.names, self.s.parent, self.s.head)
        track = lambda n: (self.by[n], (self.arrays[f'{n}__turn'], self.arrays[f'{n}__shift']))
        for a, b, seconds in hs.BLENDS:
            for at in (0, 0.5):
                got, _ = stage.blend(b_, track(a), track(b), seconds, at)
                self.assertLess(got['jump'] - got['usual'], 0.6, (a, b, at))


if __name__ == '__main__':
    unittest.main()
