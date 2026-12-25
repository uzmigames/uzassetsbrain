"""region_low_uv_stage: islands from the region ID, one texture set, counts kept from high to low."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from Pipeline.retopology import region_low_uv_stage as stage

# A five-finger fixture high: a palm box and five separate finger cylinders (9 mm gaps), one object Mesh_0.
# Regions: per part and dominant normal axis; materials: palm 0, fingers 1.
FIXTURE = r'''
import bpy, bmesh, json, sys, numpy as np
from pathlib import Path
out = Path(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
parts = []
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.04)); palm = bpy.context.object
palm.scale = (0.125, 0.03, 0.08); bpy.ops.object.transform_apply(scale=True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=6); bpy.ops.object.mode_set(mode='OBJECT')
parts.append(palm)
for i in range(5):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.008, depth=0.06, location=(-0.05 + i * 0.025, 0, 0.11))
    f = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.subdivide(number_cuts=3); bpy.ops.object.mode_set(mode='OBJECT')
    parts.append(f)
part_of = np.concatenate([np.full(len(p.data.polygons), k) for k, p in enumerate(parts)])
for o in bpy.context.view_layer.objects: o.select_set(o in parts)
bpy.context.view_layer.objects.active = palm
bpy.ops.object.join(); high = bpy.context.object; high.name = high.data.name = 'Mesh_0'
normals = np.array([p.normal[:] for p in high.data.polygons])
axis = np.abs(normals).argmax(1) * 2 + (normals[np.arange(len(normals)), np.abs(normals).argmax(1)] > 0)
np.save(out / 'regions.npy', (part_of * 10 + axis).astype(np.int32))
np.save(out / 'labels.npy', (part_of > 0).astype(np.int8))
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'high.blend'))
'''


class PureParts(unittest.TestCase):
    def test_material_specks_take_the_surrounding_material(self):
        # strip 0 0 [1] 0 0 | 2 2 2: the single face of material 1 is vote noise inside material 0
        pairs = [(i, i + 1) for i in range(7)]
        material = [0, 0, 1, 0, 0, 2, 2, 2]
        area = np.ones(8)
        new, moved = stage.relabel_specks(8, pairs, material, area, min_area=2)
        self.assertEqual(moved, 1)
        self.assertEqual(new.tolist(), [0, 0, 0, 0, 0, 2, 2, 2])
        new, moved = stage.relabel_specks(8, pairs, material, area, min_area=1)
        self.assertEqual((moved, new.tolist()), (0, material))
        # material 1 as a big patch (4 faces) and a stray patch (1 face, 1/5 of material 1): the fraction removes
        # the stray only
        material = [1, 1, 1, 1, 0, 0, 1, 0, 0, 0]
        pairs = [(i, i + 1) for i in range(9)]
        new, moved = stage.relabel_specks(10, pairs, material, np.ones(10), min_area=0, min_fraction=0.25)
        self.assertEqual((moved, new.tolist()), (1, [1, 1, 1, 1, 0, 0, 0, 0, 0, 0]))

    def test_border_teeth_go_strips_stay(self):
        # a tooth: face 0 has two neighbours (1, 2) of island 1; a strip: faces 3-4-5 chained, each with one outside
        pairs = [(0, 1), (0, 2), (1, 2), (3, 4), (4, 5), (3, 6), (4, 7), (5, 8), (6, 7), (7, 8)]
        ids = np.array([0, 1, 1, 2, 2, 2, 3, 3, 3])
        same = np.zeros(9)
        self.assertEqual(stage.smooth_borders(9, pairs, ids, same).tolist(), [1, 1, 1, 2, 2, 2, 3, 3, 3])
        material = np.array([0, 1, 1, 0, 0, 0, 0, 0, 0])   # never across a material border
        self.assertEqual(stage.smooth_borders(9, pairs, ids, material)[0], 0)

    def test_loose_crumbs_are_found_by_area(self):
        # faces 0-2 one part, faces 3-4 a two-triangle shell
        pairs = [(0, 1), (1, 2), (3, 4)]
        drop = stage.crumbs(5, pairs, np.array([5.0, 5.0, 5.0, 0.01, 0.01]), min_area=0.25)
        self.assertEqual(drop.tolist(), [False, False, False, True, True])

    def test_a_dropped_section_count_fails(self):
        high = {'slices': [{'fraction': 0.1, 'sections': 1}, {'fraction': 0.9, 'sections': 5}]}
        self.assertEqual(stage.count_drops(high, {'slices': [{'fraction': 0.1, 'sections': 1},
                                                             {'fraction': 0.9, 'sections': 5}]}), [])
        self.assertEqual(stage.count_drops(high, {'slices': [{'fraction': 0.1, 'sections': 1},
                                                             {'fraction': 0.9, 'sections': 1}]}), [0.9])


class Commands(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=stage.ROOT / '_tmp')
        self.addCleanup(self.temp.cleanup)
        self.src = Path(self.temp.name).resolve()
        (self.src / 'high.blend').write_bytes(b'high')
        np.save(self.src / 'labels.npy', np.zeros(4, np.int8))
        np.save(self.src / 'regions.npy', np.zeros(4, np.int32))
        stage.write(self.src / 'legend.json', {'layers': [{'colour': 'red', 'rgb': [255, 0, 0]},
                                                          {'colour': 'blue', 'rgb': [0, 0, 255]}]})
        stage.write(self.src / 'spec.json', {'high': str(self.src / 'high.blend'), 'object': 'Mesh_0',
                                             'legend': str(self.src / 'legend.json'), 'materials': {'red': 'Skin'}})
        (self.src / 'Concept' / 'Parts').mkdir(parents=True)
        self.parts = {'legend': ['Skin', 'Blue'],
                      'materials': {'Skin': {'method': 'pattern', 'pattern': {'front': [0, -1, 0], 'parts': [
                                        {'name': 'head', 'segment': [[0, 0, 0.2], [0, 0, 0.6]], 'split': 'frontback'}]}},
                                    'Blue': {'method': 'panels', 'panels': {'min-panel-faces': 12}}}}
        stage.write(self.src / 'Concept' / 'Parts' / 'uv-parts-v2.json', self.parts)
        stage.write(self.src / 'Concept' / 'Parts' / 'uv-parts-v10.json', self.parts)
        self.args = argparse.Namespace(name='Dummy', material='Body', target_tris=40000, voxel=0.003,
                                       min_island_faces=24, margin=0.0052)

    def snapshot(self):
        inputs = stage.input_snapshot(self.src / 'spec.json', self.src / 'labels.npy', self.src / 'regions.npy')
        inputs['uv_parts'] = stage.uv_parts_snapshot(stage.uv_parts_path(self.src))
        return inputs

    def test_snapshot_pins_the_region_map(self):
        inputs = self.snapshot()
        self.assertEqual(set(inputs), {'spec', 'labels', 'regions', 'high', 'legend', 'uv_parts'})
        np.save(self.src / 'regions.npy', np.ones(4, np.int32))
        with self.assertRaisesRegex(ValueError, 'changed'):
            stage.base.unchanged(inputs)
        with self.assertRaisesRegex(ValueError, 'distinct'):
            stage.input_snapshot(self.src / 'spec.json', self.src / 'labels.npy', self.src / 'labels.npy')

    def test_uv_parts_config_by_convention_highest_version_or_explicit(self):
        self.assertEqual(stage.uv_parts_path(self.src).name, 'uv-parts-v10.json')      # v10 after v2, not text order
        explicit = self.src / 'Concept' / 'Parts' / 'uv-parts-v2.json'
        self.assertEqual(stage.uv_parts_path(self.src, explicit), explicit.resolve())
        (self.src / 'Concept' / 'Parts' / 'uv-parts-v10.json').unlink()
        (self.src / 'Concept' / 'Parts' / 'uv-parts-v2.json').unlink()
        with self.assertRaisesRegex(ValueError, 'uv-parts config absent'):
            stage.uv_parts_path(self.src)
        with self.assertRaisesRegex(ValueError, 'uv-parts config absent'):
            stage.uv_parts_path(self.src, self.src / 'missing.json')
        with self.assertRaisesRegex(ValueError, 'creature'):
            stage.uv_parts_path(None)

    def test_voxel_low_and_region_uv_never_chart_soup(self):
        inputs = self.snapshot()
        voxel = stage.voxel_command(self.args, inputs, self.src / 'work')
        self.assertIn(str(stage.ROOT / stage.VOXEL), voxel)
        self.assertEqual(voxel[voxel.index('--low') + 1], 'Dummy_Low')
        self.assertEqual(voxel[voxel.index('--high') + 1], 'Mesh_0')
        config = stage.uv_config(self.args, inputs, self.src)
        self.assertEqual(config['names'], ['Skin', 'Blue'])
        self.assertEqual(config['material'], 'Body')
        self.assertEqual({k: config[k] for k in stage.UV_DEFAULTS}, stage.UV_DEFAULTS)
        self.assertEqual({k: config[k] for k in stage.WELD_DEFAULTS}, stage.WELD_DEFAULTS)
        self.assertEqual(config['uv_parts'], inputs['uv_parts']['path'])
        self.args.max_p90 = 1.0
        with self.assertRaisesRegex(ValueError, 'knobs'):
            stage.uv_config(self.args, inputs, self.src)
        del self.args.max_p90
        self.args.weld_max_p90 = 0.5
        with self.assertRaisesRegex(ValueError, 'weld'):
            stage.uv_config(self.args, inputs, self.src)
        del self.args.weld_max_p90
        text = ' '.join(voxel + stage.uv_command(self.src / 'c.json')) + json.dumps(config)
        for banned in ('xatlas', 'smart_project', '--thin-sheet', 'decimate'):
            self.assertNotIn(banned, text)

    def test_every_legend_material_needs_a_method_in_the_uv_parts(self):
        inputs = self.snapshot()
        del self.parts['materials']['Blue']
        stage.write(self.src / 'Concept' / 'Parts' / 'uv-parts-v10.json', self.parts)
        inputs['uv_parts'] = stage.uv_parts_snapshot(stage.uv_parts_path(self.src))
        with self.assertRaisesRegex(ValueError, 'no method for'):
            stage.uv_config(self.args, inputs, self.src)
        self.parts['materials']['Blue'] = {'method': 'xatlas'}
        stage.write(self.src / 'Concept' / 'Parts' / 'uv-parts-v10.json', self.parts)
        inputs['uv_parts'] = stage.uv_parts_snapshot(stage.uv_parts_path(self.src))
        with self.assertRaisesRegex(ValueError, 'method must be one of'):
            stage.uv_config(self.args, inputs, self.src)
        self.parts['materials']['Blue'] = {'method': 'panels'}
        self.parts['legend'] = ['Skin', 'Cloth']
        stage.write(self.src / 'Concept' / 'Parts' / 'uv-parts-v10.json', self.parts)
        inputs['uv_parts'] = stage.uv_parts_snapshot(stage.uv_parts_path(self.src))
        with self.assertRaisesRegex(ValueError, 'legend differs'):
            stage.uv_config(self.args, inputs, self.src)
        del inputs['uv_parts']
        with self.assertRaisesRegex(ValueError, 'uv-parts config missing'):
            stage.uv_config(self.args, inputs, self.src)

    def test_one_safe_texture_set(self):
        inputs = self.snapshot()
        for bad in ('Body,Hair', '../x', ''):
            self.args.material = bad
            with self.assertRaises(ValueError):
                stage.uv_config(self.args, inputs, self.src)


@unittest.skipUnless(stage.base.BLENDER.is_file(), 'Blender not installed')
class BlenderFixture(unittest.TestCase):
    def test_five_fingers_kept_one_set_region_islands(self):
        with tempfile.TemporaryDirectory(dir=stage.ROOT / '_tmp') as temp:
            src = Path(temp).resolve()
            made = subprocess.run([str(stage.base.BLENDER), '-b', '--factory-startup', '--python-exit-code', '2',
                                   '--python-expr', FIXTURE, '--', str(src)], capture_output=True, text=True, timeout=300)
            self.assertEqual(made.returncode, 0, made.stdout[-800:] + made.stderr[-800:])
            stage.write(src / 'legend.json', {'layers': [{'colour': 'red', 'rgb': [200, 60, 50]},
                                                         {'colour': 'blue', 'rgb': [50, 60, 200]}]})
            stage.write(src / 'spec.json', {'high': str(src / 'high.blend'), 'object': 'Mesh_0',
                                            'legend': str(src / 'legend.json'),
                                            'materials': {'red': 'Skin', 'blue': 'Cloth'}})
            inputs = stage.input_snapshot(src / 'spec.json', src / 'labels.npy', src / 'regions.npy')
            # the palm as a sewing pattern on its axis (front/back), the fingers as rigid panels; both welded
            (src / 'Concept' / 'Parts').mkdir(parents=True)
            stage.write(src / 'Concept' / 'Parts' / 'uv-parts-v1.json', {
                'legend': ['Skin', 'Cloth'],
                'materials': {'Skin': {'method': 'pattern', 'pattern': {'front': [0, -1, 0], 'min_faces': 12, 'parts': [
                                  {'name': 'palm', 'segment': [[0, 0, 0.0], [0, 0, 0.08]], 'split': 'frontback',
                                   'solid': True}]}},
                              'Cloth': {'method': 'panels', 'panels': {'min-panel-faces': 12}}}})
            inputs['uv_parts'] = stage.uv_parts_snapshot(stage.uv_parts_path(src))
            a = argparse.Namespace(name='Fixture', material='Body', target_tris=8000, voxel=0.002,
                                   min_island_faces=12, margin=0.0052)
            out = src / 'attempt'
            stage.run_phases(a, inputs, datetime.now(timezone.utc) + timedelta(minutes=10), out)
            report = stage.read(out / 'low' / 'report.json')
            self.assertEqual(report['texture_set_count'], 1)
            self.assertEqual(report['texture_sets'], ['Body'])
            self.assertEqual(report['region_uv']['islands_mixing_ids'], 0)
            self.assertEqual(report['region_uv']['pack_rotation'], 'none')
            chain = report['region_uv']['per_material_chain']
            self.assertEqual((chain['Skin']['method'], chain['Cloth']['method']), ('pattern', 'panels'))
            for record in chain.values():
                self.assertIn('merges', record['weld'])
                self.assertEqual(record['weld']['max_tris'], stage.WELD_DEFAULTS['weld_max_tris'])
            self.assertLessEqual(report['region_uv']['one_triangle_islands'], report['region_uv']['micro_islands_1_3_tris'])
            self.assertEqual(report['materials']['Skin'] > 0 and report['materials']['Cloth'] > 0, True)
            counts = report['construction_counts']
            self.assertEqual(counts['slices_with_fewer_sections'], 0, counts['slices_dropped'])
            self.assertEqual(max(s['sections'] for s in counts['low']['slices']), 5)
            uv = report['uv_validation']
            self.assertEqual((uv['exact_overlap_pairs'], uv['uv_flipped_triangles'],
                              uv['uv_outside_unit_square_triangles']), (0, 0, 0))
            self.assertLess(report['region_uv']['islands'], 200)
            for name in ('low/low.blend', 'low/id-map.png', 'review/layout-id.png',
                         'review/id-lit-front.png', 'review/regions-three_quarter.png'):
                self.assertTrue((out / name).is_file(), name)


if __name__ == '__main__':
    unittest.main()
