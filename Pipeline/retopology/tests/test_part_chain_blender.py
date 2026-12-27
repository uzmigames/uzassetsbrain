"""End-to-end fixture of the part chain: clay views, colour-ID labels, low with one UV set per material, bake.

A synthetic high (a box with a raised band) carries known face labels; ID views rendered from those labels must give
them back, the low must keep both materials at the density floor, and the bake must hit the high everywhere.
Runs Blender headless; skipped when Blender is not installed.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'

FIXTURE = r'''
import sys
from pathlib import Path
import bmesh, bpy
import numpy as np
out = Path(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.20, 0.08, 0.30), verts=bm.verts)
band = bmesh.new()
bmesh.ops.create_cube(band, size=1.0)
bmesh.ops.scale(band, vec=(0.22, 0.10, 0.05), verts=band.verts)
me = bpy.data.meshes.new('Mesh_0'); bm.to_mesh(me)
me2 = bpy.data.meshes.new('band'); band.to_mesh(me2)
ob = bpy.data.objects.new('Mesh_0', me); bpy.context.scene.collection.objects.link(ob)
ob2 = bpy.data.objects.new('band', me2); bpy.context.scene.collection.objects.link(ob2)
for o in (ob, ob2):
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    mod = o.modifiers.new('sub', 'SUBSURF'); mod.subdivision_type = 'SIMPLE'; mod.levels = 4
    bpy.ops.object.modifier_apply(modifier=mod.name)
    o.select_set(False)
truth = np.concatenate([np.zeros(len(me.polygons), np.int8), np.ones(len(me2.polygons), np.int8)])
for o in bpy.context.view_layer.objects:
    o.select_set(o in (ob, ob2))
bpy.context.view_layer.objects.active = ob
bpy.ops.object.join()
ob.scale = (0.5, 0.5, 0.5)                     # an import scale in the object matrix, as Meshy highs carry
np.save(out / 'truth.npy', truth)
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'high.blend'))
print('FIXTURE', len(ob.data.polygons))
'''

ID_RENDER = r'''
import json, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
a = sys.argv[sys.argv.index('--') + 1:]
high, cams_path, truth_path, out = Path(a[0]), Path(a[1]), Path(a[2]), Path(a[3])
bpy.ops.wm.open_mainfile(filepath=str(high))
ob = bpy.data.objects['Mesh_0']
truth = np.load(truth_path)
me = ob.data
me.materials.clear()
for c in ((1, 0, 0, 1), (0, 1, 0, 1)):
    m = bpy.data.materials.new('c'); m.diffuse_color = c; me.materials.append(m)
me.polygons.foreach_set('material_index', truth.astype(np.int32))
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'FLAT'
scene.display.shading.color_type = 'MATERIAL'
scene.world = scene.world or bpy.data.worlds.new('W'); scene.world.color = (0, 0, 0)
scene.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); scene.collection.objects.link(cam); scene.camera = cam
cam.data.type = 'ORTHO'
for name, c in json.loads(cams_path.read_text())['views'].items():
    r, u, f = (Vector(c[k]) for k in ('right', 'up', 'forward'))
    cam.matrix_world = Matrix.Translation(Vector(c['location'])) @ Matrix((r, u, -f)).transposed().to_4x4()
    cam.data.ortho_scale = c['ortho_scale']
    scene.render.resolution_x, scene.render.resolution_y = c['resolution']
    scene.render.filepath = str(out / f'id-{name}.png')
    bpy.ops.render.render(write_still=True)
'''


def single_face_islands(report):
    """Faces the unwrap left overlapping or mirrored and cut out as single-face islands, from the report."""
    total = 0
    for method in report['unwrap'].values():
        for part in method.split(', '):
            if part.endswith('made single-face islands'):
                total += int(part.split()[0])
    return total


def blender(*args, timeout=900):
    proc = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', *args],
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        raise AssertionError(proc.stdout[-3000:] + proc.stderr[-3000:])
    return proc.stdout


@unittest.skipUnless(Path(BLENDER).is_file(), 'Blender not installed')
class PartChainFixture(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='part-chain-', dir=ROOT / 'Pipeline' / 'retopology' / 'tests'))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_labels_low_uv_and_bake_recover_the_known_materials(self):
        d = self.dir
        (d / 'fixture.py').write_text(FIXTURE, encoding='utf-8')
        (d / 'idrender.py').write_text(ID_RENDER, encoding='utf-8')
        blender('--python', str(d / 'fixture.py'), '--', str(d))
        rel = lambda p: str(Path(p).resolve().relative_to(ROOT)).replace('\\', '/')
        (d / 'legend.json').write_text(json.dumps({'schema': 'material-id-legend-v1', 'background_rgb': [0, 0, 0],
            'layers': [{'colour': 'RED', 'rgb': [255, 0, 0], 'layer': 'box'},
                       {'colour': 'GREEN', 'rgb': [0, 255, 0], 'layer': 'band'}]}), encoding='utf-8')
        (d / 'high-spec.json').write_text(json.dumps({'high': rel(d / 'high.blend')}), encoding='utf-8')
        blender('--python', str(ROOT / 'Pipeline/generation/part_views_blender.py'), '--', '--high', str(d / 'high-spec.json'),
                '--out', str(d / 'clay'), '--resolution', '512')
        blender('--python', str(d / 'idrender.py'), '--', str(d / 'high.blend'), str(d / 'clay/cameras.json'),
                str(d / 'truth.npy'), str(d / 'clay'))
        views = [{'camera': v, 'image': rel(d / f'clay/id-{v}.png')}
                 for v in ('front', 'back', 'left', 'right', 'top', 'bottom', 'three_quarter')]
        spec = {'high': rel(d / 'high.blend'), 'object': 'Mesh_0', 'legend': rel(d / 'legend.json'),
                'materials': {'RED': 'Box', 'GREEN': 'Band'}, 'cameras': rel(d / 'clay/cameras.json'), 'views': views}
        (d / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
        blender('--python', str(ROOT / 'Pipeline/generation/part_id_labels_blender.py'), '--', '--spec',
                str(d / 'spec.json'), '--out', str(d / 'labels'), '--regions-deg', '20')
        labels, truth = np.load(d / 'labels/labels.npy'), np.load(d / 'truth.npy')
        self.assertGreater(float((labels == truth).mean()), 0.95)
        blender('--python', str(ROOT / 'Pipeline/retopology/part_low_uv_blender.py'), '--', '--spec', str(d / 'spec.json'),
                '--labels', str(d / 'labels/labels.npy'), '--out', str(d / 'low'), '--target-faces', '1500',
                '--voxel', '0.004', '--resolution', '4096', '--name', 'Fixture')
        low = json.loads((d / 'low/low-report.json').read_text(encoding='utf-8'))
        self.assertEqual(set(low['texture_sets']), {'Box', 'Band'})
        for name, entry in low['texture_sets'].items():
            self.assertTrue(entry['floor_met'], name)
        self.assertLessEqual(single_face_islands(low), 0.01 * low['faces'])
        # thin-sheet path (voxel remesh, collapse, no nearest-point moves, labels on the facing surface)
        blender('--python', str(ROOT / 'Pipeline/retopology/part_low_uv_blender.py'), '--', '--spec', str(d / 'spec.json'),
                '--labels', str(d / 'labels/labels.npy'), '--out', str(d / 'low-sheet'), '--target-faces', '1500',
                '--voxel', '0.004', '--method', 'voxel-decimate', '--thin-sheet', '--seam-angle', '180', '--unwrap', 'xatlas', '--cull-hidden', '64:3',
                '--max-island-share', '4', '--resolution', '4096', '--name', 'Fixture')
        sheet = json.loads((d / 'low-sheet/low-report.json').read_text(encoding='utf-8'))
        self.assertTrue(sheet['thin_sheet'])
        self.assertEqual(set(sheet['texture_sets']), {'Box', 'Band'})
        for name, entry in sheet['texture_sets'].items():
            self.assertTrue(entry['floor_met'], name)
        self.assertTrue(all(n > 0 for n in sheet['materials'].values()))
        self.assertLessEqual(single_face_islands(sheet), 0.01 * sheet['faces'])
        # garment panels: one material for both ID layers (each face keeps its layer), seams at folds, ID borders and
        # panel cuts, tubes opened, islands upright, no overlaps left to single faces
        blender('--python', str(ROOT / 'Pipeline/retopology/part_low_uv_blender.py'), '--', '--spec', str(d / 'spec.json'),
                '--labels', str(d / 'labels/labels.npy'), '--out', str(d / 'low-panels'), '--target-faces', '1500',
                '--method', 'decimate', '--thin-sheet', '--seam-angle', '150', '--unwrap', 'panels', '--panel-cuts', '0.03,0',
                '--material-groups', 'All=Box,Band', '--max-island-share', '1', '--set-occupancy', '0.6',
                '--resolution', '4096', '--name', 'Fixture')
        panels = json.loads((d / 'low-panels/low-report.json').read_text(encoding='utf-8'))
        self.assertEqual(set(panels['texture_sets']), {'All'})
        self.assertEqual(panels['material_groups'], {'All': ['Box', 'Band']})
        self.assertTrue(panels['texture_sets']['All']['floor_met'])
        self.assertIn('panels:', next(iter(panels['unwrap'].values())))
        self.assertLessEqual(single_face_islands(panels), 0.01 * panels['faces'])
        ids = blender(str(d / 'low-panels/low.blend'), '--python-expr',
                      "import bpy, numpy as np; me = bpy.data.objects['Fixture_Low'].data; at = me.attributes['id_layer']; "
                      "v = np.empty(len(at.data), np.int64); at.data.foreach_get('value', v); "
                      "print('IDS', sorted(set(v.tolist())), 'ID' in me.color_attributes)")
        self.assertIn('IDS [0, 1] True', ids)
        # xatlas pages: xatlas packs its charts into 512 pages at the floor, one texture set per page, all at the floor
        blender('--python', str(ROOT / 'Pipeline/retopology/part_low_uv_blender.py'), '--', '--spec', str(d / 'spec.json'),
                '--labels', str(d / 'labels/labels.npy'), '--out', str(d / 'low-pages'), '--target-faces', '1500',
                '--voxel', '0.004', '--unwrap', 'xatlas-pages', '--material-groups', 'All=Box,Band',
                '--resolution', '512', '--min-density', '30', '--name', 'Fixture')
        pages = json.loads((d / 'low-pages/low-report.json').read_text(encoding='utf-8'))
        self.assertGreater(len(pages['texture_sets']), 1)
        self.assertTrue(all(name.startswith('All_') for name in pages['texture_sets']), pages['texture_sets'])
        for name, entry in pages['texture_sets'].items():
            self.assertTrue(entry['floor_met'], json.dumps(pages['texture_sets']))
        self.assertIn('xatlas pages:', next(iter(pages['unwrap'].values())))
        # a floor the box cannot reach in one tile: the fewest sets that all reach it, none under it (small xatlas
        # charts, as on the cloth parts; one island larger than a tile at the floor cannot be split into sets)
        blender('--python', str(ROOT / 'Pipeline/retopology/part_low_uv_blender.py'), '--', '--spec', str(d / 'spec.json'),
                '--labels', str(d / 'labels/labels.npy'), '--out', str(d / 'low-split'), '--target-faces', '1500',
                '--voxel', '0.004', '--unwrap', 'xatlas', '--resolution', '512', '--min-density', '30', '--name', 'Fixture')
        split = json.loads((d / 'low-split/low-report.json').read_text(encoding='utf-8'))
        self.assertGreater(len(split['texture_sets']), 2)
        for name, entry in split['texture_sets'].items():
            self.assertTrue(entry['floor_met'], json.dumps({'sets': split['texture_sets'], 'capped': split['capped_sets'],
                                                            'split': split['split_sets']}))
        blender('--python', str(ROOT / 'Pipeline/archive/blender/painting/part_bake_sets_blender.py'), '--', '--low', str(d / 'low/low.blend'),
                '--spec', str(d / 'spec.json'), '--out', str(d / 'bake'), '--resolution', '256', '--ao-samples', '4', '--batch', '1',
                '--device', 'cpu')
        bake = json.loads((d / 'bake/bake-report.json').read_text(encoding='utf-8'))
        for name, entry in bake['sets'].items():
            self.assertEqual(entry['normal_misses'], 0, name)
            self.assertEqual(entry['ao_misses'], 0, name)
            lo, hi = entry['normal_range']
            self.assertGreater(hi - lo, 0.05, name)


if __name__ == '__main__':
    unittest.main()
