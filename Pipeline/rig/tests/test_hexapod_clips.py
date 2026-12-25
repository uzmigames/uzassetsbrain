"""hexapod_clips on a synthetic tick: the joints of our own rig (fixtures/hexapod_bones.json), a ball for the sac, a capsule
of skin per bone. The clips keep the legs out of the head, the claws planted and the ends joined, and the judge refuses a
clip whose leg goes into an eye."""
import copy
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2] / 'engine')]
import hexapod_clips as hc  # noqa: E402
import hexapod_rig_stage as stage  # noqa: E402
import ragdoll_bodies  # noqa: E402

BONES = json.loads((Path(__file__).resolve().parent / 'fixtures/hexapod_bones.json').read_text(encoding='utf8'))
RADIUS = {'pelvis': 0.03, 'chest': 0.03, 'neck': 0.024, 'head': 0.03, 'jaw': 0.005, 'coxa': 0.013, 'femur': 0.014, 'tibia': 0.011, 'claw': 0.005}
ASKED = ['idle_look', 'walk', 'turn_in_place', 'death_start_back']


def capsule(a, b, r, around=12, along=8):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    angle = np.linspace(0, 2 * np.pi, around, endpoint=False)
    ring = np.outer(np.cos(angle), u) + np.outer(np.sin(angle), v)
    s = np.linspace(0, 1, along)
    rings = [a + (b - a) * t + r * w * ring for t, w in zip(s, np.interp(s, [0, 0.12, 0.88, 1], [0.3, 1, 1, 0.3]))]
    V = np.vstack(rings + [a[None], b[None]])
    T = []
    for j in range(along - 1):
        for i in range(around):
            p, q, k = j * around + i, j * around + (i + 1) % around, around
            T += [(p, q, q + k), (p, q + k, p + k)]
    last = (along - 1) * around
    for i in range(around):
        T += [(len(V) - 2, (i + 1) % around, i), (len(V) - 1, last + i, last + (i + 1) % around)]
    return V, np.array(T)


def ball(centre, r, n=24):
    lat, lon = np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, 2 * n, endpoint=False)
    V = np.array([[np.sin(p) * np.cos(q), np.sin(p) * np.sin(q), np.cos(p)] for p in lat for q in lon]) * r + centre
    T = []
    for i in range(n - 1):
        for j in range(2 * n):
            a, b = i * 2 * n + j, i * 2 * n + (j + 1) % (2 * n)
            T += [(a, a + 2 * n, b + 2 * n), (a, b + 2 * n, b)]
    return V, np.array(T)


def tick():
    """Mesh of the synthetic tick, as (V, T, rows, cols, values, groups)."""
    groups = list(BONES)
    V, T, rows, cols, vals = [], [], [], [], []

    def add(v, t, weights):
        base = sum(len(x) for x in V)
        V.append(v)
        T.append(t + base)
        for i, w in enumerate(weights):
            for name, x in w.items():
                rows.append(base + i), cols.append(groups.index(name)), vals.append(x)
    for name, b in BONES.items():
        r = RADIUS.get(name.split('_')[0])
        if r:
            v, t = capsule(b['head'], b['tail'], r)
            add(v, t, [{name: 1.0}] * len(v))
    centre = np.array(BONES['sac']['tail'])
    v, t = ball(centre, 0.2)
    shell = {f'sac_{k}': np.array(d, float) for k, d in hc.PRESSURE.items()}
    weights = []
    for p in v:
        share = {k: max(float((p - centre) @ d) / 0.2, 0.0) ** 2 * hc.SHELL for k, d in shell.items()}
        weights.append({**share, 'sac': 1 - sum(share.values())})
    add(v, t, weights)
    return np.vstack(V), np.vstack(T), np.array(rows), np.array(cols), np.array(vals), groups


