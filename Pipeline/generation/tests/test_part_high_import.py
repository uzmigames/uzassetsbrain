"""The import of a high without Blender, and the stage that starts it. python -m unittest discover -s Pipeline/generation/tests -p "test_part_high_import.py" """
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import cv2
import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[n]) for n in (1, 3)]
import part_high_import as tool  # noqa: E402
from Pipeline.generation import part_high_import_stage as new_stage, part_high_stage as stage  # noqa: E402

eyes = tool.eyes
BOX = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) - .5
SIDES = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


def empty():
    return {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [], 'meshes': []}, bytearray()


def part(doc, blob, co, tri, material=None, normals=None, uv=None):
    has = {'POSITION': eyes.store(doc, blob, co, 'VEC3')}
    if normals is not None:
        has['NORMAL'] = eyes.store(doc, blob, normals, 'VEC3')
    if uv is not None:
        has['TEXCOORD_0'] = eyes.store(doc, blob, uv, 'VEC2')
    return {'attributes': has, 'indices': eyes.store(doc, blob, np.ravel(tri), 'SCALAR'), **({} if material is None else {'material': material})}


def image(doc, blob, name, colour):
    raw = cv2.imencode('.png', np.full((8, 8, 3), colour[::-1], np.uint8))[1].tobytes()
    blob.extend(bytes(-len(blob) % 4))
    doc.setdefault('bufferViews', []).append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(raw)})
    blob.extend(raw)
    doc.setdefault('images', []).append({'name': name, 'mimeType': 'image/png', 'bufferView': len(doc['bufferViews']) - 1})
    doc.setdefault('textures', []).append({'source': len(doc['images']) - 1})
    return {'index': len(doc['textures']) - 1}


def ball(rings=20, segments=40):
    """A sphere without a double point: points = normals, triangles outward."""
    a, b = np.pi * np.arange(1, rings) / rings, 2 * np.pi * np.arange(segments) / segments
    ring = np.stack([np.sin(a)[:, None] * np.cos(b), np.sin(a)[:, None] * np.sin(b), np.repeat(np.cos(a)[:, None], segments, 1)], -1).reshape(-1, 3)
    co = np.concatenate([ring, [[0, 0, 1], [0, 0, -1]]])
    i, j = np.meshgrid(np.arange(rings - 2), np.arange(segments), indexing='ij')
    p, q, r, s = i * segments + j, (i + 1) * segments + j, (i + 1) * segments + (j + 1) % segments, i * segments + (j + 1) % segments
    j = np.arange(segments)
    last = (rings - 2) * segments
    return co, np.concatenate([np.stack([p, q, r], -1).reshape(-1, 3), np.stack([p, r, s], -1).reshape(-1, 3),
                               np.stack([np.full(segments, len(co) - 2), j, (j + 1) % segments], 1), np.stack([np.full(segments, len(co) - 1), last + (j + 1) % segments, last + j], 1)])


