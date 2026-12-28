import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/engine'))
import engine_export_stage as stage  # noqa: E402
import export_scene as route  # noqa: E402

CUBE = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], np.float32)
FACES = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], np.uint32)


def cube(**more):
    corners = FACES.ravel()
    middle = CUBE - .5
    rest = np.tile(np.eye(4), (3, 1, 1))
    rest[1, 2, 3], rest[2, 2, 3] = .5, .9
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': 'Rig', 'materials': [{'name': 'Body'}],
            'bones': [{'name': 'root', 'parent': -1, 'deform': False}, {'name': 'spine', 'parent': 0, 'deform': True}, {'name': 'ik', 'parent': 0, 'deform': False}], 'rest': rest, 'clips': [],
            'meshes': [{'name': 'Low', 'node': 'Low', 'positions': CUBE, 'corners': corners, 'face_sizes': np.full(12, 3, np.uint32), 'face_materials': np.zeros(12, np.uint32), 'materials': [0],
                        'vertex_normals': (middle / np.linalg.norm(middle, axis=1, keepdims=True)).astype(np.float32), 'uv': [{'name': 'UVMap', 'values': np.random.default_rng(1).random((36, 2)).astype(np.float32)}],
                        'skin': {'offsets': np.arange(9, dtype=np.uint32), 'bones': np.tile([0, 1], 4).astype(np.uint32), 'weights': np.ones(8, np.float32)}, **more}]}


