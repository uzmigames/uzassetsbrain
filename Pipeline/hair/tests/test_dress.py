"""python -m unittest discover -s Pipeline/hair/tests : hair and cloth on a body, without Blender. A square of a body on three bones, a card and a sheet, made here."""
import copy
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dress  # noqa: E402
from dress import Refused, fbx, sections, toolbox, uzsource  # noqa: E402

try:
    toolbox.program('export.blend')
    TOOL = True
except FileNotFoundError:
    TOOL = False


def body():
    """Four triangles over six points; point 5 on two bones."""
    co = np.array([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0, 0, 2), (1, 0, 2)], float)
    tri = np.array([(0, 1, 2), (0, 2, 3), (3, 2, 5), (3, 5, 4)], np.int32)
    rest = np.tile(np.eye(4), (4, 1, 1))
    rest[1:, 2, 3] = 1, 2, 2
    mesh = {'name': 'Low', 'node': 'Low', 'positions': co, 'face_sizes': np.full(4, 3, np.int32), 'corners': tri.ravel(), 'vertex_normals': np.tile((0, -1., 0), (6, 1)), 'face_smooth': np.ones(4, np.uint8),
            'uv': [{'name': 'UVMap', 'values': (co[tri.ravel()][:, [0, 2]] / 2).astype('f4')}], 'colors': [{'name': 'ID', 'values': np.ones((12, 4), 'f4')}],
            'attributes': [{'name': 'id_layer', 'domain': 'face', 'values': np.arange(4, dtype=np.int32)}], 'materials': [0], 'face_materials': np.zeros(4, np.int32),
            'skin': {'offsets': np.array([0, 1, 2, 3, 4, 5, 7], np.uint32), 'bones': np.array([1, 1, 1, 1, 2, 1, 2], np.uint32), 'weights': np.array([1, 1, 1, 1, 1, .25, .75])}, 'properties': {'part_names': '["skin"]'}}
    bones = [{'name': n, 'parent': p, 'deform': d, 'length': .1} for n, p, d in (('root', -1, False), ('hip', 0, True), ('head', 1, True), ('socket', 2, False))]
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': 'Low', 'materials': [{'name': 'Body', 'two_sided': False, 'base_color_map': 'maps/T_X_Body_BaseColor.png'}], 'bones': bones, 'rest': rest, 'meshes': [mesh], 'clips': []}


def card(**other):
    """Two triangles, one of them thin as a needle, on bones in an order of their own."""
    out = {'co': np.array([(0, -.1, 2), (.1, -.1, 2), (0, -.1, 1.5), (1e-6, -.1, 1.5)], 'f4'), 'nor': np.array([(0, -1, 0), (.6, -.8, 0), (0, -1, 0), (0, 0, 1)], 'f4'), 'uv': np.array([(0, 0), (1, 0), (0, 1), (.5, .25)], 'f4'), 'tri': np.array([(0, 2, 1), (0, 2, 3)]),
           'joints': np.array([(0, 1), (0, 0), (1, 0), (1, 0)]), 'weights': np.array([(1, 0), (1, 0), (.5, .5), (.3, .7)], 'f4'), 'bones': np.array(['head', 'hip'])}
    return {**out, **other}


