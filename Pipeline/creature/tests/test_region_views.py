"""region_views.py: the regions of a high from the cameras of a table. Run: python -m unittest discover -s Pipeline/creature/tests"""
import contextlib
import functools
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import eyes  # noqa: E402
import region_views  # noqa: E402

# a block of 1 x 1 x 2 m on the ground, two triangles a side: front (-Y), back, left (+X), right, bottom, top
CO = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (0, 2)], float)
TRI = np.array([[0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [4, 6, 7], [4, 7, 5], [0, 1, 3], [0, 3, 2], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
LABELS = np.array([0, 1, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1])        # the front is cut along its diagonal
LEGEND = {'layers': [{'rgb': [230, 150, 140], 'colour': 'salmon', 'material': 'Skin'}, {'rgb': [40, 5, 110], 'colour': 'blue', 'material': 'Char'}, {'rgb': [0, 220, 230], 'colour': 'cyan', 'material': 'Eye'}]}
FLAT = np.array([layer['rgb'] for layer in LEGEND['layers']], np.uint8)
VIEWS = {'front': [0, 0, 3, 0, 0, 1], 'back': [180, 0, 3, 0, 0, 1], 'close': [0, 0, .5, 0, 0, 1]}


def draw(name, labels, tri):
    return region_views.pictures(CO, eyes.smooth(CO, tri), tri, labels, FLAT, region_views.cameras(VIEWS)[name])


@functools.cache
def drawn(name):
    return draw(name, LABELS, TRI)


def colours(image):
    return {tuple(int(x) for x in c) for c in np.unique(image.reshape(-1, 3), axis=0)}


class Pictures(unittest.TestCase):
    def test_flat_colours_are_those_of_the_legend_and_nothing_between(self):
        _, ids, _ = drawn('front')
        self.assertEqual(ids.shape, (1254, 1254, 3))
        self.assertEqual(colours(ids), {(0, 0, 0), (230, 150, 140), (40, 5, 110)})
        self.assertEqual(colours(drawn('back')[1]), {(0, 0, 0), (0, 220, 230)})

    def test_the_block_stands_where_the_camera_sees_it(self):
        rows, columns = np.nonzero(drawn('front')[1].any(2))
        self.assertEqual((columns.min(), columns.max()), (418, 835))          # 1 of 3 metres, in the middle
        self.assertEqual((rows.min(), rows.max()), (209, 1044))
        _, ids, _ = drawn('front')
        self.assertEqual(tuple(ids[1000, 800]), (230, 150, 140))               # below the diagonal
        self.assertEqual(tuple(ids[250, 450]), (40, 5, 110))

    def test_a_side_far_larger_than_the_picture_fills_it(self):
        clay, ids, _ = drawn('close')
        self.assertEqual(colours(ids), {(230, 150, 140), (40, 5, 110)})
        self.assertGreater(clay.min(), 60)

    def test_clay_is_grey_and_the_lit_picture_keeps_the_colours_apart(self):
        clay, ids, lit = drawn('front')
        self.assertTrue((clay == clay[..., :1]).all())
        skin, char = lit[1000, 800].astype(int), lit[250, 450].astype(int)
        self.assertGreater(skin[0], skin[2])
        self.assertGreater(char[2], char[0])
        self.assertFalse(lit[0].any())

    def test_faults_show_at_their_place(self):
        whole = drawn('front')[1]
        wrong = LABELS.copy()
        wrong[1] = 2
        changed = (draw('front', wrong, TRI)[1] != whole).any(2)
        self.assertTrue((changed == (whole == FLAT[1]).all(2)).all())
        hole = draw('front', LABELS[1:], TRI[1:])[1]                           # the back is seen through it, from inside
        self.assertTrue(((hole != whole).any(2) == (whole == FLAT[0]).all(2)).all())
        self.assertIn((0, 220, 230), colours(hole))


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=HERE.parent, prefix='.region-')
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        np.savez(self.dir / 'source.npz', V=CO.astype(np.float32), T=TRI)
        (self.dir / 'legend.json').write_text(json.dumps(LEGEND))
        (self.dir / 'views.json').write_text(json.dumps({'views': VIEWS}))
        np.save(self.dir / 'labels.npy', LABELS)

    def run_it(self, mode, high='source.npz'):
        said = io.StringIO()
        with mock.patch.object(sys, 'argv', ['x', str(self.dir / high), str(self.dir / 'legend.json'), str(self.dir / 'views.json'), str(self.dir), mode]), contextlib.redirect_stdout(said):
            region_views.main()
        return said.getvalue().strip()

    def test_both_steps(self):
        self.assertEqual(self.run_it('export'), 'EXPORT 8 12')
        z = np.load(self.dir / 'high.npz')
        self.assertTrue((z['V'] == CO).all() and (z['T'] == TRI).all())
        self.assertEqual(self.run_it('views'), 'LABEL VIEWS 3')
        for name in VIEWS:
            for path in (f'views/{name}.png', f'id-views/{name}.png', f'labels-{name}.png'):
                self.assertEqual(cv2.imread(str(self.dir / path)).shape, (1254, 1254, 3))
        self.assertEqual(colours(cv2.imread(str(self.dir / 'id-views/back.png'))[..., ::-1]), {(0, 0, 0), (0, 220, 230)})
        spec, cameras = (json.loads((self.dir / f).read_text()) for f in ('spec.json', 'views/cameras.json'))
        self.assertEqual((spec['object'], spec['materials']), ('source', {'salmon': 'Skin', 'blue': 'Char', 'cyan': 'Eye'}))
        self.assertEqual([v['camera'] for v in spec['views']], list(VIEWS))
        front = cameras['views']['front']
        self.assertEqual((cameras['schema'], front['ortho_scale'], front['resolution']), ('part-views-v1', 3, 1254))
        self.assertTrue(np.allclose([front['location'], front['forward'], front['up'], front['right']], [[0, -20, 1], [0, 1, 0], [0, 0, 1], [1, 0, 0]]))
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith('.')], [])

    def test_a_glb_is_whole_again(self):
        doc, blob = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}]}, bytearray()
        apart = CO[TRI.ravel()][:, [0, 2, 1]] * [1, 1, -1]                      # every corner a point of its own, +Y up
        doc['meshes'] = [{'primitives': [{'attributes': {'POSITION': eyes.store(doc, blob, apart, 'VEC3')}, 'indices': eyes.store(doc, blob, np.arange(36), 'SCALAR')}]}]
        eyes.save(self.dir / 'source.glb', doc, blob)
        _, v, t = region_views.read(self.dir / 'source.glb', self.dir)
        self.assertEqual((len(v), len(t)), (8, 12))
        self.assertTrue(np.allclose(v[t], CO[TRI]))

    def test_refused(self):
        np.save(self.dir / 'labels.npy', LABELS[:-1])
        with self.assertRaises(SystemExit):
            self.run_it('views')
        with self.assertRaises(SystemExit):
            self.run_it('look')


if __name__ == '__main__':
    unittest.main()
