"""The check of legs and hands: a tube fails, a leg passes, what cannot be measured fails."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'Tools/uv-relax-lib'), str(ROOT / 'Pipeline/creature')]
import numpy as np

import body_check as bc
import body_form as bf

J = {'thigh_l': [.10, 0, .90], 'calf_l': [.10, 0, .48], 'foot_l': [.10, 0, .06], 'ball_l': [.10, -.13, .01]}


def tube(rows, n=96):
    """A left leg out of rows (height, half width, front, back) as a closed skin."""
    rows = np.array(rows, float)
    z = np.linspace(rows[0, 0], rows[-1, 0], 160)
    w, f, b = (np.interp(z, rows[:, 0], rows[:, k]) for k in (1, 2, 3))
    a = np.arange(n) / n * 2 * np.pi
    deep = np.where(np.sin(a) > 0, b[:, None], f[:, None])          # back is +y
    V = np.stack([.10 + w[:, None] * np.cos(a), deep * np.sin(a), np.broadcast_to(z[:, None], (len(z), n))], -1).reshape(-1, 3)
    i = np.arange(len(z) - 1)[:, None] * n + np.arange(n)
    r = np.arange(len(z) - 1)[:, None] * n + (np.arange(n) + 1) % n
    T = np.concatenate([np.stack([i, r, r + n], -1).reshape(-1, 3), np.stack([i, r + n, i + n], -1).reshape(-1, 3)])
    return bf.Body(V, T, {k: np.array(p, float) for k, p in J.items()})


PIPE = tube([(.03, .055, .055, .055), (.95, .055, .055, .055)])
LEG = tube([(.03, .034, .036, .040), (.13, .029, .030, .036), (.20, .034, .036, .048), (.30, .050, .040, .075), (.345, .057, .041, .083), (.40, .053, .041, .072), (.435, .049, .044, .060), (.455, .050, .060, .056),
            (.48, .054, .068, .055), (.52, .056, .070, .056), (.60, .066, .083, .062), (.69, .079, .103, .069), (.80, .088, .096, .080), (.95, .092, .096, .090)])


def failed(rows):
    return {r['key'] for r in rows if r['ok'] is False}


class SectionCase(unittest.TestCase):
    def test_girth_width_and_depth_of_a_known_oval(self):
        b = tube([(.03, .04, .06, .06), (.95, .04, .06, .06)])
        q = bf.leg(b)['rows'][20]
        self.assertAlmostEqual(q['width'], .08, 3)
        self.assertAlmostEqual(q['depth'], .12, 3)
        self.assertAlmostEqual(q['girth'], .3173, 2)          # Ramanujan for 4 and 6 cm

    def test_leather_is_taken_off(self):
        a, b = bf.leg(PIPE)['rows'][20], bf.leg(PIPE, cloth=.002)['rows'][20]
        self.assertAlmostEqual(a['width'] - b['width'], .004, 6)
        self.assertAlmostEqual(a['girth'] - b['girth'], 2 * np.pi * .002, 6)


class LegCase(unittest.TestCase):
    def rows(self, body, **k):
        return bc.judge('leg', bc.leg_numbers(body)[1], 'man', **k)

    def test_a_stovepipe_fails_where_a_leg_is_a_leg(self):
        self.assertTrue({'calf_over_ankle', 'thigh_over_knee', 'calf_back', 'thigh_front', 'cap_step'} <= failed(self.rows(PIPE)))

    def test_a_leg_passes(self):
        self.assertEqual(failed(self.rows(LEG)), set())

    def test_the_other_side_gives_the_same(self):
        right = bf.Body(LEG.V * [-1, 1, 1], LEG.T[:, ::-1], {k[:-1] + 'r': p * [-1, 1, 1] for k, p in LEG.J.items()})
        a, b = bc.leg_numbers(LEG)[1], bc.leg_numbers(right.flipped())[1]
        for k in a:
            self.assertAlmostEqual(a[k], b[k], 5, k)

    def test_what_lies_under_a_boot_is_shown_and_not_judged(self):
        rows = {r['key']: r for r in self.rows(PIPE, covered=(1.4, 2))}
        self.assertIsNone(rows['ankle_girth']['ok'])
        self.assertEqual(rows['ankle_girth']['note'], 'covered')
        self.assertIs(rows['cap_step']['ok'], False)

    def test_what_cannot_be_measured_fails(self):
        self.assertIs(bc.judge('leg', {}, 'man')[0]['ok'], False)

    def test_a_style_only_widens(self):
        g = json.loads(bc.GUIDE.read_text(encoding='utf8'))
        plain, hero = ({r['key']: r for r in bc.judge('leg', {'calf_girth': 52}, 'man', s, guide=g)} for s in ('normal', 'hero'))
        self.assertIs(plain['calf_girth']['ok'], False)
        self.assertIs(hero['calf_girth']['ok'], True)


if __name__ == '__main__':
    unittest.main()
