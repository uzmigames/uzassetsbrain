"""The check pictures by UzCatalog: the frame, the GLB and what the bake and the paint ask for. No UzCatalog, Blender or UzPainter runs here."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[1]
SCRATCH = HERE.parents[1] / '_tmp'
sys.path.insert(0, str(HERE))
import check_views as views  # noqa: E402


def quad():
    """A square of 1 m that looks to the front (-Y), one face with four corners, as import.fbx gives it."""
    return {'positions': np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1.]]), 'corners': np.arange(4, dtype=np.uint32), 'face_sizes': np.array([4], np.uint32),
            'corner_normals': np.tile([0, -1., 0], (4, 1)), 'corner_tangents': np.tile([1., 0, 0, 1], (4, 1)), 'uv': [{'name': 'UVMap', 'values': np.array([[0, 0], [1, 0], [1, 1], [0, 1.]])}]}


def read(path):
    """The JSON of a GLB and a function that gives one of its accessors."""
    raw = path.read_bytes()
    size, = struct.unpack('<I', raw[12:16])
    doc, block = json.loads(raw[20:20 + size]), raw[28 + size:]

    def values(i):
        a = doc['accessors'][i]
        v = doc['bufferViews'][a['bufferView']]
        return np.frombuffer(block[v['byteOffset']:v['byteOffset'] + v['byteLength']], '<u4' if a['componentType'] == 5125 else '<f4').reshape(a['count'], -1)
    return raw, doc, values, block


class Views(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def test_frame(self):
        box = np.array([-1., -1, 0]), np.array([1., 1, 4])
        seen = [float(v) for v in views.seen_from([90, 10, [1, 2, 3], .5], box).split(',')]
        np.testing.assert_allclose(seen, [1, 3, -2, 90, 10, .25 * 1.2 / .3152988], rtol=1e-5)
        whole = [float(v) for v in views.seen_from([0, 0, None, None], box).split(',')]
        np.testing.assert_allclose(whole, [0, 2, 0, 0, 0, 2.2 * 1.2 / .3152988], rtol=1e-5, atol=1e-9)
        wide = [float(v) for v in views.seen_from([0, 0, None, 2.], box, across=2.).split(',')]
        self.assertAlmostEqual(wide[5], .5 * 1.2 / .3152988, 4)

    def test_faces_with_more_sides(self):
        self.assertEqual(views.fan(np.array([4, 3, 5])).tolist(), [0, 1, 2, 0, 2, 3, 4, 5, 6, 7, 8, 9, 7, 9, 10, 7, 10, 11])

    def test_glb_of_a_baked_low(self):
        for name, value in (('n', np.full((2, 2, 3), 32768, np.uint16)), ('a', np.full((2, 2), 32768, np.uint16))):
            cv2.imwrite(str(self.dir / f'{name}.png'), value)
        out = views.Draw(self.dir).glb('low', quad(), *views.clay({'Normal': self.dir / 'n.png', 'AO': self.dir / 'a.png'}))
        raw, doc, values, block = read(out)
        self.assertEqual(struct.unpack('<4sII', raw[:12]), (b'glTF', 2, len(raw)))
        primitive = doc['meshes'][0]['primitives'][0]
        at, index = values(primitive['attributes']['POSITION']), values(primitive['indices']).ravel()
        area = np.linalg.norm(np.cross(at[index[1::3]] - at[index[::3]], at[index[2::3]] - at[index[::3]]), axis=1) / 2
        self.assertAlmostEqual(float(area.sum()), 1, 5)                       # the far triangle has no area
        self.assertGreater(float(np.abs(at).max()), 50)                       # and lies far off
        np.testing.assert_allclose(values(primitive['attributes']['NORMAL'])[:4], np.tile([0, 0, 1], (4, 1)))
        corner = {tuple(p): tuple(t) for p, t in zip(at[:4].round(5).tolist(), values(primitive['attributes']['TEXCOORD_0'])[:4].tolist())}
        self.assertEqual(corner[(0, 1, 0)], (0, 0))                           # V runs down in glTF
        material = doc['materials'][0]
        image = lambda t: cv2.imdecode(np.frombuffer(block[(v := doc['bufferViews'][doc['images'][t['index']]['bufferView']])['byteOffset']:][:v['byteLength']], np.uint8), -1)   # noqa: E731
        self.assertEqual(int(image(material['normalTexture']).flat[0]), 128)
        self.assertEqual(int(image(material['pbrMetallicRoughness']['baseColorTexture']).flat[0]), 188)   # half the light, written as sRGB

    def test_the_pairs_of_a_bake(self):
        table, calls = {'front': [0, 4, None, None], 'close-hand': [80, 0, [1, 0, 1], .5]}, []
        (self.dir / 'VIEWS.json').write_text(json.dumps(table), encoding='utf-8')
        for k in ('Normal', 'AO'):
            cv2.imwrite(str(self.dir / f'X_Body_{k}.png'), np.full((2, 2), 128, np.uint8))

        def run(argv, what):
            given = dict(zip(argv[1::2], argv[2::2]))
            calls.append((Path(given['--model']).name, given['--from'], given['--size']))
            Path(given['--screenshot']).touch()
        turn = mock.patch.multiple(views.gpu_turn, take=lambda: calls.append('take'), give=lambda: calls.append('give'))
        with mock.patch.object(views, 'document', lambda path, work: quad()), mock.patch.object(views.fbx, 'run', run), turn:
            views.bake_pairs('H.fbx', 'L.fbx', self.dir / 'X_Body', self.dir / 'VIEWS.json', self.dir / 'views')
        self.assertEqual((calls[0], calls[-1], len(calls)), ('take', 'give', 6))                       # one turn on the card for the set
        for high, low in (calls[1:3], calls[3:5]):
            self.assertEqual((high[0], low[0], high[1:]), ('high.glb', 'low.glb', low[1:]))            # the same frame for both
        self.assertEqual(sorted(f.name for f in (self.dir / 'views').iterdir()), sorted(f'{k}-{w}.png' for k in table for w in ('high', 'low')))   # and nothing else stays


    def test_a_view_without_a_centre_holds_the_outline(self):
        at = np.array([[0, 0, 0], [4., 0, 0], [0, 1, 1]])
        azimuth, elevation, centre, width = views.framed([0, 0, None, None], at, 2.)
        self.assertEqual((azimuth, elevation), (0, 0))
        self.assertAlmostEqual(width, 4 * 1.05)                                                        # 4 wide, 1 high in a picture twice as wide as high
        np.testing.assert_allclose(centre, [2, .5, .5])
        self.assertAlmostEqual(views.framed([90, 0, None, None], at, 2.)[3], 2 * 1.05)                 # from the side the height rules
        self.assertEqual(views.framed([0, 0, None, 9.], at, 2.)[3], 9.)
        self.assertEqual(views.framed([5, 6, [1, 2, 3], .5], at, 2.), [5, 6, [1, 2, 3], .5])

    def test_a_picture_goes_onto_the_ground_of_the_standard(self):
        dark, model = (40, 38, 37), (10, 60, 200)
        for name, colour in (('picture', model), ('shape', (255, 255, 255))):
            a = np.full((80, 120, 3), dark, np.uint8)
            a[20:60, 40:80] = colour
            cv2.imwrite(str(self.dir / f'{name}.png'), a)
        out = views.settled(self.dir / 'picture.png', self.dir / 'shape.png', 60, 40)
        self.assertEqual(out.shape, (40, 60, 3))
        self.assertEqual(out[20, 30].tolist(), list(model))
        np.testing.assert_allclose(out[:, 0], views.ground(60, 40)[:, 0], atol=.51)
        np.testing.assert_allclose(views.ground(4, 1001)[[0, 500, 1000], 0], [[150, 145, 144], [148, 142, 141], [169, 164, 163]], atol=.05)
        cv2.imwrite(str(self.dir / 'full.png'), np.full((80, 120, 3), 255, np.uint8))                  # a close look without any ground in it
        cv2.imwrite(str(self.dir / 'plain.png'), np.full((80, 120, 3), model, np.uint8))
        self.assertTrue((views.settled(self.dir / 'plain.png', self.dir / 'full.png', 60, 40) == model).all())

    def test_what_is_transparent_in_a_map_is_black(self):
        a = np.full((2, 2, 4), 200, np.uint8)
        a[0, :, 3], a[1, :, 3] = 0, 255
        cv2.imwrite(str(self.dir / 'a.png'), a)
        cv2.imwrite(str(self.dir / 'b.png'), a[..., :3])
        out = cv2.imdecode(np.frombuffer(views.colours(self.dir / 'a.png'), np.uint8), cv2.IMREAD_UNCHANGED)
        self.assertEqual((out.shape, out[0, 0].tolist(), out[1, 1].tolist()), ((2, 2, 3), [0] * 3, [200] * 3))
        self.assertEqual(views.colours(self.dir / 'b.png'), (self.dir / 'b.png').read_bytes())

    def test_the_pictures_of_a_paint(self):
        table, calls, glbs = {'front': [0, 4, None, None], 'close-hand': [80, 0, [1, 0, 1], .5], 'back': [180, 4, None, None]}, [], {}
        (self.dir / 'VIEWS.json').write_text(json.dumps(table), encoding='utf-8')
        maps = self.dir / 'maps'
        maps.mkdir()
        for k in ('BaseColor', 'ORM', 'Normal'):
            cv2.imwrite(str(maps / f'Body_{k}.png'), np.full((2, 2, 3), 128, np.uint8))

        def run(argv, what):
            given = dict(zip(argv[1::2], argv[2::2]))
            model = Path(given['--model'])
            glbs[model.stem] = read(model)[1]
            calls.append((model.stem, given['--from'], given['--size']))
            cv2.imwrite(str(given['--screenshot']), np.full((144, 200, 3), 255, np.uint8))
        turn = mock.patch.multiple(views.gpu_turn, take=lambda: calls.append('take'), give=lambda: calls.append('give'))
        draw = lambda names=(): views.painted('L.fbx', maps, self.dir / 'VIEWS.json', self.dir / 'look', 100, names)   # noqa: E731
        with mock.patch.object(views, 'document', lambda path, work: quad()), mock.patch.object(views.fbx, 'run', run), turn:
            with self.assertRaisesRegex(SystemExit, 'Emissive'):
                draw()
            cv2.imwrite(str(maps / 'Body_Emissive.png'), np.zeros((2, 2, 3), np.uint8))
            with self.assertRaisesRegex(SystemExit, 'not in the table'):
                draw(['side'])
            made = draw(['close-hand', 'front'])
        self.assertEqual(made, ['board-front.png', 'basecolor-front.png', 'close-hand.png'])           # in the order of the table, a close look only lit
        self.assertEqual(sorted(made), sorted(f.name for f in (self.dir / 'look').iterdir()))          # and nothing else stays
        self.assertEqual([c if isinstance(c, str) else c[0] for c in calls], ['take', 'board', 'basecolor', 'shape', 'board', 'shape', 'give'])
        self.assertEqual({c[2] for c in calls[1:-1]}, {'200x144'})                                     # drawn at twice the size
        self.assertEqual(len({c[1] for c in calls[1:4]}), 1)
        self.assertEqual(cv2.imread(str(self.dir / 'look/close-hand.png')).shape, (72, 100, 3))
        for doc in glbs.values():
            self.assertTrue(doc['materials'][0]['doubleSided'])                                        # a single sheet of cloth is seen from behind too
        lit = glbs['board']['materials'][0]
        self.assertEqual([lit['pbrMetallicRoughness']['baseColorTexture'], lit['pbrMetallicRoughness']['metallicRoughnessTexture'], lit['normalTexture'], lit['emissiveTexture']], [{'index': i} for i in range(4)])
        self.assertNotIn('occlusionTexture', lit)
        self.assertEqual((len(glbs['board']['images']), len(glbs['basecolor']['images']), 'images' in glbs['shape']), (4, 1, False))


    def test_the_pictures_of_a_delivery(self):
        """A square of 1 m in a node that lifts it 2 m and turns it to the left side; opaque, then with a cut-out."""
        doc, blob = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'translation': [0, 2, 0], 'rotation': [0, np.sqrt(.5), 0, np.sqrt(.5)]}]}, bytearray()
        doc['meshes'] = [{'primitives': [{'attributes': {'POSITION': views.eyes.store(doc, blob, [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], 'VEC3'), 'NORMAL': views.eyes.store(doc, blob, [[0, 0, 1]] * 4, 'VEC3'),
                                                         'TEXCOORD_0': views.eyes.store(doc, blob, [[0, 1], [1, 1], [1, 0], [0, 0]], 'VEC2')}, 'indices': views.eyes.store(doc, blob, [0, 1, 2, 0, 2, 3], 'SCALAR')}]}]
        views.eyes.save(self.dir / 'low.glb', doc, blob)
        at, faces = views.from_glb(self.dir / 'low.glb')
        np.testing.assert_allclose(at['POSITION'][[0, 2]], [[0, 2, 0], [0, 3, -1]], atol=1e-6)
        np.testing.assert_allclose(at['NORMAL'][0], [1, 0, 0], atol=1e-6)
        self.assertEqual((faces.tolist(), at['TEXCOORD_0'][0].tolist()), ([0, 1, 2, 0, 2, 3], [0, 1]))

        maps = {k: self.dir / f'{k}.png' for k in ('BaseColor', 'Normal', 'ORM')}
        for k, path in maps.items():
            cv2.imwrite(str(path), np.full((2, 2, 4 if k == 'BaseColor' else 3), 128, np.uint8))
        calls, glbs = [], {}

        def run(argv, what):
            given = dict(zip(argv[1::2], argv[2::2]))
            model = Path(given['--model'])
            glbs[model.stem] = read(model)[1]
            calls.append((model.stem, given['--from'], given['--size']))
            cv2.imwrite(str(given['--screenshot']), np.full((128, 128, 3), 255, np.uint8))
        turn = mock.patch.multiple(views.gpu_turn, take=lambda: calls.append('take'), give=lambda: calls.append('give'))
        table = {'front': (0, 0, None, None), 'back': (180, 0, None, None)}
        with mock.patch.object(views.fbx, 'run', run), turn:
            made = views.delivered(self.dir / 'low.glb', maps, table, self.dir / 'review', 64)
            self.assertEqual(sorted(made), sorted(str(p) for p in (self.dir / 'review').iterdir()))    # and nothing else stays
            self.assertEqual([c if isinstance(c, str) else c[0] for c in calls], ['take', 'lit', 'shape', 'lit', 'shape', 'give'])
            self.assertEqual({c[2] for c in calls[1:-1]}, {'128x128'})
            np.testing.assert_allclose([float(x) for x in calls[1][1].split(',')], [0, 2.5, -.5, 0, 0, .55 * 1.2 / .3152988], atol=1e-6)      # the middle, and the largest side times 1.1
            material = glbs['lit']['materials'][0]
            self.assertFalse({'alphaMode', 'emissiveTexture'} & set(material))
            self.assertEqual((material['pbrMetallicRoughness']['metallicRoughnessTexture'], material['normalTexture'], len(glbs['lit']['images']), 'images' in glbs['shape']), ({'index': 1}, {'index': 2}, 3, False))
            cv2.imwrite(str(self.dir / 'Emissive.png'), np.zeros((2, 2, 3), np.uint8))
            views.delivered(self.dir / 'low.glb', {**maps, 'Emissive': self.dir / 'Emissive.png'}, table, self.dir / 'cut', 64, .33)
        for name in ('lit', 'shape'):                                                                  # the ground shows through the same holes
            self.assertEqual((glbs[name]['materials'][0]['alphaMode'], glbs[name]['materials'][0]['alphaCutoff'], glbs[name]['materials'][0]['pbrMetallicRoughness']['baseColorTexture']), ('MASK', .33, {'index': 0}))
        self.assertEqual(glbs['lit']['materials'][0]['emissiveTexture'], {'index': 3})


class Stage(unittest.TestCase):
    def test_the_paint_starts_no_blender_for_its_pictures(self):
        import paint_look
        with tempfile.TemporaryDirectory(dir=SCRATCH) as folder, mock.patch.object(paint_look.low_fbx, 'low') as low, mock.patch.object(paint_look.check_views, 'painted', return_value=['board-front.png']) as painted:
            paint_look.render('a/low.blend', 'maps', 'V.json', folder, 1300, ['front'])
            self.assertEqual((low.call_args.args[0], painted.call_args.args[0]), ('a/low.blend', low.call_args.args[1]))
            self.assertEqual(painted.call_args.args[1:], ('maps', 'V.json', Path(folder), 1300, ['front']))
            paint_look.render('a/low.fbx', 'maps', 'V.json', folder, 1300)
            self.assertEqual((low.call_count, painted.call_args.args[0]), (1, Path('a/low.fbx')))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_the_bake_starts_no_blender(self):
        text = (HERE / 'bake_stage.py').read_text(encoding='utf-8')
        self.assertTrue('check_views.bake_pairs(hf, lf, maps / pre, table, pairs)' in text and 'blender' not in text.lower())


if __name__ == '__main__':
    unittest.main()
