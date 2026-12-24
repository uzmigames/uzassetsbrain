"""Tools/mesh-venv/Scripts/python.exe -m unittest discover -s Pipeline/environment/tests"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'level'))
import settle  # noqa: E402
import settled  # noqa: E402


def box(x, y, z, at=(0, 0, 0)):
    """A box with the middle of its foot at `at`."""
    v = np.array([(a * x / 2, b * y / 2, c * z) for c in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float) + at
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)]
    for i in range(4):
        j = (i + 1) % 4
        f += [(i, j, j + 4), (i, j + 4, i + 4)]
    return v, np.array(f)


def join(*parts):
    n = np.cumsum([0, *(len(v) for v, _ in parts)])
    return np.concatenate([v for v, _ in parts]), np.concatenate([f + k for (_, f), k in zip(parts, n)])


FORMS = {
    'crate': box(.6, .6, .6), 'raised': box(.6, .6, .6, (0, 0, .19)), 'floor': box(4, 4, .1), 'post': box(.2, .2, 3), 'beam': box(3, .2, .2), 'shingle': box(1., 1., .05),
    'table': join(box(2, 1, .05, (0, 0, .7)), *(box(.08, .08, .7, (a * .9, b * .4, 0)) for a in (-1, 1) for b in (-1, 1))),
    'lantern': box(.2, .2, .4), 'hook': join(box(.05, .014, .12, (0, .005, -.06)), box(.015, .2, .015, (0, .1, .03))), 'herbs': box(.2, .2, .5), 'rack': box(1, .1, 1)}
HOW = {'floor': 'fixed', 'post': 'fixed', 'beam': 'fixed', 'crate': 'rest', 'raised': 'root', 'lantern': 'hook', 'herbs': 'hang', 'rack': 'wall', 'shingle': 'lay'}
flat = lambda x, y: np.zeros(np.shape(x))                                   # noqa: E731


def row(x, y, z, q=(1, 0, 0, 0)):
    return [x, y, z, *q, 1, 1, 1]


def run(*rows, ground=flat, **more):
    return settle.settle(list(rows), FORMS.get, ground, HOW.get, ('hook', .19, .045), **more)


class Settle(unittest.TestCase):
    def test_down_to_the_ground_and_up_out_of_it(self):
        for z in (.2, -.1):
            rows, faults, _ = run(('crate', row(0, 0, z)))
            self.assertAlmostEqual(rows[0][1][2], 0, delta=.012)
            self.assertFalse(faults)

    def test_a_piece_whose_foot_is_not_at_its_origin(self):
        rows, _, _ = run(('raised', row(0, 0, 0)))
        self.assertAlmostEqual(rows[0][1][2], -.19, delta=.03)

    def test_on_the_table_and_not_on_the_floor(self):
        rows, faults, _ = run(('table', row(0, 0, .05)), ('crate', row(.3, 0, .85)))
        self.assertAlmostEqual(rows[1][1][2], .75, delta=.03)
        self.assertFalse(faults)

    def test_follows_a_slope(self):
        rows, _, _ = run(('crate', row(0, 0, .3)), ground=lambda x, y: np.asarray(x) * .2)
        up = settle.turn(np.array(rows[0][1][3:7]), np.array([0, 0, 1.]))
        self.assertAlmostEqual(-up[0] / up[2], .2, delta=.02)

    def test_a_neighbour_is_no_floor(self):
        rows, _, _ = run(('floor', row(0, 0, -.1)), ('crate', row(0, 0, .02)), ('crate', row(.55, 0, .02)))
        self.assertLess(max(r[2] for _, r in rows[1:]), .02)

    def test_half_over_an_edge_is_named(self):
        _, faults, _ = run(('crate', row(-.05, 0, 0)), ground=lambda x, y: np.where(np.asarray(x) < 0, 0., -2.))
        self.assertIn('over an edge', faults[0][3])

    def test_under_a_beam(self):
        rows, faults, _ = run(('post', row(0, 0, 0)), ('beam', row(1.4, 0, 2.8)), ('herbs', row(1.4, 0, 2.1)))
        self.assertAlmostEqual(rows[2][1][2] + .5, 2.8, delta=.02)
        self.assertFalse(faults)

    def test_a_lantern_gets_a_hook_on_the_post(self):
        rows, faults, _ = run(('post', row(0, 0, 0)), ('lantern', row(.35, 0, 1.6)))
        self.assertEqual(rows[-1][0], 'hook')
        self.assertAlmostEqual(rows[-1][1][0], .1, delta=.01)
        self.assertAlmostEqual(rows[1][1][0], .1 + .19, delta=.02)
        self.assertFalse(faults)

    def test_shingles_lie_on_the_beams(self):
        q = (np.cos(np.radians(20)), np.sin(np.radians(20)), 0, 0)           # a roof of 40 degrees
        out = settle.turn(np.array(q), np.array([0, 0, 1.]))
        rows, faults, _ = run(('floor', row(0, 0, 0, q)), ('shingle', row(*(out * .22), q)))
        self.assertAlmostEqual(np.array(rows[1][1][:3]) @ out, .1, delta=.02)

    def test_a_small_gap_in_carpentry_is_closed_and_a_large_one_named(self):
        rows, faults, _ = run(('post', row(0, 0, 0)), ('beam', row(0, 0, 3.08)))
        self.assertFalse(faults)
        rows, faults, _ = run(('post', row(0, 0, 0)), ('beam', row(0, 0, 3.6)))
        self.assertEqual([f[1] for f in faults], ['beam'])

    def test_what_stands_beside_is_not_given_back(self):
        rows, faults, _ = run(('crate', row(0, 0, .2)), beside=[('floor', row(0, 0, 0))])
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0][1][2], .1, delta=.015)

    def test_a_plan_keeps_its_form_and_names_its_faults(self):
        def put(mesh, x, y, z):
            return {'mesh': mesh, 'loc': [x, y, z], 'rot': [1, 0, 0, 0], 'scale': [1, 1, 1], 'group': 'things'}
        plan = {'blocks': {'Hall': {'lights': [1], 'placements': [put('post', 0, 0, 0), put('lantern', .35, 0, 1.6), put('crate', 1, 1, .2)]}, 'Yard': {'placements': [put('post', 0, 0, 0), put('beam', 0, 0, 3.6)]}},
                'instances': [{'name': 'Hall 1', 'block': 'Hall', 'at': [0, 0, 0]}], 'ground': 0}
        table = {'fixed': ['post', 'beam'], 'ways': {'lantern': 'hook'}, 'hook': ['hook', .19, .045]}
        kept, settled.shapes = settled.shapes, lambda home: FORMS.get
        try:
            out, faults, far = settled.settled(Path(), plan, table)
        finally:
            settled.shapes = kept
        hall = out['blocks']['Hall']
        self.assertEqual([p['mesh'] for p in hall['placements']], ['post', 'lantern', 'crate', 'hook'])
        self.assertEqual([p['group'] for p in hall['placements']], ['things'] * 3 + ['hooks'])
        self.assertAlmostEqual(hall['placements'][2]['loc'][2], 0, delta=.012)
        self.assertEqual((hall['lights'], out['instances'], out['ground'], far), ([1], plan['instances'], 0, 2))
        self.assertEqual([f[:2] for f in faults], [('Yard', 'beam')])
        self.assertEqual(plan['blocks']['Hall']['placements'][2]['loc'], [1, 1, .2])


if __name__ == '__main__':
    unittest.main()