class ExportScene(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT / '_tmp', prefix='export-scene-')
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def opened(self, scene):
        with mock.patch.object(route.fbx, 'load', return_value=scene):
            return route.open_rig('rig.uzsource')

    def prepared(self, **more):
        scene, mesh = self.opened(cube())
        embedded = {k: self.work / f'embed/{k}.png' for k in ('BaseColor', 'Normal', 'ORM')}
        (self.work / 'embed').mkdir()
        for path in embedded.values():
            Image.new('RGBA', (4, 4), (90, 128, 255, 255)).save(path)
        return scene, mesh, route.prepare(scene, mesh, embedded, self.work, **more)

    def test_what_a_rig_must_be(self):
        two = cube()
        two['meshes'].append(two['meshes'][0])
        for scene, word in ((two, 'one skinned mesh'), (cube(materials=[0, 0]), 'one material'), (cube(face_sizes=np.full(9, 4)), 'no triangles')):
            with self.assertRaisesRegex(ValueError, word):
                self.opened(scene)

    def test_prepare_tells_the_rest_and_writes_the_source_of_the_levels(self):
        scene, mesh, folder = self.prepared(cutoff=.333)
        told = json.loads((self.work / 'prepare.json').read_text())
        self.assertEqual((told['tris'], told['verts'], told['height_m'], told['lod_source_vertices_parted']), (12, 8, 1., 0))
        self.assertEqual(set(told['bones']), {'root', 'spine'})                   # a control that holds nothing is no bone of the game
        self.assertEqual((told['bones']['spine']['parent'], told['bones']['spine']['head']), ('root', [0, 0, .5]))
        look = scene['materials'][0]
        self.assertEqual((folder, look['base_color_map'], look['alpha_cutoff'], look['two_sided']), (self.work / 'embed', 'BaseColor.png', .333, True))
        doc, _ = stage.glb_document(self.work / 'lod0-static.glb')
        self.assertFalse({'skins', 'materials', 'images'} & set(doc))
        triangles, uv = stage.glb_triangles(self.work / 'lod0-static.glb')[:2]
        np.testing.assert_allclose(triangles @ route.glb.UP, CUBE[FACES], atol=1e-6)
        np.testing.assert_allclose(uv.reshape(-1, 2), mesh['uv'][0]['values'], atol=1e-6)

    def test_a_level_takes_bones_weights_uv_and_normals(self):
        scene, mesh, _ = self.prepared()
        level, told = route.bind(scene, mesh, self.work / 'lod0-static.glb', 'Cube_LOD1')
        self.assertEqual((told['tris'], told['unweighted_vertices'], told['max_nearest_lod0_distance_m'], told['vertex_groups']), (12, 0, 0., 2))
        np.testing.assert_allclose(level['positions'][level['corners']], CUBE[FACES.ravel()], atol=1e-6)
        np.testing.assert_allclose(level['uv'][0]['values'], mesh['uv'][0]['values'], atol=1e-6)
        np.testing.assert_allclose(level['corner_normals'], mesh['corner_normals'], atol=2e-4)
        at = (level['positions'] @ [4, 2, 1]).round().astype(int)
        np.testing.assert_array_equal(level['skin']['bones'], at % 2)

    def test_a_level_without_normals_is_smooth(self):
        scene, mesh, _ = self.prepared()
        doc, blob = route.hair_mesh.read(self.work / 'lod0-static.glb')
        del doc['meshes'][0]['primitives'][0]['attributes']['NORMAL']
        with mock.patch.object(route.hair_mesh, 'read', return_value=(doc, blob)):
            level = route.bind(scene, mesh, self.work / 'lod0-static.glb', 'Cube_LOD1')[0]
        self.assertGreater((level['corner_normals'] * (level['positions'][level['corners']] - .5)).sum(1).min(), .4)       # outwards
        middle = CUBE - .5
        np.testing.assert_allclose(route.smooth(CUBE, FACES.ravel()), middle / np.linalg.norm(middle, axis=1, keepdims=True), atol=1e-6)

    def test_two_sheets_at_one_point_are_parted_only_where_they_weld(self):
        moved = route.part_coincident(CUBE, FACES)
        self.assertEqual(moved[1], 0)
        fan = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 0], [1, 0, 0], [0, 0, 1], [0, 0, -1]], np.float32)
        out, many = route.part_coincident(fan, [[0, 1, 2], [1, 0, 3], [4, 5, 6], [5, 4, 7]])
        self.assertEqual(many, 2)                                                # an edge with four faces: the second vertex of each of its ends
        np.testing.assert_array_equal(out[[0, 1, 2, 3, 6, 7]], fan[[0, 1, 2, 3, 6, 7]])
        np.testing.assert_allclose(np.linalg.norm(out[4:6] - fan[4:6], axis=1), 1e-4, rtol=1e-3)

    def test_distance_is_the_exact_largest_one(self):
        side = CUBE[FACES].astype(float)
        away = route.distance(side, side * [1, 1, 1.25])
        self.assertAlmostEqual(away['result_to_source_max_m'], .25, places=12)
        self.assertAlmostEqual(away['source_to_result_max_m'], .25, places=12)      # the middle of the old top lies nearer to the new one than to its sides
        self.assertEqual(away['max_m'], .25)
        self.assertLess(route.distance(side, side)['max_m'], 1e-12)

    def test_a_refused_file_is_told_in_the_report(self):
        scene, mesh, folder = self.prepared()
        with mock.patch.object(route.fbx, 'write', side_effect=RuntimeError('no program')):
            report = route.export(scene, mesh, folder, self.work / 'out', 'Cube')
        self.assertEqual((report['status'], report['failures']), ('fail', ['RuntimeError: no program']))
        self.assertEqual(json.loads((self.work / 'out/split-report.json').read_text()), report)

    def test_the_files_stand_in_the_report_as_the_receipt_reads_them(self):
        scene, mesh, folder = self.prepared()

        def write(_scene, out, *_flags):
            Path(out).write_bytes(b'fbx')
            return {'verification': {'ok': True}}
        with mock.patch.object(route.fbx, 'write', side_effect=write):
            report = route.export(scene, mesh, folder, self.work / 'out', 'Cube')
        self.assertEqual(report['status'], 'pass')
        for kind, entry in report['combined']['files'].items():
            self.assertEqual(stage.file_entry(self.work / 'out', entry)['sha256'], stage.sha256(self.work / f'out/SKM_Cube.{kind}'))
        self.assertEqual(report['combined']['vertex_groups'], 2)
        self.assertIsNotNone(stage.material_binding(self.work / 'out/SKM_Cube.glb'))

    def test_a_split_puts_every_face_in_one_part_and_refuses_a_label_without_one(self):
        labels = {'name': 'UV_region', 'domain': 'face', 'type': 'int', 'values': np.repeat([0, 1], 6)}
        scene, mesh = self.opened(cube())
        told = self.work / 'parts.json'
        for parts, fine in (({'Upper': [0], 'Lower': [1]}, True), ({'Upper': [0]}, False)):
            told.write_text(json.dumps({'id_attribute': 'UV_region', 'parts': parts}))
            with mock.patch.object(route, 'face_labels', return_value=labels['values']), \
                    mock.patch.object(route, 'export', side_effect=lambda s, m, f, out, name: {
                        'status': 'pass', 'combined': {'faces': len(m['face_sizes']), 'vertices': len(m['positions']), 'files': {}, 'vertex_groups': 1}}):
                if fine:
                    split = route.split_export(scene, mesh, None, self.work / 'out', 'X', told)
                    self.assertEqual({k: v['faces'] for k, v in split['parts'].items()}, {'Upper': 6, 'Lower': 6})
                    self.assertIs(split['every_face_in_exactly_one_part'], True)
                else:
                    split = route.split_export(scene, mesh, None, self.work / 'out2', 'X', told)
                    self.assertEqual((split['status'], 'parts' in split), ('fail', False))


if __name__ == '__main__':
    unittest.main()