def turned_scene(path):
    """Three objects in turned and scaled parents: one with its own normals, one with two materials and pictures, one placed by a matrix."""
    doc, blob = empty()
    co, tri = ball()
    lean = eyes.unit(co + [.2, .1, 0])
    colour, orm, bump = image(doc, blob, 'Skin Colour', (200, 90, 40)), image(doc, blob, 'orm', (255, 128, 30)), image(doc, blob, 'bump', (128, 128, 255))
    doc['materials'] = [{'name': 'Skin', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': colour, 'metallicRoughnessTexture': orm}, 'normalTexture': bump},
                        {'name': 'Iron', 'pbrMetallicRoughness': {'baseColorFactor': [.2, .3, .4, 1], 'metallicFactor': .7, 'roughnessFactor': .35}}]
    uv = np.stack([np.arctan2(co[:, 1], co[:, 0]) / 7 + .5, co[:, 2] / 3 + .5], 1)
    half = len(tri) // 2
    doc['meshes'] = [{'name': 'Ball', 'primitives': [part(doc, blob, co, tri, 1, lean)]},
                     {'name': 'Two', 'primitives': [part(doc, blob, co, tri[:half], 0, co, uv), part(doc, blob, co, tri[half:], 1, co, uv)]},
                     {'name': 'Box', 'primitives': [part(doc, blob, BOX, SIDES, 1)]}]
    angle = np.radians(30)
    matrix = np.eye(4)
    matrix[:3, :3] = [[np.cos(angle), 0, np.sin(angle)], [0, 1.5, 0], [-np.sin(angle), 0, np.cos(angle)]]
    matrix[:3, 3] = [0, -2.5, .3]
    doc['nodes'] = [{'name': 'Root', 'rotation': [0, np.sin(.4), 0, np.cos(.4)], 'scale': [2, 2, 2], 'children': [1, 2, 3]},
                    {'name': 'Left', 'mesh': 0, 'translation': [-1.5, .2, 0], 'rotation': eyes.unit(np.array([.3, .1, .2, 1.])).tolist(), 'scale': [1, 1.4, .7]},
                    {'name': 'Right', 'mesh': 1, 'translation': [1.5, 0, 0]}, {'name': 'Foot', 'mesh': 2, 'matrix': matrix.T.ravel().tolist()}]
    eyes.save(path, doc, blob)


def nameless_scene(path):
    """Two objects without names, normals and materials; one with a triangle on two points, one triangle twice and a point that nothing uses."""
    doc, blob = empty()
    co, tri = ball(12, 24)
    worse = np.concatenate([tri[:5], [[3, 3, 9]], tri[5:], [np.roll(tri[7], 1)]])
    doc['meshes'] = [{'primitives': [part(doc, blob, np.concatenate([co[:4], [[9, 9, 9]], co[4:]]), worse + (worse > 3))]}, {'primitives': [part(doc, blob, BOX * [1, 3, 1], SIDES)]}]
    doc['nodes'] = [{'children': [1, 2]}, {'mesh': 0}, {'mesh': 1, 'translation': [2, 0, 0]}]
    eyes.save(path, doc, blob)


try:
    UZTOOL = tool.toolbox.program('export.blend')
except FileNotFoundError:
    UZTOOL = None


@unittest.skipUnless(UZTOOL, 'no UzAsset3D.exe with export.blend on this machine')
class ImportCase(unittest.TestCase):
    def setUp(self):
        self.root = tool.ROOT / '_tmp' / f'high-import-{uuid.uuid4().hex}'
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.glb, self.ref = self.root / 'in.glb', self.root / 'front.png'
        cv2.imwrite(str(self.ref), np.full((64, 64, 3), 90, np.uint8))

    def run_tool(self, *more, out='attempt', height='1.2'):
        tool.main(['--glb', str(self.glb), '--out', str(self.root / out), '--name', 'Piece', '--height-m', height, '--images', str(self.ref), '--views', 'front', *more])
        return json.loads((self.root / out / 'high/import-report.json').read_text(encoding='utf-8'))


class ReadTests(ImportCase):
    def test_turned_and_scaled_parents_as_the_old_import_had_them(self):
        turned_scene(self.glb)
        r = self.run_tool()
        self.assertEqual([(c['name'], c['vertices'], c['triangles'], c['materials']) for c in r['components']],
                         [('Left', 762, 1520, ['Iron']), ('Right', 1522, 1520, ['Skin', 'Iron']), ('Foot', 8, 12, ['Iron'])])
        np.testing.assert_allclose(r['normalisation']['uniform_scale'], .12896706397, rtol=1e-6)        # these numbers: part_high_import_blender.py on the same file, 2026-12-26
        np.testing.assert_allclose(r['normalisation']['raw_dimensions'], [7.8719242813, 8.5560486288, 9.3047012397], rtol=1e-6)
        np.testing.assert_allclose([r['bbox_m']['min'], r['bbox_m']['max']], [[-.5076094357, -.5517241649, -.6], [.5076094038, .5517242021, .6]], atol=1e-6)
        self.assertEqual(['occlusion' in note for note in r['not_carried']], [True])       # the only thing without a place in a .blend; the picture still holds it
        self.assertEqual(sorted(p.name for p in (self.root / 'attempt/high/textures').iterdir()), ['Skin_Colour.png', 'bump.png', 'orm.png'])

    def test_a_figure_stands_over_the_origin_and_looks_to_minus_y(self):
        co, tri = ball(60, 16)                                             # its rings lie along Z, which is up here; a glTF has Y up and its front at +Z
        for front in (1, -1):
            body, nose = co * [.3, .15, .9] + [0, 0, .9], co * [.05, .1, .04] + [0, -.15 * front, 1.7]
            both = np.concatenate([body, nose]) * 2 + [3, 5, 7]            # twice as large and in another place
            doc, blob = empty()
            doc['meshes'] = [{'name': 'Figure', 'primitives': [part(doc, blob, np.stack([both[:, 0], both[:, 2], -both[:, 1]], 1), np.concatenate([tri, tri + len(co)]))]}]
            doc['nodes'] = [{'mesh': 0}]
            eyes.save(self.glb, doc, blob)
            r = self.run_tool('--figure', out=f'figure{front}', height='1.8')
            self.assertEqual(r['normalisation']['turned_to_minus_y'], front < 0)
            np.testing.assert_allclose(r['bbox_m']['min'], [-.3, -.25, 0], atol=2e-3)
            np.testing.assert_allclose(r['bbox_m']['max'], [.3, .15, 1.8], atol=2e-3)

    def test_normals_stand_on_the_surface(self):
        turned_scene(self.glb)
        meshes, _ = tool.read(*eyes.load(self.glb))
        right = next(m for m in meshes if m['node'] == 'Right')        # a sphere, made larger alike in all directions: its normals lead away from its middle
        middle = (right['positions'].min(0) + right['positions'].max(0)) / 2
        np.testing.assert_allclose(right['vertex_normals'], eyes.unit(right['positions'] - middle), atol=2e-3)
        a, b, c = right['positions'][right['corners']].transpose(1, 0, 2)
        self.assertGreater((np.cross(b - a, c - a) * right['vertex_normals'][right['corners'][:, 0]]).sum(1).min(), 0)

    def test_an_object_that_mirrors_is_not_turned_inside_out(self):
        doc, blob = empty()
        co, tri = ball(8, 12)
        doc['meshes'] = [{'name': 'Ball', 'primitives': [part(doc, blob, co, tri, normals=co)]}]
        doc['nodes'] = [{'mesh': 0, 'scale': [-1, 1, 1]}]
        (mesh,), _ = tool.read(doc, blob)
        a, b, c = mesh['positions'][mesh['corners']].transpose(1, 0, 2)
        self.assertGreater((np.cross(b - a, c - a) * a).sum(1).min(), 0)
        np.testing.assert_allclose(mesh['vertex_normals'], mesh['positions'], atol=1e-6)

    def test_names_and_triangles_that_are_none(self):
        nameless_scene(self.glb)
        r = self.run_tool('--preserve-transform', height='1')
        self.assertEqual([(c['name'], c['vertices'], c['triangles'], c['materials']) for c in r['components']], [('Mesh_0', 266, 528, []), ('Mesh_1', 8, 12, [])])
        self.assertEqual((r['normalisation']['uniform_scale'], r['normalisation']['height_m'], r['bbox_m']), (1, 3, {'min': [-1, -1, -1.5], 'max': [2.5, 1, 1.5]}))
        self.assertIn('2 triangles', r['not_carried'][0])
        self.assertEqual(r['construction_counts']['connected_parts'], 2)

    def test_two_objects_of_one_name(self):
        doc, blob = empty()
        doc['meshes'] = [{'name': 'Box', 'primitives': [part(doc, blob, BOX, SIDES)]}]
        doc['nodes'] = [{'children': [1, 2]}, {'mesh': 0, 'name': 'Box'}, {'mesh': 0, 'name': 'Box', 'translation': [3, 0, 0]}]
        self.assertEqual([(m['node'], m['name']) for m in tool.read(doc, blob)[0]], [('Box', 'Box'), ('Box.001', 'Box.001')])

    def test_what_cannot_be_read_rightly_is_an_error_and_leaves_no_report(self):
        def broken(change):
            doc, blob = empty()
            doc['meshes'], doc['nodes'] = [{'name': 'Box', 'primitives': [part(doc, blob, BOX, SIDES)]}], [{'mesh': 0}]
            change(doc)
            eyes.save(self.glb, doc, blob)
            with self.assertRaises((SystemExit, ValueError)):
                self.run_tool()
            self.assertFalse((self.root / 'attempt/high/import-report.json').exists())

        broken(lambda d: d.update(skins=[{}]))
        broken(lambda d: d['meshes'][0]['primitives'][0].update(mode=1))
        broken(lambda d: d['meshes'][0]['primitives'][0].update(targets=[{}]))
        broken(lambda d: d.update(extensionsRequired=['KHR_draco_mesh_compression']))
        broken(lambda d: d['nodes'][0].pop('mesh'))
        broken(lambda d: d['nodes'][0].update(scale=[1, 0, 1]))

    def test_a_second_import_into_the_same_attempt_and_a_mirrored_pair_are_refused(self):
        nameless_scene(self.glb)
        with patch('sys.stderr'), self.assertRaises(SystemExit):
            self.run_tool('--mirror-pair')
        self.run_tool()
        with self.assertRaises(FileExistsError):
            self.run_tool()


class FileTests(ImportCase):
    def test_everything_a_later_step_reads(self):
        nameless_scene(self.glb)
        near = {'name': 'near', 'azimuth': 90, 'elevation': 10, 'width_m': .4, 'at': [0, 0, 0]}
        r = self.run_tool('--details', json.dumps([near]), '--count-triangles', '100000')
        high = self.root / 'attempt/high'
        self.assertEqual(sorted(p.name for p in high.iterdir()), ['Piece.blend', 'high.npz', 'import-report.json'])
        self.assertEqual(r['blend'], str(high / 'Piece.blend'))
        z = np.load(r['arrays'])
        self.assertEqual((z['V'].dtype, z['T'].dtype, len(z['V']), len(z['T'])), (np.float32, np.int32, 274, 540))
        self.assertAlmostEqual(float(np.ptp(z['V'][:, 2])), 1.2, places=6)
        self.assertEqual({k: v['image'] for k, v in r['renders'].items()}, {'front': str(self.ref), 'back': None, 'side': None, 'three_quarter': None})
        sizes = [cv2.imread(p['render']).shape[:2] for p in [*r['renders'].values(), *r['detail_renders']]]
        self.assertEqual(sizes, [(1200, 1200)] * 4 + [(900, 1200)])

    def test_clay_is_lit_from_above_and_stands_free_before_the_ground(self):
        co, tri = ball(60, 120)
        view = tool.clay(co, co, np.zeros(len(tri), bool), tri, *tool.framed(co, (0, -1, 0))).astype(int)
        self.assertGreater(view[300, 600, 0], view[900, 600, 0] + 40)
        self.assertEqual(view[0, 0].tolist(), [150, 145, 144])          # as in the old pictures
        self.assertEqual(view[-1, 0].tolist(), [169, 164, 163])
        shown = np.flatnonzero(np.abs(view[600] - view[600, 0]).max(1) > 5)
        self.assertLess(abs(shown[-1] - shown[0] + 1 - 1080), 3)        # a tenth of the picture stays free


class StageTests(ImportCase):
    def setUp(self):
        super().setUp()
        for name in ('check_item', 'run_bounded'):                      # main() of the new stage puts its own there
            keep = patch.object(stage, name, getattr(stage, name))
            keep.start()
            self.addCleanup(keep.stop)
        nameless_scene(self.glb)
        self.item = {'method': 'authored_glb', 'glb': self.glb.relative_to(tool.ROOT).as_posix(), 'glb_sha256': hashlib.sha256(self.glb.read_bytes()).hexdigest(),
                     'images': [self.ref.relative_to(tool.ROOT).as_posix()], 'views': ['front'], 'height_m': 3}

    def test_the_stage_from_plan_entry_to_boards_without_blender(self):
        plan, out = self.root / 'plan.json', self.root / 'a1'
        plan.write_text(json.dumps({'pieces': {'00-Body': self.item}}), encoding='utf-8')
        out.mkdir()
        production = SimpleNamespace(creature=Path('Fixture'))
        st = {'attempt': 1, 'deadline': (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()}
        started = []
        real = new_stage.run_bounded
        with patch.object(stage, 'authorize', return_value=(production, st)), patch.object(new_stage, 'run_bounded', lambda argv, *more: started.append(argv) or real(argv, *more)):
            self.assertEqual(new_stage.main(['--out', str(out), '--piece', '00-Body', '--manifest', str(plan), '--generate']), 0)
        self.assertEqual([a[:2] for a in started], [[sys.executable, str(new_stage.NEW)]])
        r = json.loads((out / 'high/report.json').read_text(encoding='utf-8'))
        self.assertEqual((r['status'], r['method'], len(r['boards'])), ('pass', 'authored_glb', 1))
        self.assertTrue(r['high']['normalisation']['preserved_transform'])
        self.assertEqual([p.name for p in out.glob('high/*.blend')], ['Fixture-00-Body.blend'])

    def test_a_mirrored_pair_is_refused_before_anything_is_generated(self):
        with self.assertRaisesRegex(ValueError, 'mirror'):
            new_stage.checked({**self.item, 'method': 'meshy', 'mirror_pair': True})

    def test_another_script_is_started_as_it_was(self):
        with patch.object(new_stage, 'run_bounded', lambda argv, *more: argv):
            other = ['other.exe', 'another_script.py', '--kind', 'eyes']
            self.assertEqual(new_stage.bounded(other, {}, 'log', 5), other)


if __name__ == '__main__':
    unittest.main()