class HexapodClips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh = tick()
        cls.s = hc.Skeleton(copy.deepcopy(BONES), cls.mesh)
        cls.records, cls.arrays = hc.author(cls.s, only=ASKED)
        cls.by_name = {r['name']: r for r in cls.records}

    def test_the_asked_clips_are_made(self):
        self.assertLessEqual({'idle_look', 'walk', 'turn_left', 'turn_right', 'death_start_back'}, set(self.by_name))

    def test_no_leg_in_the_head_or_in_another_leg(self):
        for name in ('idle_look', 'walk', 'turn_left', 'turn_right'):
            m = self.by_name[name]['measured']
            self.assertLessEqual(m['leg_in_head_mm'], 1.5, name)
            self.assertLessEqual(m['leg_in_leg_mm'], 6.0, name)

    def test_no_leg_in_the_head_at_any_frame_of_a_look_or_a_turn(self):
        """OCC-0003 and OCC-0004: every frame and every leg, and the clips do go in without clear_face."""
        for make in ((hc.idle_look,), (hc.turn_in_place, 'left'), (hc.turn_in_place, 'right'),
                     (hc.walk, 'walk_turn_left', 45.0, 'left'), (hc.run, 'run_turn_right', -70.0, 'right')):
            c = hc.cleared(make[0](self.s, *make[1:]))
            _, G, H, _ = hc.evaluate(c)
            worst = max((hc.in_part(self.s, G, H, f, key, 'head'), f, key) for f in range(c.frames + 1) for key in self.s.legs)
            self.assertLessEqual(worst[0], 0.0015, (c.name, worst))
        raw = hc.idle_look(self.s)
        _, G, H, _ = hc.evaluate(raw)
        self.assertGreater(max(hc.in_part(self.s, G, H, f, ('front', 'r'), 'head') for f in range(raw.frames + 1)), 0.0015)

    def test_getting_up_does_not_lift_the_body_on_a_folded_leg(self):
        def rise():
            c = hc.knockdown(self.s, True)
            H = hc.evaluate(c)[2][:, self.s.index['pelvis'], 2]
            return H[41:58].max() - H[40]
        self.assertLess(rise(), 0.02)
        kept, hc.fold_up = hc.fold_up, lambda c, start: None
        try:
            self.assertGreater(rise(), 0.04)
        finally:
            hc.fold_up = kept

    def test_planted_claws_do_not_slide(self):
        for name in ('idle_look', 'walk', 'turn_left'):
            self.assertLess(self.by_name[name]['measured']['worst_slip_cm_per_frame'], 0.05, name)

    def test_bones_keep_their_length_but_the_soft_ones(self):
        free = {b for b, n in enumerate(self.s.names) if n.startswith(('sac_', 'plate_')) or n in ('pelvis', 'root')}
        for name in self.by_name:
            H = self.arrays[f'{name}__head']
            for b, p in enumerate(self.s.parent):
                if p >= 0 and b not in free and p not in free:
                    rest = np.linalg.norm(self.s.head[b] - self.s.head[p])
                    np.testing.assert_allclose(np.linalg.norm(H[:, b] - H[:, p], axis=1), rest, atol=1e-5, err_msg=f'{name} {self.s.names[b]}')

    def test_the_judge_refuses_a_leg_in_the_eye(self):
        c = hc.opened(self.s, 'idle_look', 60, 0)
        good = dict(self.by_name['idle_look']['measured'])
        c.skeleton = self.s
        bad = hc.judge(c, {**good, 'leg_in_head_mm': 20.0}, self.by_name['idle_look']['solve'])
        self.assertTrue(any('head' in x for x in bad), bad)


class HexapodRig(unittest.TestCase):
    def test_tripods_lift_three_legs_each(self):
        poses = stage.poses(BONES)
        self.assertEqual(tuple(poses), stage.ORDER)
        lifted = [{n[6:] for n in poses[p] if n.startswith('tibia_')} for p in ('tripod_a', 'tripod_b')]
        self.assertEqual([len(x) for x in lifted], [3, 3])
        self.assertFalse(lifted[0] & lifted[1])

    def test_the_swell_goes_outward_and_takes_the_plates_along(self):
        move = stage.swell(BONES, 0.02, 0.005)
        middle = np.array(BONES['sac']['tail'])
        for name, (kind, d) in move.items():
            self.assertEqual(kind, 'MOVE')
            self.assertGreater(float(np.dot(d, np.array(BONES[name]['head']) - middle)), 0, name)
        self.assertEqual(sum(n.startswith('plate_') for n in move), sum(n.startswith('plate_') for n in BONES))

    def test_the_ragdoll_has_a_ball_for_the_sac_and_hinged_legs(self):
        V, _, rows, cols, vals, groups = tick()
        strongest, owner = np.zeros(len(V)), np.zeros(len(V), int)
        for r, c, v in zip(rows, cols, vals):
            if v > strongest[r]:
                strongest[r], owner[r] = v, c
        out = ragdoll_bodies.fit(BONES, V, owner, groups)
        bodies = out['bodies']
        self.assertEqual(len(bodies), 5 + 24)                      # trunk of four, sac, four bones a leg
        self.assertAlmostEqual(bodies['sac']['radius'], 0.2, delta=0.02)
        self.assertEqual(bodies['sac']['origin'], [round(x, 5) for x in BONES['sac']['head']])
        self.assertEqual(sum('hinge' in b for b in bodies.values()), 24)
        self.assertEqual((bodies['coxa_front_l']['parent'], bodies['coxa_rear_l']['parent']), ('chest', 'pelvis'))


if __name__ == '__main__':
    unittest.main()