class Dressed(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory(dir=Path(__file__).parent, prefix='.dress-')
        self.addCleanup(room.cleanup)
        self.folder = Path(room.name)
        (self.folder / 'maps').mkdir()
        for name, kinds in (('Body', ['BaseColor']), ('Hair', dress.MAPS.values()), ('Cloth', dress.MAPS.values())):
            for kind in kinds:
                (self.folder / f'maps/T_X_{name}_{kind}.png').write_bytes(f'{name} {kind}'.encode())

    def piece(self, name='Hair', data=None, **more):
        np.savez(self.folder / f'{name}.npz', **(data or card()))
        return {'name': name, 'file': self.folder / f'{name}.npz', 'maps': self.folder / 'maps', **more}

    def dress(self, *pieces, **more):
        scene = body()
        return (scene, *dress.dress(scene, list(pieces) or [self.piece()], self.folder, **more))

    def test_two_pieces_behind_the_body(self):
        old = dress.corners_of(dress.body_of(body()), 4)
        scene, mesh, told, (faces, _) = self.dress(self.piece(), self.piece('Cloth', one_sided=True, specular=.15))
        self.assertEqual(told['triangles'], {'Body': 4, 'Hair': 2, 'Cloth': 2})
        dress.unchanged(old, dress.corners_of(mesh, faces))
        self.assertEqual(mesh['face_materials'].tolist(), [0, 0, 0, 0, 1, 1, 2, 2])
        self.assertEqual(mesh['corners'][12:].tolist(), [6, 8, 7, 6, 8, 9, 10, 12, 11, 10, 12, 13])
        np.testing.assert_allclose(mesh['corner_normals'][12:15], [(0, -1, 0), (0, -1, 0), (.6, -.8, 0)], atol=1e-7)
        np.testing.assert_allclose(mesh['uv'][0]['values'][12:18], [(0, 1), (0, 0), (1, 1), (0, 1), (0, 0), (.5, .75)])
        self.assertFalse(mesh['colors'][0]['values'][12:].any() or mesh['attributes'][0]['values'][4:].any())
        skin = mesh['skin']
        self.assertEqual(skin['offsets'].tolist(), [0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 13, 14, 15, 17, 19])
        self.assertEqual(skin['bones'][7:13].tolist(), [2, 2, 1, 2, 1, 2])
        np.testing.assert_allclose(skin['weights'][11:13], (.3, .7), atol=1e-7)
        hair, cloth = scene['materials'][1:]
        self.assertEqual((hair['two_sided'], cloth['two_sided'], hair['orm_map']), (True, False, 'maps/T_X_Hair_ORM.png'))
        self.assertAlmostEqual(hair['alpha_cutoff'], .333, 6)
        self.assertEqual(json.loads(mesh['properties']['specular']), {'Cloth': .15})
        self.assertEqual(mesh['properties']['part_names'], '["skin"]')

    def test_triangles_that_go_take_their_points(self):
        middle = body()['meshes'][0]['positions'][[3, 2, 5]].mean(0)
        _, mesh, told, _ = self.dress(gone=body()['meshes'][0]['positions'][[0, 1, 2]].mean(0)[None])
        self.assertEqual((told['dropped'], told['triangles']['Body'], len(mesh['positions'])), (1, 3, 5 + 4))
        self.assertEqual(mesh['corners'][:9].tolist(), [0, 1, 2, 2, 1, 4, 2, 4, 3])          # point 1 is gone, the others move up
        self.assertEqual(mesh['skin']['weights'][4:6].tolist(), [.25, .75])
        self.assertRaises(Refused, self.dress, gone=middle[None] + .001)

    def test_sections_of_the_body(self):
        where = np.ones((64, 64), 'u1')
        where[:32] = 2                                                            # the upper half of the picture: the upper two triangles
        up = body()['meshes'][0]['uv'][0]['values'].reshape(4, 3, 2)
        np.savez(self.folder / 's.npz', where=where, names=['Skin'], from_2=up[2:], to_2=up[2:] * .5, nor_2=np.tile((1., 0, 0), (2, 3, 1)))
        scene, mesh, told, _ = self.dress(cuts=self.folder / 's.npz')
        self.assertEqual(told['triangles'], {'Body': 2, 'Skin': 2, 'Hair': 2})
        self.assertEqual([m['name'] for m in scene['materials']], ['Body', 'Hair', 'Skin'])
        self.assertEqual(mesh['face_materials'].tolist(), [0, 0, 2, 2, 1, 1])
        np.testing.assert_allclose(mesh['uv'][0]['values'][6:12], up[2:].reshape(-1, 2) * .5, atol=1e-6)
        np.testing.assert_allclose(mesh['corner_normals'][6:12], np.tile((1., 0, 0), (6, 1)), atol=1e-6)

    def test_the_triangle_that_holds_a_corner(self):
        """Against the plain rule, one corner after the other; some corners lie beside every triangle."""
        rng = np.random.default_rng(4)
        old = rng.uniform(.05, .95, (300, 1, 2)) + rng.normal(0, .04, (300, 3, 2))
        uv = np.concatenate([old[:40], rng.uniform(-.1, 1.1, (40, 1, 2)) + rng.normal(0, .01, (40, 3, 2))])
        a, e, f = old[:, 0], old[:, 1] - old[:, 0], old[:, 2] - old[:, 0]
        det, lo, hi = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0], old.min(1) - 1e-6, old.max(1) + 1e-6
        beside = 0
        for tri, found in zip(uv, sections.under(uv, old)):
            for corner, k in zip(tri, found):
                p = corner * .98 + tri.mean(0) * .02
                d = p - a
                s, t = (d[:, 0] * f[:, 1] - d[:, 1] * f[:, 0]) / det, (e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]) / det
                near = (lo <= p).all(1) & (p <= hi).all(1)
                beside += not near.any()
                self.assertEqual(k, np.where(near | ~near.any(), np.minimum(np.minimum(s, t), 1 - s - t), -np.inf).argmax())
        self.assertGreater(beside, 5)

    def test_refused(self):
        z = card()
        wrong = {'a bone the rig lacks': card(bones=np.array(['head', 'tail'])), 'a bone that does not deform': card(bones=np.array(['head', 'socket'])), 'weights': card(weights=z['weights'] * .9), 'a corner without a point': card(tri=z['tri'] + 2),
                 'not finite': card(co=np.where(z['co'] == 2, np.nan, z['co'])), 'a joint without a name': card(joints=z['joints'] + 1)}
        for what, data in wrong.items():
            with self.subTest(what):
                self.assertRaises(Refused, self.dress, self.piece(data=data))
        self.assertRaises(Refused, self.dress, self.piece('Body'))
        self.assertRaises(Refused, self.dress, self.piece(), self.piece())
        (self.folder / 'maps/T_X_Hair_ORM.png').unlink()
        self.assertRaises(Refused, self.dress, self.piece())
        scene = body()
        scene['materials'][0]['name'] = 'Skin'
        self.assertRaises(Refused, dress.dress, scene, [], self.folder)

    def test_a_body_that_does_not_stand_at_the_origin(self):
        """What the converter says of a .blend; the converter itself is not started."""
        scene, place = body(), np.eye(4)
        place[0, 3] = .01

        def read(path, work):
            (Path(work) / 'low.json').write_text(json.dumps({'placed_objects': {'Low': place.tolist()}}), encoding='utf-8')
            return scene
        with unittest.mock.patch.object(dress.fbx, 'load', read):
            self.assertRaises(Refused, dress.load, 'low.blend', self.folder)
            place[0, 3] = 0
            self.assertIs(dress.load('low.blend', self.folder), scene)

    def test_a_change_of_the_body_is_seen(self):
        _, mesh, _, (faces, before) = self.dress()
        for key, at in (('positions', 0), ('corner_normals', 3)):
            other = copy.deepcopy(mesh)
            other[key][at, 0] += 1e-6
            self.assertRaises(Refused, dress.unchanged, before, dress.corners_of(other, faces))
        other = copy.deepcopy(mesh)
        other['skin']['weights'][5] += 1e-6
        self.assertRaises(Refused, dress.unchanged, before, dress.corners_of(other, faces))

    @unittest.skipUnless(TOOL, 'UzAsset3D.exe is not built')
    def test_files(self):
        scene, mesh, _, _ = self.dress()
        told = dress.engine(scene, mesh, self.folder, self.folder / 'engine', 'Test')
        self.assertTrue(told['fbx_read_back'])
        self.assertEqual(told['glb'], {'bones': 3, 'vertices': 10, 'triangles': 6})
        report = json.loads((self.folder / 'engine/split-report.json').read_text(encoding='utf8'))
        self.assertEqual((report['status'], report['failures'], report['combined']['vertices'], report['combined']['faces_per_label']), ('pass', [], len(mesh['positions']), {'Body': 4, 'Hair': 2}))
        for relative in (False, True):
            dress.blend(scene, self.folder, self.folder / 'dressed.blend', relative)
            self.assertGreater((self.folder / 'dressed.blend').stat().st_size, 1000)
        fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', self.folder / 'engine/SKM_Test.fbx', '--output-dir', self.folder / 'read'], 'import.fbx')      # another reader
        read = uzsource.read(next((self.folder / 'read').glob('*.uzsource')))
        self.assertEqual([m['name'] for m in read['materials']], ['Body', 'Hair'])
        self.assertEqual(len(read['meshes'][0]['corners']), 18)


if __name__ == '__main__':
    unittest.main()
