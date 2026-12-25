"""What must hold for every plant, tried on a sheet that is only described, without pictures."""
import json
import struct
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import climber        # noqa: E402
import ground         # noqa: E402
import mesh as M      # noqa: E402
import sheet          # noqa: E402
import tree           # noqa: E402


def cell(x, y, w, h, metres):
    return {'sheet': 'S', 'rect': [x, y, w, h], 'metres': metres, 'foot': [.5, .98], 'rows': [[.3, .7]] * 9, 'cover': .4}


CELLS = {**{f'grass_{i}': cell(i / 8, 0, 1 / 8, .5, [.15, .6]) for i in range(8)}, 'twig_a': cell(0, .5, .25, .25, [.6, .6]), 'twig_b': cell(.25, .5, .25, .25, [.6, .6]), 'bark': {**cell(0, .9, 1, .1, [2.4, .15]), 'foot': [0, 1]},
         **{f'spruce_{k}': cell(.5, .5, .1, .25, [.3, .6]) for k in 'abc'}, **{f'ivy_{i}': cell(.6, .5, .1, .1, [.11, .11]) for i in range(8)}, 'ivy_mat': cell(.7, .5, .25, .2, [.55, .5]), 'flower_x': cell(.6, .7, .1, .1, [.05, .05]), 'herb_x': cell(.7, .7, .1, .1, [.15, .15])}
PLANTS = {
    'grass': lambda k: ground.grass(CELLS, 1, 60, (.1, .3), .1, heads=4, much=k),
    'flower': lambda k: ground.flower(CELLS, 1, ('x',), 8, (.2, .4), leaf=('herb_x',), leaves=9, grass_=10, much=k),
    'rosette': lambda k: ground.rosette(CELLS, 1, ('herb_x',), 12, (.8, 1.2), much=k),
    'fallen': lambda k: ground.fallen(CELLS, 1, ('herb_x',), 40, much=k),
    'tree': lambda k: tree.grown(CELLS, k, 3, ('twig_a', 'twig_b'), tall=5., radius=1.6, low=1.2, gap=.5, step=.2, bark=.6, base=.09),
    'bush': lambda k: tree.grown(CELLS, k, 3, ('twig_a',), tall=2., radius=1., low=.2, form=tree.BUSH, stems=4, foot=.1, lean=.3, gap=.35, step=.15),
    'spruce': lambda k: tree.spruce(CELLS, k, 1, tall=5., radius=1.4, whorl=.4),
    'ivy': lambda k: climber.wall(CELLS, 1, much=k),
    'hanging': lambda k: climber.hanging(CELLS, 1, much=k),
}


