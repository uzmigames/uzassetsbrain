import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ragdoll_bodies as rb  # noqa: E402


def tube(a, b, r, n=200, seed=0):
    """Points on a cylinder of radius r around a-b."""
    rng = np.random.default_rng(seed)
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u)
    v = np.cross(d, u)
    t, w = rng.uniform(0, 1, n), rng.uniform(0, 2 * np.pi, n)
    return a + t[:, None] * (b - a) + r * (np.cos(w)[:, None] * u + np.sin(w)[:, None] * v)


class RagdollBodies(unittest.TestCase):
    def rig(self):
        bones = {'root': {'head': [0, 0, 0], 'tail': [0, 0, 0.1], 'parent': None},
                 'pelvis': {'head': [0, 0.3, 0.8], 'tail': [0, 0.1, 0.8], 'parent': 'root'},
                 'spine_01': {'head': [0, 0.1, 0.8], 'tail': [0, -0.1, 0.8], 'parent': 'pelvis'},
                 'chest': {'head': [0, -0.1, 0.8], 'tail': [0, -0.3, 0.8], 'parent': 'spine_01'},
                 'thigh_l': {'head': [0.15, 0.3, 0.8], 'tail': [0.15, 0.3, 0.45], 'parent': 'pelvis'},
                 'foot_l': {'head': [0.15, 0.3, 0.06], 'tail': [0.15, 0.2, 0.03], 'parent': 'thigh_l'}}
        parts = [('pelvis', 0.2), ('spine_01', 0.2), ('chest', 0.2), ('thigh_l', 0.08), ('foot_l', 0.05)]
        names = list(bones)
        V, owner = [], []
        for k, (n, r) in enumerate(parts):
            pts = tube(bones[n]['head'], bones[n]['tail'], r, seed=k)
            V.append(pts); owner += [names.index(n)] * len(pts)
        V = np.vstack(V); V[:, 2] -= min(0.0, V[:, 2].min())
        return bones, V, np.array(owner), names

    def test_radius_follows_the_mesh_and_skips_the_root(self):
        bones, V, owner, names = self.rig()
        out = rb.fit(bones, V, owner, names)
        self.assertNotIn('root', out['bodies'])
        self.assertAlmostEqual(out['bodies']['thigh_l']['fitted_radius'], 0.08, delta=0.01)

    def test_a_paw_never_reaches_below_the_sole(self):
        bones, V, owner, names = self.rig()
        b = rb.fit(bones, V, owner, names)['bodies']['foot_l']
        self.assertGreaterEqual(min(b['head'][2], b['tail'][2]) - b['radius'], float(V[:, 2].min()) + rb.SOLE_GAP - 1e-6)

    def test_far_bodies_do_not_overlap_and_near_ones_are_listed(self):
        bones, V, owner, names = self.rig()
        out = rb.fit(bones, V, owner, names)
        B = out['bodies']
        self.assertEqual(B['chest']['parent'], 'spine_01')
        self.assertEqual(B['thigh_l']['parent'], 'pelvis')
        # chest and thigh are three joints apart: they must clear
        gap = rb.segments_distance(*(np.array(B['chest'][k]) for k in ('head', 'tail')),
                                   *(np.array(B['thigh_l'][k]) for k in ('head', 'tail')))
        self.assertGreaterEqual(gap + 1e-4, B['chest']['radius'] + B['thigh_l']['radius'])
        # pelvis and chest are two joints apart: they may touch, and then their collision is disabled
        self.assertIn(['pelvis', 'chest'], out['disable_collision'])

    def test_limits_by_class(self):
        bones, V, owner, names = self.rig()
        B = rb.fit(bones, V, owner, names)['bodies']
        self.assertIsNone(B['pelvis']['limits'])
        self.assertEqual(B['spine_01']['limits'], rb.LIMITS['spine'])
        self.assertEqual(B['foot_l']['limits'], rb.LIMITS['foot'])

    def test_a_wing_is_not_a_foreleg_and_its_membrane_has_no_body(self):
        names = ['chest', 'neck_01', 'tail_10', 'barb', 'upperarm_l', 'forearm_l', 'hand_l', 'strut1_01_l', 'web1_01_l',
                 'toe1_01_l', 'toe1_02_l', 'clavicle_l', 'mount']
        self.assertEqual(rb.body_bones(names), ['chest', 'neck_01', 'tail_10', 'barb', 'upperarm_l', 'forearm_l', 'hand_l',
                                                'strut1_01_l'])
        self.assertEqual([rb.limit_class(n, winged=True) for n in ('neck_01', 'tail_10', 'forearm_l', 'strut1_01_l')],
                         ['neck', 'chain', 'wing_forearm', 'strut'])
        self.assertEqual(rb.limit_class('forearm_l'), 'forearm')

    def test_toes_are_capsules_of_the_foot_and_stay_above_the_sole(self):
        bones, V, owner, names = self.rig()
        bones = {**bones, 'toe1_01_l': {'head': [0.15, 0.2, 0.05], 'tail': [0.15, 0.1, 0.03], 'parent': 'foot_l'}}
        foot = rb.fit(bones, V, owner, list(bones))['bodies']['foot_l']
        self.assertEqual(len(foot['more']), 1)
        toe = foot['more'][0]
        self.assertGreaterEqual(min(toe['head'][2], toe['tail'][2]) - toe['radius'], float(V[:, 2].min()) + rb.SOLE_GAP - 1e-6)

    def test_a_head_that_is_mostly_mouth_gives_the_jaw_a_body(self):
        bones = {'chest': {'head': [0, 0, .5], 'tail': [0, -.1, .5], 'parent': None}, 'head': {'head': [0, -.1, .5], 'tail': [0, -.7, .5], 'parent': 'chest'},
                 'jaw': {'head': [0, -.3, .4], 'tail': [0, -.7, .28], 'parent': 'head'}}
        V = np.vstack([tube([x, -.1, .55], [x, -.7, .55], .08, seed=i) for i, x in enumerate((.1, -.1))] + [tube([x, -.3, .33], [x, -.7, .25], .04, seed=i) for i, x in enumerate((.1, -.1))])
        owner = np.repeat([1, 2], 400)
        plain = rb.fit(bones, V, owner, list(bones))['bodies']
        self.assertNotIn('jaw', plain)                          # an ordinary jaw follows the head
        self.assertNotIn('more', plain['head'])
        B = rb.fit({**bones, 'masseter_01_l': {'head': [.1, -.3, .5], 'tail': [.1, -.3, .4], 'parent': 'head'}}, V, owner, [*bones, 'masseter_01_l'])['bodies']
        self.assertEqual((B['jaw']['parent'], B['jaw']['hinge']['extend'], len(B['jaw']['more']), len(B['head']['more'])), ('head', 14, 2, 2))
        np.testing.assert_allclose(B['jaw']['hinge']['axis'], [1, 0, 0], atol=1e-4)      # + opens: the flexion side
        for c, x, r in zip(B['jaw']['more'], (.1, -.1), (.04, .04)):
            self.assertAlmostEqual(c['head'][0], x, delta=.015)
            self.assertAlmostEqual(c['radius'], r, delta=.012)

    def test_a_dome_is_a_shell_of_balls_on_the_body_that_carries_it(self):
        bones, V, owner, names = self.rig()
        V, owner = V[V[:, 2] < 0.8], owner[V[:, 2] < 0.8]          # the dome takes the place of the back
        bones = {**bones, 'dome_01': {'head': [0, 0, 0.8], 'tail': [0, 0, 1.3], 'parent': 'spine_01'},
                 'toe_rear_1_l': {'head': [0.15, 0.2, 0.05], 'tail': [0.15, 0.1, 0.03], 'parent': 'foot_l'}}
        rng = np.random.default_rng(1)
        up = rng.normal(size=(4000, 3)); up[:, 2] = abs(up[:, 2])
        skin = np.array([0, 0, 0.8]) + 0.5 * up / np.linalg.norm(up, axis=1)[:, None]
        names = list(bones)
        B = rb.fit(bones, np.vstack([V, skin]), np.r_[owner, [names.index('dome_01')] * len(skin)], names)['bodies']
        self.assertNotIn('dome_01', B)
        self.assertEqual((B['chest']['limits'], B['thigh_l']['hinge']['extend'], B['thigh_l']['friction']), (rb.UNDER_DOME['chest'], 46, rb.LIMB_FRICTION))
        self.assertEqual(len(B['foot_l']['more']), 1)
        balls = B['spine_01']['more']
        self.assertEqual(len(balls), 17)
        at = np.array([np.mean([c['head'], c['tail']], 0) for c in balls]); r = np.array([c['radius'] for c in balls])
        deep = 0.5 - (np.linalg.norm(at - [0, 0, 0.8], axis=1) + r)
        self.assertLess(abs(deep[8:]).max(), 0.01)              # the balls touch the skin from inside
        self.assertGreaterEqual((at[:, 2] - r).min(), V[owner <= 3][:, 2].min() - 1e-4)      # the low round stops at the belly
        gap = (np.linalg.norm(skin[:, None] - at[None], axis=2) - r).min(1)
        self.assertLess(gap[skin[:, 2] > 0.95].max(), 0.06)      # and between them little skin is left outside
        self.assertGreater(B['spine_01']['mass_kg'], 200)

    def test_only_a_biped_gets_slippery_limbs_and_a_loose_tail(self):
        bones = {'pelvis': ([0, 0, 1], [0, -.2, 1], None), 'thigh_l': ([.1, 0, 1], [.1, 0, .5], 'pelvis'), 'tail_01': ([0, 0, 1], [0, .3, 1], 'pelvis')}
        def bodies(extra):
            b = {n: {'head': h, 'tail': t, 'parent': p} for n, (h, t, p) in {**bones, **extra}.items()}
            return rb.fit(b, np.array([[0, 0, 0.0], [0, 0, 1.5]]), np.array([0, 0]), list(b))['bodies']
        biped = bodies({})
        self.assertNotIn('friction', biped['pelvis'])
        self.assertEqual((biped['thigh_l']['friction'], biped['tail_01']['friction']), (rb.LIMB_FRICTION,) * 2)
        self.assertEqual(biped['tail_01']['angular_damping'], rb.TAIL_DAMPING)
        bones.pop('tail_01')
        self.assertNotIn('friction', bodies({'chain_01_01': ([0, 0, 1], [0, .3, 1], 'pelvis')})['thigh_l'])

    def test_a_ringed_body_keeps_its_girth(self):
        names = ['root', 'body_03', 'body_02', 'body_01', *(f'body_{k:02d}' for k in range(4, 13)), 'head', 'jaw', 'tail', 'hooks_top']
        up = {'body_03': 'root', 'body_02': 'body_03', 'body_01': 'body_02', 'body_04': 'body_03', 'head': 'body_01', 'jaw': 'head', 'tail': 'body_12', 'hooks_top': 'tail',
              **{f'body_{k:02d}': f'body_{k - 1:02d}' for k in range(5, 13)}}
        y = {**{f'body_{k:02d}': (0.06 * k, 0.06 * k + 0.06) for k in range(1, 13)}, 'head': (0.06, -0.2), 'jaw': (0.05, -0.18), 'tail': (0.78, 0.84), 'hooks_top': (0.8, 0.85), 'root': (0, 0.1)}
        bones = {n: {'head': [0, y[n][0], 0.1], 'tail': [0, y[n][1], 0.1], 'parent': up.get(n)} for n in names}
        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        V, owner = [], []
        for n in names:
            if n.startswith('body') or n in ('tail', 'head'):
                for s in (0.2, 0.5, 0.8):
                    V.append(np.stack([0.09 * np.cos(a), 0 * a + y[n][0] + s * (y[n][1] - y[n][0]), 0.1 + 0.09 * np.sin(a)], 1))
                    owner += [names.index(n)] * 24
        out = rb.fit(bones, np.vstack(V), np.array(owner), names)
        rings = [n for n in out['bodies'] if n.startswith('body')]
        self.assertEqual(len(rings), 12)
        self.assertNotIn('hooks_top', out['bodies'])
        self.assertEqual(out['bodies']['body_07']['limits'], (24, 24, 12))
        self.assertGreater(min(out['bodies'][n]['radius'] for n in rings), 0.08)
        off = {frozenset(p) for p in out['disable_collision']}
        self.assertIn(frozenset(('body_05', 'body_07')), off)
        self.assertIn(frozenset(('body_02', 'body_04')), off)                       # the two halves meet at the ring that hangs from the root
        self.assertNotIn(frozenset(('body_01', 'body_12')), off)

    def test_leg_joints_are_hinges_about_their_bend_axis(self):
        bones, V, owner, names = self.rig()
        B = rb.fit(bones, V, owner, names)['bodies']
        self.assertNotIn('hinge', B['spine_01'])
        h = B['thigh_l']['hinge']
        # pelvis runs -Y, the thigh runs -Z: bending further turns the thigh about +X (cross of the two)
        self.assertEqual((h['extend'], h['flex']), rb.HINGE['thigh'])
        np.testing.assert_allclose(h['axis'], [1, 0, 0], atol=1e-4)
        # the foot is bent 72 deg from the thigh about -X... its own axis, not the parent's
        f = B['foot_l']['hinge']
        self.assertAlmostEqual(np.linalg.norm(f['axis']), 1.0, places=4)

    def test_a_straight_joint_takes_its_parents_axis(self):
        bones, V, owner, names = self.rig()
        bones['foot_l'] = {'head': [0.15, 0.3, 0.45], 'tail': [0.15, 0.3, 0.1], 'parent': 'thigh_l'}  # in line
        B = rb.fit(bones, V, owner, names)['bodies']
        self.assertEqual(B['foot_l']['hinge']['axis'], B['thigh_l']['hinge']['axis'])

    def test_no_joint_exceeds_the_mass_ratio(self):
        bones, V, owner, names = self.rig()
        B = rb.fit(bones, V, owner, names)['bodies']
        for n, b in B.items():
            if b['parent']:
                hi, lo = sorted((b['mass_kg'], B[b['parent']]['mass_kg']), reverse=True)
                self.assertLessEqual(hi / lo, rb.MAX_MASS_RATIO + 1e-3, n)
            self.assertGreaterEqual(b['mass_kg'], b['volume_mass_kg'])


if __name__ == '__main__':
    unittest.main()
