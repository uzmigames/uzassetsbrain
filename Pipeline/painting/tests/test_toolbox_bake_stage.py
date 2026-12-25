"""Toolbox bake stage of the recipes: the toolbox command, its report summary, the map renaming and checks,
and one headless run (Blender + UzAsset3D.exe bake.maps at 512 px) on a bumpy torus high over a smooth torus low."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/painting'))
import toolbox_bake_stage as stage  # noqa: E402

BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = r'''
import bpy, math, sys
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_torus_add(major_radius=0.1, minor_radius=0.025, major_segments=48, minor_segments=24)
low = bpy.context.object
low.name = low.data.name = 'Fixture_Low'
low.data.materials.append(bpy.data.materials.new('Body'))
for p in low.data.polygons:
    p.use_smooth = True
low.location = (0, 0, 0.05)
bpy.ops.wm.save_as_mainfile(filepath=out + '/low.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_torus_add(major_radius=0.1, minor_radius=0.025, major_segments=384, minor_segments=192)
high = bpy.context.object
high.name = 'Mesh_0'
me = high.data
for v in me.vertices:
    a = math.atan2(v.co.y, v.co.x)
    ring = math.hypot(v.co.x, v.co.y) - 0.1
    b = math.atan2(v.co.z, ring)
    v.co += v.normal * 0.001 * math.sin(24 * a) * math.sin(8 * b)
for p in me.polygons:
    p.use_smooth = True
high.location = (0, 0, 0.05)
bpy.ops.wm.save_as_mainfile(filepath=out + '/high.blend')
import json, numpy as np
labels = np.array([0 if p.center.z > 0 else 1 for p in me.polygons], np.int64)   # top: cloth, bottom: steel
np.save(out + '/labels.npy', labels)
open(out + '/legend.json', 'w').write(json.dumps({'layers': [{'colour': 'red', 'rgb': [200, 30, 30]}, {'colour': 'grey', 'rgb': [128, 128, 128]}]}))
open(out + '/spec.json', 'w').write(json.dumps({'materials': {'red': 'Cloth', 'grey': 'Steel'}}))
print('TORUS_FIXTURE')
'''


def args(**kw):
    base = dict(resolution=4096, cage=0.006, ray=0.014, ao_samples=64, ao_distance=0.25, min_coverage=0.995)
    return types.SimpleNamespace(**{**base, **kw})


class PureParts(unittest.TestCase):
    def test_adopted_toolbox_command(self):
        argv = stage.toolbox_command('low.glb', 'high.glb', 'maps/toolbox', args())
        self.assertEqual(argv[1:3], ['op', 'bake.maps'])
        for flag, value in (('--resolution', '4096'), ('--cage', '0.006'), ('--ray', '0.014'), ('--ao-samples', '64'),
                            ('--ao-distance', '0.25'), ('--min-coverage', '0.995')):
            self.assertEqual(argv[argv.index(flag) + 1], value)
        for flag in ('--averaged-high-normals', '--miss', '--allow-failed'):
            self.assertIn(flag, argv)
        self.assertEqual([argv[i + 1] for i, a in enumerate(argv) if a == '--source'], ['low=low.glb', 'high=high.glb'])

    def test_summary_of_a_toolbox_report(self):
        report = {'bake_contract': 'uzasset.bake/1', 'diagnostics_pass': True, 'scale_check': {'passed': True},
                  'summary': {'coverage': 0.9997, 'inside': 10000, 'misses': 3, 'maps_published': True},
                  'tiles': {'coverage': 0.9997, 'udim': 1001}}
        s = stage.toolbox_summary(report)
        self.assertEqual((s['diagnostics_pass'], s['maps_published'], s['scale_check_passed'], s['tiles']),
                         (True, True, True, 1))
        self.assertAlmostEqual(s['coverage_min'], 0.9997)
        self.assertAlmostEqual(s['miss_fraction'], 0.0003)
        s = stage.toolbox_summary({'summary': {}, 'tiles': []})
        self.assertEqual((s['diagnostics_pass'], s['coverage_min'], s['miss_fraction']), (False, 0.0, 1.0))

    def test_failures_name_every_gate(self):
        good = {'diagnostics_pass': True, 'scale_check_passed': True, 'coverage': 0.999, 'coverage_min': 0.999,
                'miss_fraction': 0.001}
        self.assertEqual(stage.failures_of(good, {'empty': 0, 'empty_maps': []}, 8, args()), [])
        bad = dict(good, diagnostics_pass=False, coverage_min=0.9, miss_fraction=0.1)
        failures = stage.failures_of(bad, {'empty': 1, 'empty_maps': ['AO']}, 7, args())
        self.assertEqual(len(failures), 5)

    def test_toolbox_id_palette_and_region_names(self):
        self.assertEqual(stage.material_id_color(0), (255, 0, 0))
        self.assertEqual(stage.material_id_color(1), (0, 73, 255))
        self.assertEqual(len({stage.material_id_color(d) for d in range(12)}), 12)
        legend = {'layers': [{'colour': 'red'}, {'colour': 'grey'}]}
        self.assertEqual(stage.region_names({'materials': {'red': 'Cloth'}}, legend), ['Cloth', 'Grey'])
        with self.assertRaises(ValueError):
            stage.region_names({'materials': {'red': 'Grey'}}, legend)
        materials = [{'name': 'Steel'}, {'name': 'Cloth'}]
        legend = stage.id_legend(['Cloth', 'Steel', 'Gem'], materials, [10, 5, 0])
        self.assertEqual({n: e['domain'] for n, e in legend.items()}, {'Cloth': 1, 'Steel': 0})

    def test_legend_colours_are_the_material_colours_and_unique(self):
        legend = {'layers': [{'colour': 'red', 'rgb': [200, 30, 30]}, {'colour': 'grey', 'rgb': [128, 128, 128]}]}
        self.assertEqual(stage.region_rgb(legend), [[200, 30, 30], [128, 128, 128]])
        with self.assertRaisesRegex(ValueError, 'share one rgb'):
            stage.region_rgb({'layers': [{'colour': 'a', 'rgb': [1, 2, 3]}, {'colour': 'b', 'rgb': [1, 2, 3]}]})
        with self.assertRaisesRegex(ValueError, 'rgb list'):
            stage.region_rgb({'layers': [{'colour': 'a', 'rgb': [1.0, 2, 3]}]})
        materials = [{'name': 'Cloth', 'pbrMetallicRoughness': {'baseColorFactor': [200 / 255, 30 / 255, 30 / 255, 1]}},
                     {'name': 'Steel', 'pbrMetallicRoughness': {'baseColorFactor': [0.5, 0.5, 0.5, 1]}}]
        legend = stage.id_legend(['Cloth', 'Steel'], materials, [10, 5], [[200, 30, 30], [128, 128, 128]])
        self.assertEqual(legend['Cloth']['material_rgb'], [200, 30, 30])
        self.assertEqual(legend['Cloth']['glb_base_color'], [200, 30, 30])
        self.assertTrue(legend['Cloth']['material_colour_ok'])
        self.assertEqual(legend['Steel']['glb_base_color'], [128, 128, 128])
        self.assertTrue(legend['Steel']['material_colour_ok'])
        legend = stage.id_legend(['Cloth'], materials[:1], [10], [[10, 10, 10]])   # the GLB carries another colour
        self.assertFalse(legend['Cloth']['material_colour_ok'])

    def test_the_skirt_goes_on_only_at_the_rim_of_an_open_sheet(self):
        n = 11                                                      # a 40 cm sheet, 4 cm squares
        points = np.array([(x * .04, y * .04, 0) for y in range(n) for x in range(n)], float)
        at = lambda x, y: y * n + x
        faces = np.array([t for y in range(n - 1) for x in range(n - 1)
                          for t in ((at(x, y), at(x + 1, y), at(x + 1, y + 1)), (at(x, y), at(x + 1, y + 1), at(x, y + 1)))])
        inside = lambda c: (c[:, 0] > .02) & (c[:, 0] < .38) & (c[:, 1] > .02) & (c[:, 1] < .38)
        hole = lambda c: np.hypot(c[:, 0] - .2, c[:, 1] - .2) < .03
        P, T, facts = stage.sheet_skirt(points, faces, lambda c, normal: inside(c) & ~hole(c))
        centre = P[T].mean(1)
        self.assertFalse((np.hypot(centre[:, 0] - .2, centre[:, 1] - .2) < .06).any())           # the hole is not hidden
        self.assertAlmostEqual(facts['missing_beyond_reach_share'], np.pi * .03 ** 2 / .16, delta=.003)
        self.assertAlmostEqual(facts['share_of_sheet_area'], 1 - .36 ** 2 / .16, delta=.02)
        self.assertGreater(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])[:, 2].min(), 0)   # the sheet's side
        P, T, facts = stage.sheet_skirt(points, faces, lambda c, normal: np.ones(len(c), bool))
        self.assertEqual((len(T), facts['faces']), (0, 0))

    def test_a_closed_solid_is_no_open_sheet(self):
        points = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], float)
        faces = np.array([(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)])
        with self.assertRaises(ValueError):
            stage.sheet_skirt(points, faces, lambda c, normal: np.zeros(len(c), bool))

    def test_id_check_finds_each_region_colour(self):
        with tempfile.TemporaryDirectory() as temp:
            img = np.zeros((8, 8, 3), np.uint8)
            img[:4] = stage.material_id_color(0)
            Image.fromarray(img).save(Path(temp) / 'id.png')
            legend = stage.id_legend(['A', 'B', 'C'], [{'name': 'A'}, {'name': 'B'}, {'name': 'C'}], [5000, 5000, 1])
            result = stage.id_check([Path(temp) / 'id.png'], legend)
            self.assertEqual((result['missing_materials'], result['small_materials_absent']), (['B'], ['C']))

    def test_rename_and_check_maps(self):
        with tempfile.TemporaryDirectory() as temp:
            tb, maps = Path(temp) / 'maps/toolbox', Path(temp) / 'maps'
            tb.mkdir(parents=True)
            rng = np.random.default_rng(0)
            files = []
            for key in stage.CHECKED + stage.PRESENT:
                name = f'bake_1001_{key}.png'
                if key in ('Normal', 'WorldNormal', 'Position'):
                    rgb = np.dstack([rng.integers(100, 160, (64, 64)), rng.integers(100, 160, (64, 64)),
                                     np.full((64, 64), 250)]).astype(np.uint8)
                    Image.fromarray(rgb).save(tb / name)
                else:
                    Image.fromarray(rng.integers(0, 255, (64, 64)).astype(np.uint8)).save(tb / name)
                files.append(name)
            renamed = stage.rename_maps(files, tb, maps, 'Fixture_Body')
            self.assertTrue((maps / 'Fixture_Body_1001_Normal.png').is_file())
            self.assertFalse((tb / 'bake_1001_Normal.png').exists())
            checked, summary = stage.map_checks(renamed)
            self.assertEqual(summary, {'count': 6, 'empty': 0, 'empty_maps': []})
            Image.fromarray(np.full((64, 64), 255, np.uint8)).save(maps / 'Fixture_Body_1001_AO.png')
            _, summary = stage.map_checks(renamed)
            self.assertEqual(summary['empty_maps'], ['AO'])
            with self.assertRaises(ValueError):
                stage.rename_maps(['weird.png'], tb, maps, 'X')


@unittest.skipUnless(BLENDER.is_file() and stage.TOOLBOX.is_file(), 'Blender or the toolbox not installed')
class HeadlessRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / '_tmp').mkdir(exist_ok=True)
        cls.dir = Path(tempfile.mkdtemp(prefix='toolbox-bake-test-', dir=ROOT / '_tmp'))
        script = cls.dir / 'fixture.py'
        script.write_text(FIXTURE, encoding='utf8')
        fx = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script),
                             '--', str(cls.dir)], capture_output=True, text=True, timeout=600)
        assert 'TORUS_FIXTURE' in fx.stdout, fx.stdout[-2000:] + fx.stderr[-2000:]
        cls.code = stage.main(['--out', str(cls.dir / 'stage'), '--low', str(cls.dir / 'low.blend'),
                               '--high', str(cls.dir / 'high.blend'), '--name', 'Fixture', '--set', 'Body',
                               *cls.regions(), '--resolution', '512', '--ao-samples', '16'])
        cls.report = json.loads((cls.dir / 'stage/maps/bake-report.json').read_text(encoding='utf8'))

    @classmethod
    def regions(cls):
        return ['--labels', str(cls.dir / 'labels.npy'), '--legend', str(cls.dir / 'legend.json'),
                '--spec', str(cls.dir / 'spec.json')]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_id_map_is_the_high_region_id(self):
        id_map = self.report['id_map']
        self.assertEqual(id_map['missing_count'], 0, json.dumps(id_map))
        self.assertEqual(sorted(id_map['legend']), ['Cloth', 'Steel'])
        colours = {n: tuple(e['rgb']) for n, e in id_map['legend'].items()}
        self.assertEqual(len(set(colours.values())), 2)
        self.assertTrue(all(e['in_id_map'] for e in id_map['legend'].values()))
        # the derived high carries the legend colour per region material: read back from the exported GLB
        self.assertEqual({n: e['material_rgb'] for n, e in id_map['legend'].items()},
                         {'Cloth': [200, 30, 30], 'Steel': [128, 128, 128]})
        self.assertEqual({n: e['glb_base_color'] for n, e in id_map['legend'].items()},
                         {'Cloth': [200, 30, 30], 'Steel': [128, 128, 128]})
        self.assertEqual(id_map['material_colour_mismatch'], [])
        exports = self.report['exports']
        self.assertGreater(Path(exports['high_regions_fbx']['path']).stat().st_size, 1000)   # UzPainter's fallback high
        self.assertTrue(Path(exports['high_regions_fbx']['path']).name.endswith('.fbx'))

    def test_passes_with_every_map(self):
        self.assertEqual(self.code, 0, json.dumps(self.report.get('failures')))
        self.assertEqual(self.report['status'], 'pass')
        self.assertTrue(self.report['toolbox']['diagnostics_pass'])
        self.assertGreaterEqual(self.report['toolbox']['coverage_min'], 0.995)
        self.assertEqual(self.report['maps_check']['empty'], 0)
        self.assertEqual(self.report['review_pairs_count'], 8)

    def test_outputs_named_as_the_recipe(self):
        out = self.dir / 'stage'
        self.assertEqual([p.name for p in (out / 'export').glob('*_Low.fbx')], ['Fixture_Low.fbx'])
        for key in stage.CHECKED + stage.PRESENT:
            self.assertEqual(len(list((out / 'maps').glob(f'*_{key}.png'))), 1, key)
        self.assertTrue((out / 'maps/toolbox/report.json').is_file())
        self.assertEqual(len(list((out / 'review').glob('bake-*.png'))), 8)

    def test_other_meshes_in_the_low_refused(self):
        bad = self.dir / 'bad'
        bad.mkdir()
        expr = ("import bpy; bpy.ops.wm.open_mainfile(filepath=r'%s'); bpy.ops.mesh.primitive_cube_add(); "
                "bpy.ops.wm.save_as_mainfile(filepath=r'%s')") % (self.dir / 'low.blend', bad / 'low.blend')
        subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-expr', expr], capture_output=True, timeout=300)
        code = stage.main(['--out', str(bad / 'stage'), '--low', str(bad / 'low.blend'), '--high', str(self.dir / 'high.blend'),
                           '--name', 'Fixture', '--set', 'Body', *self.regions(), '--resolution', '64', '--ao-samples', '1'])
        self.assertEqual(code, 1)
        report = json.loads((bad / 'stage/maps/bake-report.json').read_text(encoding='utf8'))
        self.assertIn('exactly one mesh', ' '.join(report['failures']))


if __name__ == '__main__':
    unittest.main()
