"""serpent_clips on a synthetic worm: the joints of our own rig (fixtures/serpent_bones.json) and one round band of skin per
ring. The simulated falls never stretch or break a joint, nothing turns without a cause, the crawl holds its rings still on
the ground, straight and in a turn, and every clip meets the one it joins."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import serpent_clips as sc  # noqa: E402
import hexapod_anim_stage as stage  # noqa: E402
import motion_continuity as flow  # noqa: E402
from hexapod_anim_stage import change_frames  # noqa: E402

BONES = json.loads((Path(__file__).resolve().parent / 'fixtures/serpent_bones.json').read_text(encoding='utf8'))
ASKED = ['idle', 'crawl', 'walk', 'death', 'jump_loop', 'jump_land', 'hit_reaction_left', 'slither', 'passage', 'spin', 'swim', 'jump_start', 'knockdown', 'sleep']


def tube(a, b, ra, rb, around=20, along=4):
    a, b = np.array(a, float), np.array(b, float)
    angle, s = np.linspace(0, 2 * np.pi, around, endpoint=False), np.linspace(0, 1, along)
    ring = np.stack([np.cos(angle), 0 * angle, np.sin(angle)], 1)
    V = np.vstack([a + (b - a) * t + ring * (ra + (rb - ra) * t) for t in s])
    T = []
    for j in range(along - 1):
        for i in range(around):
            p, q, k = j * around + i, j * around + (i + 1) % around, around
            T += [(p, q, q + k), (p, q + k, p + k)]
    return V, np.array(T)


def worm():
    groups = [n for n, b in BONES.items() if b['deform']]
    V, T, rows, cols = [], [], [], []
    for g in groups:
        a, b = np.array(BONES[g]['head']), np.array(BONES[g]['tail'])
        r = [0.9 * p[2] if g.startswith('body') or g in ('head', 'tail') else 0.004 for p in (a, b)]
        v, t = tube(a, b, *r)
        at = sum(map(len, V))
        V.append(v)
        T.append(t + at)
        rows += range(at, at + len(v))
        cols += [groups.index(g)] * len(v)
    return np.vstack(V), np.vstack(T), np.array(rows), np.array(cols), np.ones(len(rows)), groups


def limp(s, frames=60, **kw):
    c = sc.Clip('fall', frames, False, s)
    sc.let_go(c, 0, lambda k: np.zeros(s.n + 1), lambda k: 2.0, **kw)
    return c


class Serpent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = sc.Skeleton(BONES, worm())
        cls.records, cls.arrays = sc.author(cls.s, workers=2, only=ASKED)
        cls.by = {r['name']: r for r in cls.records}

    def test_a_body_at_rest_stays_at_rest(self):
        c = limp(self.s)
        self.assertLess(np.abs(c.yaw).max(), 1e-6)
        self.assertLess(np.abs(np.diff(c.hub[:, :2], axis=0)).max(), 1e-6)
        self.assertLess(np.ptp(c.lift), 1e-6)

    def test_a_thrown_body_flies_free_and_the_ground_stops_it(self):
        c = limp(self.s, throw=(np.array([1.5, 0.0]), 2.0, 0.0))
        self.assertAlmostEqual((c.hub[5, 0] - c.hub[2, 0]) * sc.FPS / 3, 1.5, delta=0.05)         # no friction in the air
        self.assertAlmostEqual(c.lift.max(), 2.0 ** 2 / 2 / 9.81, delta=0.03)
        self.assertLess(np.abs(np.diff(c.hub[-10:], axis=0)).max(), 1e-4)
        self.assertLess(c.lift[-1].max(), 1e-3)

    def test_a_joint_never_passes_its_limit_nor_stretches(self):
        s, rng = self.s, np.random.default_rng(1)
        c = limp(s, 50, throw=(np.array([-2.0, 1.0]), 3.0 * rng.uniform(0, 1, s.n + 1), 200.0), stiff=lambda k: 20.0)
        self.assertLessEqual(np.abs(np.diff(c.yaw, axis=1)).max(), sc.Body.LIMIT + 1e-6)
        self.assertLessEqual(np.abs(np.diff(sc.pitches(c)[:, 1:-1], axis=1)).max(), 45)
        P, _, _ = sc.grooves(c)
        long = np.linalg.norm(np.diff(P, axis=1), axis=2) / s.long
        self.assertLess(np.abs(long - c.lam).max(), 1e-6)
        self.assertGreater(c.lift.min(), -1e-9)

    def test_a_rolled_ring_is_carried_by_the_ground(self):
        roll = np.full((3, self.s.n + 2), 180.0)
        up = sc.rolled(self.s, roll)
        self.assertEqual(up.shape, (3, self.s.n + 1))
        self.assertTrue((up >= 0).all())
        self.assertLess(np.abs(sc.rolled(self.s, 0 * roll)).max(), 1e-9)

    def test_clips_pass_their_own_judge_and_meet(self):
        for name in ('idle', 'walk', 'walk_turn_left', 'walk_turn_right', 'death', 'death_start', 'jump_loop', 'jump_land', 'hit_reaction_left'):
            self.assertEqual([f for f in self.by[name]['failures'] if 'skin stretch' not in f], [], name)      # the bands of this skin are not a skin
        self.assertLess(self.by['walk_turn_left']['measured']['planted_slip_cm_per_frame'], 0.6)
        self.assertLess(self.by['jump_land']['measured']['joins']['start']['gap_m'], 0.004)

    def test_a_gait_is_left_on_any_quarter_and_the_blueprint_uses_it(self):
        from Pipeline.engine import animbp_graph as graph
        known = graph.Clips({n: n for n in self.by}, {n: c['frames'] / c['fps'] for n, c in self.by.items()}, {'clips': self.records})
        self.assertTrue(known.gaited())
        for base in ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk'):
            made = known.variants(base)
            self.assertEqual(len(made), 4, base)
            for (_, at), quarter in zip(made, (0, 0.25, 0.5, 0.75)):
                self.assertAlmostEqual(at, quarter, delta=0.04)
            for clip, _ in made:
                for join in self.by[clip]['measured']['joins'].values():
                    self.assertLess(join['gap_m'], 0.004, clip)
                    self.assertLess(join['excess_m_s'], 0.6, clip)
        self.assertGreater(known.passage('run_start')['acceleration_cm_s2'], known.passage('walk_start')['acceleration_cm_s2'])

    def test_every_clip_is_in_a_change_and_every_blend_names_clips(self):
        made = {str(x) for p in sc.parts() for x in p[1:2] if isinstance(x, str)} | {p[0].__name__ for p in sc.parts()} | {'walk', 'run', 'turn_left', 'turn_right'}
        self.assertEqual({n for b in sc.BLENDS for n in b[:2]} - made, set())
        self.assertEqual(len(sc.BLENDS), len({b[:2] for b in sc.BLENDS}))

    def test_the_blends_of_the_game_are_soft(self):
        body = flow.Body(self.s.names, self.s.parent, self.s.head)
        track = lambda n: (self.by[n], (self.arrays[f'{n}__turn'], self.arrays[f'{n}__shift']))
        for a, b, seconds in sc.BLENDS:
            for at in (0, 0.25, 0.5, 0.75):
                got, where = stage.blend(body, track(a), track(b), seconds, at)
                self.assertLess(got['jump'] - got['usual'], 0.6, (a, b, at))
                self.assertEqual(len(got['track'][0]), stage.LEAD + stage.TAIL + 1)
                self.assertEqual(len(where), stage.LEAD + stage.TAIL + 1)
        self.assertEqual({self.by[f'turn_{side}']['blend_s'] for side in ('left', 'right')}, {sc.TURN_BLEND_S})
        self.assertIsNone(self.by['walk']['blend_s'])

    def test_water_sleep_and_spring(self):
        for name in ('swim_idle', 'swim_forward', 'swim_turn_left', 'swim_turn_right'):
            self.assertEqual(self.by[name]['water_line_m'], sc.WATER)
        self.assertGreater(max(np.ravel(self.by['jump_start']['rise_cm'])), 5)
        for name, end in (('sleep_enter', 'end'), ('sleep_exit', 'start')):
            self.assertEqual(list(self.by[name]['joins'][end])[0], 'sleep_loop')
        for name in ('knockdown_back', 'knockdown_forward'):
            self.assertEqual(self.by[name]['joins']['end'][0], 'idle')

    def test_the_boards_of_the_reviewer(self):
        from PIL import Image
        import tempfile
        here = Path(__file__).resolve().parent / 'fixtures'
        with tempfile.TemporaryDirectory(dir=here) as d:
            tile = Path(d) / 't.png'
            Image.new('RGB', (480, 360), (90, 60, 60)).save(tile)
            row = lambda title, n, cut=None: (title, [(i, tile) for i in range(n)], cut)
            clip = lambda name, **joins: {'name': name, 'measured': {'joins': {k: {'excess_m_s': v} for k, v in joins.items()}}}
            records = [clip('walk'), clip('stop', start=0.1), clip('stop_2', start=0.4), clip('stop_3'), clip('idle')]
            clips = {c['name']: row(c['name'], 12) for c in records}
            changes = {('walk', 'stop', 'start'): row('walk -> stop', 16, 8), ('walk', 'stop_2', 'start'): row('walk -> stop_2', 16, 8),
                       ('idle', 'bite', 'start'): row('idle -> bite', 16, 8), ('bite', 'idle', 'end'): row('bite -> idle', 16, 8)}
            blends = {'idle__turn_left': row('left', 17, 7), 'idle__turn_right': row('right', 17, 7)}
            rows = stage.for_the_panel(records, clips, changes, blends, lambda n: False)
            self.assertEqual([r[0] for r in rows], ['walk', 'idle', 'stop   |   stop_2', 'stop_3', 'idle -> bite   |   bite -> idle', 'walk -> stop_2', 'left'])      # the worst quarter, the left of a pair
            self.assertEqual([len(r[1]) for r in rows], [8, 8, 8, 4, 8, 8, 8])
            self.assertEqual(([i for i, _ in rows[4][1]], rows[4][2]), ([6, 7, 8, 9] * 2, (2, 6)))
            self.assertEqual([i for i, _ in rows[5][1]], list(range(4, 12)))
            made = stage.pack(rows * 4, Path(d) / 'panel')['count']
            self.assertEqual(made, 3)                               # 28 rows, 13 on a board
            self.assertGreater(stage.pack(rows, Path(d) / 'small', budget=1)['bytes_sent'], 1)      # it says when it does not fit
            for k in range(made):
                with Image.open(Path(d) / f'panel-{k + 1}.jpg') as board:
                    self.assertEqual(board.width, 1024)

    def test_the_root_never_moves(self):
        for r in self.records:
            self.assertTrue(r['measured']['root_still'], r['name'])

    def test_a_change_is_shown_in_consecutive_frames(self):
        clip = lambda name, frames, loop, joins=None: {'name': name, 'frames': frames, 'loop': loop, 'joins': joins}
        got = change_frames([clip('idle', 90, True), clip('land', 42, False, {'start': ['jump_loop', 0], 'end': ['idle', 0]}), clip('jump_loop', 20, True)], n=3)
        self.assertEqual(got, [('jump_loop', [17, 18, 19], 'land', [0, 1, 2]), ('land', [39, 40, 41], 'idle', [0, 1, 2])])
        self.assertEqual(change_frames([clip('land', 42, False, {'end': ['idle', 0]})]), [])


if __name__ == '__main__':
    unittest.main()