class Plants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {name: [M.whole(grow(k)) for k in (1, .45, .18)] for name, grow in PLANTS.items()}

    def test_lighter_levels_are_lighter(self):
        for name, (a, b, c) in self.levels.items():
            with self.subTest(name):
                self.assertGreater(len(a['f']), 1.5 * len(b['f']))
                self.assertGreater(len(b['f']), 1.2 * len(c['f']))

    def test_a_lighter_level_keeps_the_size(self):
        for name, (a, b, _c) in self.levels.items():
            with self.subTest(name):
                k = 0 if name == 'fallen' else 2                             # leaves on the ground have no height to keep
                self.assertTrue(.55 < np.ptp(b['v'], 0)[k] / np.ptp(a['v'], 0)[k] < 1.5)

    def test_every_value_is_in_its_range(self):
        for name, levels in self.levels.items():
            for p in levels:
                with self.subTest(name):
                    self.assertTrue(np.allclose(np.linalg.norm(p['n'], axis=1), 1, atol=1e-3))
                    for k in ('grey', 'sway', 'leaf'):
                        self.assertTrue(-1e-6 <= p[k].min() and p[k].max() <= 1 + 1e-6, f'{k} {p[k].min()} {p[k].max()}')

    def test_the_foot_stands_still_and_in_the_ground(self):
        for name in ('grass', 'flower', 'tree', 'bush', 'spruce'):
            p = self.levels[name][0]
            low = p['v'][:, 2] < .001
            with self.subTest(name):
                self.assertTrue(low.any())
                self.assertLess(p['sway'][low, 0].max(), .05)

    def test_nothing_bends_through_the_ground(self):
        for name in ('grass', 'flower', 'rosette', 'fallen'):
            for p in self.levels[name]:
                with self.subTest(name):
                    self.assertGreaterEqual(p['v'][p['sway'][:, 0] > .03, 2].min(initial=0.), 0)

    def test_ivy_stays_out_of_the_wall(self):
        self.assertLess(self.levels['ivy'][0]['v'][:, 1].max(), 0)

    def test_the_same_seed_grows_the_same_plant(self):
        self.assertTrue(np.array_equal(PLANTS['bush'](1)['v'], PLANTS['bush'](1)['v']))

    def test_a_tree_has_the_foot_it_was_asked_for(self):
        R = np.random.default_rng(1)
        stem = np.c_[np.zeros(8), np.zeros(8), np.arange(8) * .2]
        pos, parent = tree.colonise(R, stem, R.uniform((-1, -1, 1.5), (1, 1, 4), (150, 3)), .2, 3., .3)
        parent[:8] = np.arange(8) - 1
        wood = tree.Wood(pos, parent, 0, base=.12)
        self.assertAlmostEqual(wood.r[0], .12, delta=.02)
        self.assertTrue((wood.r[1:] <= wood.r[parent[1:]]).all())
        self.assertEqual(sum(1 for line in wood.chains() if line[0] == 0 and line[1] == 1), 1)

    def test_a_plant_has_the_size_and_the_foot_of_its_recipe(self):
        for stems, base, foot in ((1, .11, .11), (4, None, .03)):
            with self.subTest(stems):
                p = tree.grown(CELLS, 1, 3, ('twig_a',), tall=4., radius=1.2, low=1., stems=stems, foot=.1 * (stems > 1), lean=.2, gap=.4, step=.18, bark=.6, base=base)
                wide, deep, high = np.ptp(p['v'], 0)
                self.assertTrue(max(wide, deep) < 2 * 1.2 * 1.3 + 1.6 and 3.4 < high < 5.4, f'{wide:.1f} {deep:.1f} {high:.1f}')
                wood = tree._grown.__wrapped__(3, 4., (1.2, 1., 4., tree.EGG), .1 * (stems > 1), .4, .18, stems, ('twig_a',), (.9, 1.25), 1., .35, .004, .2, 2.2, 2.35, 0., base)[0]
                self.assertAlmostEqual(wood.r.max(), foot, delta=.03)

    def test_cards_stay_clear_of_the_neighbour(self):
        c = cell(.25, .25, .25, .25, [1., 1.])
        c['rows'] = [[0, 1]] * 9
        p = M.cards(c, [(0, 0, 0)], [np.eye(3)], 1.)
        self.assertGreater(p['uv'].min(), .25 + .002)
        self.assertLess(p['uv'].max(), .5 - .002)

    def test_light_through_a_petal_keeps_its_colour(self):
        white, blue, leaf, old = sheet.shone_through(np.array([[.9, .9, .88], [.25, .35, .8], [.25, .45, .15], [.8, .45, .1]]))
        self.assertLess(np.ptp(white), .1)
        self.assertGreater(blue[2], 1.8 * blue[1])
        self.assertLess(leaf[2] / leaf[1], .5 * .15 / .45 * 1.6)             # yellower than the leaf is
        self.assertGreater(old[0], old[1])

    def test_glb_holds_the_back_of_every_leaf(self):
        out = HERE / '_test.glb'
        files = [HERE / f'_test_{k}.png' for k in ('BaseColor', 'Normal', 'ORM')]
        try:
            for f in files:
                cv2.imwrite(str(f), np.full((8, 8, 4 if 'Base' in f.name else 3), 128, np.uint8))
            p = M.whole(PLANTS['rosette'](1))
            M.glb(out, {'one': p}, [{'name': 'leaf', 'BaseColor': files[0], 'Normal': files[1], 'ORM': files[2], 'cut': True}], [('one', [(0, 0, 0, 0, 1), (1, 2, 0, 1.5, 2)])], extras={'meadow': 1})
            raw = out.read_bytes()
            doc = json.loads(raw[20:20 + struct.unpack_from('<I', raw, 12)[0]])
            self.assertEqual(len(raw), struct.unpack_from('<I', raw, 8)[0])
            self.assertEqual(doc['accessors'][doc['meshes'][0]['primitives'][0]['indices']]['count'], 6 * len(p['f']))
            self.assertNotIn('doubleSided', doc['materials'][0])
            self.assertEqual(doc['accessors'][doc['nodes'][0]['extensions']['EXT_mesh_gpu_instancing']['attributes']['TRANSLATION']]['count'], 2)
            self.assertEqual(doc['materials'][0]['extras'], {'leaf': 1})
            there = [(0, 0, 0, 0, 1)]                                        # two levels of one plant in a scene: one piece with both of them
            M.glb(out, {'one/0': p, 'one/1': p, 'land': p}, [{'name': 'leaf', 'BaseColor': files[0], 'Normal': files[1], 'ORM': files[2], 'cut': True, 'leaf': .4}],
                  [('one/0', there, 'one'), ('land', there), ('one/1', there, 'one')])
            raw = out.read_bytes()
            doc = json.loads(raw[20:20 + struct.unpack_from('<I', raw, 12)[0]])
            tops = [doc['nodes'][i] for i in doc['scenes'][0]['nodes']]
            self.assertEqual([n['name'] for n in tops], ['one', 'land'])
            self.assertEqual([doc['nodes'][i]['name'] for i in tops[0]['children']], ['one/0', 'one/1'])
            self.assertEqual(doc['materials'][0]['extras'], {'leaf': .4})
        finally:
            for f in (out, *files):
                f.unlink(missing_ok=True)
            for f in M.CACHE.glob('_test_*'):
                f.unlink()


if __name__ == '__main__':
    unittest.main()
