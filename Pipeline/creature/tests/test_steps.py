"""The steps of a creature that need no Blender. Run: python -m unittest discover -s Pipeline/creature/tests"""
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import eyes  # noqa: E402
import low_from_packed  # noqa: E402
import thickness  # noqa: E402
import toolbox  # noqa: E402


def has(operation):
    try:
        return bool(toolbox.program(operation))
    except FileNotFoundError:
        return False


CO = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float) / 10
TRI = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
LEGEND = {'layers': [{'rgb': [255, 0, 40]}, {'rgb': [0, 200, 90]}]}


def packed():
    return {'co': CO, 'tri': TRI, 'part': np.repeat([0, 1], 6), 'names': np.array(['Skin', 'Horn']), 'mat': np.array([1, 0]), 'uv': np.random.default_rng(0).random((12, 3, 2))}


class Steps(unittest.TestCase):
    def setUp(self):
        self.at = HERE.parent / 'steps.scratch'      # inside the project
        self.at.mkdir()
        self.addCleanup(shutil.rmtree, self.at)

    def test_a_build_that_does_less_is_passed_over(self):
        old, new = self.at / 'old.exe', self.at / 'new.exe'
        for p in (old, new):
            p.write_bytes(b'')
        said = {old: 'custom values', new: 'skeleton (called Armature on request)'}
        toolbox.program.cache_clear()
        self.addCleanup(toolbox.program.cache_clear)
        with mock.patch.object(toolbox.fbx, 'places', lambda: [old, self.at / 'none.exe', new]), \
                mock.patch.object(toolbox.fbx, 'run', lambda argv, _: json.dumps([{'name': 'export.blend', 'description': said[argv[0]]}])):
            self.assertEqual(toolbox.program('export.blend'), new)
            with self.assertRaisesRegex(FileNotFoundError, 'cmake --build'):
                toolbox.program('geometry.nothing')

    def test_a_working_folder_of_somebody_else_is_refused_and_ours_goes(self):
        with toolbox.working(self.at / 'a.npz') as work:
            with self.assertRaises(FileExistsError), toolbox.working(self.at / 'a.npz'):
                pass
            self.assertTrue(work.is_dir())
        self.assertFalse(work.exists())

    @unittest.skipUnless(has('geometry.thickness'), 'no UzAsset3D.exe with geometry.thickness on this machine')
    def test_thickness_of_a_block(self):
        with toolbox.working(self.at / 'block.npz') as work:
            th, op = thickness.measure(CO, TRI, work)
        np.testing.assert_allclose(th, np.repeat([.1, .1, .1, .1, .2, .2], 2), atol=3e-5)      # a ray starts 0.02 mm off its face
        np.testing.assert_array_equal(op, 9)

    def test_the_low_as_a_document(self):
        low = low_from_packed.scene(packed(), LEGEND, 'Block_Low', 'Body', .5)
        m = low['meshes'][0]
        np.testing.assert_allclose(m['positions'], CO + [0, 0, .5])
        layer, region = [a['values'] for a in m['attributes']]
        self.assertEqual((layer.tolist(), region.tolist()), ([1] * 6 + [0] * 6, [0] * 6 + [1] * 6))
        np.testing.assert_allclose(m['colors'][0]['values'][0], [0, round(255 * low_from_packed.srgb(200 / 255)) / 255, round(255 * low_from_packed.srgb(90 / 255)) / 255, 1])

    def test_a_broken_triangle_is_refused(self):
        for bad in ([0, 0, 1], [3, 1, 0]):
            z = packed()
            z['tri'] = np.r_[TRI[:-1], [bad]]
            with self.assertRaisesRegex(SystemExit, 'triangle'):
                low_from_packed.scene(z, LEGEND, 'Block_Low', 'Body')

    @unittest.skipUnless(has('export.blend'), 'no UzAsset3D.exe with export.blend on this machine')
    def test_the_low_is_written(self):
        out = self.at / 'low.blend'
        low_from_packed.write(low_from_packed.scene(packed(), LEGEND, 'Block_Low', 'Body'), out, '--uncompressed')
        data = out.read_bytes()
        self.assertTrue(data.startswith(b'BLENDER'))
        for word in (b'MEBlock_Low', b'OBBlock_Low', b'MABody', b'UVMap', b'id_layer', b'UV_region', b'["Skin", "Horn"]'):
            self.assertIn(word, data)
        self.assertEqual([p.name for p in self.at.iterdir()], ['low.blend'])


    def eyes(self, out, **more):
        """The block as a head 1 m wide, turned and moved by its node, with an eye asked for on each side. The GLB that came out, and the picks."""
        doc, blob = {'asset': {'version': '2.0'}, 'scenes': [{'nodes': [0]}]}, bytearray()
        where = {'POSITION': eyes.store(doc, blob, CO @ eyes.TO_GLB.T, 'VEC3')}
        doc['meshes'] = [{'name': 'Clay', 'primitives': [{'attributes': where, 'indices': eyes.store(doc, blob, TRI.ravel(), 'SCALAR')}]}]
        doc['nodes'] = [{'name': 'High', 'mesh': 0, 'scale': [10, 10, 10], 'translation': [-.5, 0, .5]}]      # x and y from -0.5 to 0.5, z from 0 to 2
        eyes.save(self.at / 'high.glb', doc, blob)
        picks = {'radius': .1, 'out': .04, 'az': 90, 'at': [0, 0, 1], 'width': 2, 'size': 200, 'R': [90, 60], 'L': [120, 60], **more}
        (self.at / 'picks.json').write_text(json.dumps(picks))
        with mock.patch.object(sys, 'argv', ['eyes.py', *(str(self.at / n) for n in ('high.glb', out, 'picks.json')), str(self.at)]), mock.patch('builtins.print'):
            eyes.main()
        return (doc, blob), eyes.load(self.at / out), json.loads((self.at / 'picks.json').read_text())

    def test_eyes_alone(self):
        _, (doc, blob), picks = self.eyes('eyes.glb')
        self.assertEqual([n['name'] for n in doc['nodes']], ['Eye_R', 'Eye_L'])
        self.assertEqual(picks['placed'], {'R': {'centre_m': [-.44, .1, 1.4], 'looks_to': [-1, 0, 0]}, 'L': {'centre_m': [.44, .2, 1.4], 'looks_to': [1, 0, 0]}})
        for node, x in zip(doc['nodes'], (-1, 1)):
            part = doc['meshes'][node['mesh']]['primitives'][0]
            p, n = (eyes.values(doc, blob, part['attributes'][k]) @ eyes.TO_GLB for k in ('POSITION', 'NORMAL'))
            t = eyes.values(doc, blob, part['indices']).reshape(-1, 3)
            np.testing.assert_allclose(np.linalg.norm(p, axis=1), .1, atol=1e-6)
            self.assertEqual(len(t), 2208)
            f = p[t]
            self.assertTrue(((np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]) * n[t].sum(1)).sum(1) > 0).all())      # outward
            np.testing.assert_allclose(eyes.TO_GLB.T @ eyes.turned(node['rotation']) @ eyes.TO_GLB @ [0, 0, 1], [x, 0, 0], atol=1e-6)
        for name in ('R', 'front', 'L', 'tq'):
            self.assertEqual(cv2.imread(str(self.at / f'eye-{name}.png')).shape, (700, 700, 3))
        image = cv2.imread(str(self.at / 'eye-L.png')).max(2)
        self.assertLess(image[214, 420], 90)                 # the dark ball, where it was picked
        self.assertGreater(image[214, 300], 110)             # the clay beside it

    def test_eyes_leave_the_body_as_it_was(self):
        (before, data), (doc, blob), _ = self.eyes('high-full.glb')
        normal = eyes.values(doc, blob, doc['meshes'][0]['primitives'][0]['attributes'].pop('NORMAL')) @ eyes.TO_GLB      # the file had none
        self.assertTrue((normal * (CO - CO.mean(0)) > 0).all())
        self.assertEqual([n['name'] for n in doc['nodes']], ['Body', 'Eye_R', 'Eye_L'])
        self.assertEqual((doc['meshes'][0], blob[:len(data)]), (before['meshes'][0], data))

    def test_what_is_known_of_an_eye_wins(self):
        _, _, picks = self.eyes('eyes.glb', look_R=[-3, -4, 0], middle_L=[.45, .2, 1.3], out_R=.1)
        self.assertEqual(picks['placed'], {'R': {'centre_m': [-.5, .1, 1.4], 'looks_to': [-.6, -.8, 0]}, 'L': {'centre_m': [.45, .2, 1.3], 'looks_to': [1, 0, 0]}})

    def test_a_pick_beside_the_body_is_refused(self):
        with self.assertRaisesRegex(SystemExit, 'eye R'):
            self.eyes('eyes.glb', R=[5, 60])


if __name__ == '__main__':
    unittest.main()
