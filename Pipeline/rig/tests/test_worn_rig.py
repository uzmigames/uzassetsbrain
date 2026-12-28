"""worn_rig.py on a small body of two bones: a block that turns from the bone `hip` into the bone `chest` along its length."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import uzsource  # noqa: E402
import worn_rig  # noqa: E402


def sheet(x0, x1, y0, y1, z, nx=8, ny=3):
    X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny), indexing='ij')
    at = np.arange(nx * ny).reshape(nx, ny)
    a, b, c, d = at[:-1, :-1].ravel(), at[1:, :-1].ravel(), at[1:, 1:].ravel(), at[:-1, 1:].ravel()
    return np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], 1), np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


def document(name, mesh, bones=(), rest=()):
    scene = {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': name, 'materials': [{'name': 'M'}], 'bones': list(bones), 'meshes': [mesh], 'clips': []}
    return scene | ({'rest': np.array(rest, float)} if len(rest) else {})


class WornRig(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=HERE.parent)
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        V, T = sheet(0, 1, -.5, .5, 1., 21, 11)
        W = np.stack([1 - V[:, 0], V[:, 0], np.zeros(len(V))], 1)
        rest = np.stack([np.eye(4)] * 3)
        rest[1, :3, 3], rest[2, :3, 3] = (1, 0, 1), (.5, 0, 1.2)
        rest[2, :3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        bones = [{'name': 'hip', 'parent': -1, 'deform': True, 'length': .5}, {'name': 'chest', 'parent': 0, 'deform': True, 'length': .5}, {'name': 'saddle', 'parent': 0, 'deform': True, 'length': .2}]
        uzsource.write(self.dir / 'body.uzsource', document('Body', {'name': 'Body', 'positions': V, 'corners': T.ravel().astype(np.uint32), 'skin': worn_rig.skin(W)}, bones, rest))

    def low(self, *parts):
        V, T, own, count = [], [], [], 0
        for k, (_, (v, t)) in enumerate(parts):
            V.append(v)
            T.append(t + count)
            own.append(np.full(len(t), k, np.int32))
            count += len(v)
        uzsource.write(self.dir / 'low.uzsource', document('Set', {'name': 'Set_Low', 'positions': np.concatenate(V), 'corners': np.concatenate(T).ravel().astype(np.uint32),
                       'attributes': [{'name': 'UV_region', 'domain': 'face', 'values': np.concatenate(own)}], 'properties': {'part_names': json.dumps([n for n, _ in parts])}}))

    def run_it(self, **plan):
        (self.dir / 'plan.json').write_text(json.dumps({'name': 'Set'} | plan), encoding='utf8')
        report = worn_rig.build(self.dir / 'body.uzsource', self.dir / 'plan.json', self.dir / 'out', self.dir / 'low.uzsource')
        scene = uzsource.read(self.dir / 'out/rig.uzsource')
        mesh = scene['meshes'][0]
        return report, scene, np.asarray(mesh['positions'], float), worn_rig.dense(mesh['skin'], len(mesh['positions']), 3)

    def test_a_seat_goes_with_its_bone_a_blanket_with_the_skin_and_a_buckle_as_one_piece(self):
        buckles = [sheet(x, x + .1, 0, .05, 1.02, 3, 2) for x in (.2, .7)]
        buckles = np.concatenate([b[0] for b in buckles]), np.concatenate([buckles[0][1], buckles[1][1] + 6])
        self.low(('seat', sheet(.4, .6, -.1, .1, 1.2)), ('blanket', sheet(.1, .9, -.4, .4, 1.01)), ('buckle_l', buckles))
        report, scene, V, W = self.run_it(bones={'seat': 'saddle', 'buckle_*': 'skin_rigid', '*': 'skin'}, sockets={'rider': {'bone': 'saddle', 'at': [.5, .1, 1.2]}, 'end': {'bone': 'chest'}})
        self.assertEqual((report['status'], report['weights']['unweighted_vertices'], report['weights']['max_influences']), ('pass', 0, 2))
        self.assertTrue((W[:24] == [0, 0, 1]).all())
        np.testing.assert_allclose(W[24:48, 1], V[24:48, 0], atol=1e-6)               # the weights of the surface under each point, not of its nearest vertex
        np.testing.assert_allclose(W[48:, 1], [.25] * 6 + [.75] * 6, atol=1e-6)
        self.assertEqual(([b['name'] for b in scene['bones']], len(scene.get('clips', []))), (['hip', 'chest', 'saddle'], 0))
        self.assertEqual(report['parts']['blanket'], {'bone': 'skin', 'vertices': 24, 'farthest_from_the_body_mm': 10.0})
        made = json.loads((self.dir / 'out/sockets.json').read_text())['sockets']
        np.testing.assert_allclose(made['rider']['matrix_local'], [[0, 1, 0, .1], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], atol=1e-9)      # turned back by the bone
        np.testing.assert_allclose(made['end']['matrix_local'], np.eye(4), atol=1e-9)

    def test_what_the_plan_leaves_open_is_refused(self):
        self.low(('seat', sheet(.4, .6, -.1, .1, 1.2)))
        for plan, why in (({'bones': {'girth': 'saddle'}}, 'no line of `bones`'), ({'bones': {'seat': 'neck'}}, 'no bone neck'), ({'bones': {'seat': 'skin'}}, '200 mm from the body'),
                          ({'bones': {'seat': 'saddle'}, 'sockets': {'rein': {'bone': 'rein_l'}}}, 'no bone rein_l')):
            with self.subTest(why), self.assertRaisesRegex(worn_rig.Refused, why):
                self.run_it(**plan)
            self.assertFalse((self.dir / 'out/rig.uzsource').exists())

    def test_measured_levels_keep_their_weights_and_nothing_is_overwritten(self):
        V, T = sheet(0, 1, 0, 1, 1.1, 5, 5)
        (self.dir / 'levels').mkdir()
        for k, tri in enumerate((T, T[:20])):
            np.savez(self.dir / f'levels/lod{k}.npz', co=V, tri=tri, uv=V[:, :2], nor=np.tile([0, 0, 1.], (25, 1)), joints=np.tile([1, 0, 0, 0], (25, 1)), weights=np.tile([.75, .25, 0, 0], (25, 1)), bones=np.array(['chest', 'saddle']))
        (self.dir / 'plan.json').write_text('{"name": "Set"}')

        def call():
            return worn_rig.build(self.dir / 'body.uzsource', self.dir / 'plan.json', self.dir / 'out', levels=self.dir / 'levels')
        self.assertEqual([(r['mesh'], r['triangles']) for r in call()['meshes']], [('Set_LOD0', 32), ('Set_LOD1', 20)])
        mesh = uzsource.read(self.dir / 'out/rig.uzsource')['meshes'][0]
        np.testing.assert_allclose(worn_rig.dense(mesh['skin'], 25, 3), np.tile([0, .25, .75], (25, 1)))
        np.testing.assert_allclose(mesh['uv'][0]['values'][:, 1], 1 - V[T.ravel(), 1], atol=1e-6)
        with self.assertRaisesRegex(worn_rig.Refused, 'nothing is overwritten'):
            call()


if __name__ == '__main__':
    unittest.main()
