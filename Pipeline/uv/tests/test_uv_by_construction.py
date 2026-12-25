"""Part assignment of uv_by_construction.py: every material on the low gets one proven method, the weld after it,
nothing else; and the pack of uv_fold_repair_pack.py without rotation."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uv_by_construction as ubc  # noqa: E402

PATTERN = {'parts': [{'name': 'torso', 'segment': [[0, 0, -0.2], [0, 0, 0.2]], 'split': 'frontback'}]}
CONFIG = {'legend': ['Skin', 'Cloth', 'Steel'],
          'materials': {'Skin': {'method': 'pattern', 'pattern': PATTERN},
                        'Cloth': {'method': 'pattern', 'pattern': PATTERN},
                        'Steel': {'method': 'panels', 'panels': {'min-panel-faces': 24}}}}


class PlanTests(unittest.TestCase):
    def test_runs_follow_the_legend_and_skip_absent_materials(self):
        runs = ubc.plan(CONFIG, {'Steel', 'Skin'})
        self.assertEqual([(n, m) for n, m, _, _ in runs], [('Skin', 'pattern'), ('Steel', 'panels')])

    def test_material_on_the_low_without_a_method_fails(self):
        cfg = {'legend': CONFIG['legend'], 'materials': {'Skin': CONFIG['materials']['Skin']}}
        with self.assertRaises(ValueError):
            ubc.plan(cfg, {'Skin', 'Steel'})

    def test_unknown_method_or_material_fails(self):
        with self.assertRaises(ValueError):
            ubc.plan({'legend': ['Skin'], 'materials': {'Skin': {'method': 'xatlas'}}}, {'Skin'})
        with self.assertRaises(ValueError):
            ubc.plan({'legend': ['Skin'], 'materials': {'Gem': {'method': 'panels'}}}, {'Skin'})

    def test_pattern_without_body_axes_fails(self):
        with self.assertRaises(ValueError):
            ubc.plan({'legend': ['Cloth'], 'materials': {'Cloth': {'method': 'pattern', 'pattern': {}}}}, {'Cloth'})

    def test_hair_strips_is_a_method_with_its_own_settings(self):
        cfg = {'legend': ['Hair'], 'materials': {'Hair': {'method': 'strips', 'strips': {'sharp-deg': 30}}}}
        name, method, settings, _ = ubc.plan(cfg, {'Hair'}, panel_defaults={'min-panel-faces': 24})[0]
        self.assertEqual((name, method, settings), ('Hair', 'strips', {'sharp-deg': 30}))   # panel knobs stay out

    def test_stage_panel_defaults_sit_under_the_config(self):
        runs = ubc.plan(CONFIG, {'Steel'}, panel_defaults={'min-panel-faces': 60, 'max-panel-anisotropy': 1.6})
        self.assertEqual(runs[0][2], {'min-panel-faces': 24, 'max-panel-anisotropy': 1.6})

    def test_every_material_gets_the_weld_with_its_overrides(self):
        cfg = {**CONFIG, 'weld': {'max-p90': 1.2},
               'materials': {**CONFIG['materials'], 'Steel': {**CONFIG['materials']['Steel'], 'weld': {'max-tris': 6}}}}
        runs = {n: w for n, _, _, w in ubc.plan(cfg, {'Skin', 'Steel'}, weld={'max-tris': 4, 'max-p90': 1.35})}
        self.assertEqual(runs['Skin'], {'max-tris': 4, 'max-p90': 1.2})      # config file over the stage knob
        self.assertEqual(runs['Steel'], {'max-tris': 6, 'max-p90': 1.2})     # per-material over both
        self.assertEqual(ubc.plan(CONFIG, {'Skin'})[0][3], ubc.WELD)


class ArgvTests(unittest.TestCase):
    def test_each_method_calls_its_existing_script(self):
        work = Path('w')
        pattern = ubc.script_argv('pattern', PATTERN, 'UV_Cloth', work, 'Cloth', 4096, 20.0)
        self.assertTrue(pattern[0].endswith('uv_garment_pattern.py'))
        self.assertEqual(pattern[pattern.index('--config') + 1], str(work / 'pattern-Cloth.json'))
        self.assertIn('--report', pattern)
        panels = ubc.script_argv('panels', {'min-panel-faces': 24}, 'UV_Steel', work, 'Steel', 4096, 20.0)
        self.assertTrue(panels[0].endswith('uv_construction_panels.py'))
        self.assertEqual(panels[panels.index('--min-panel-faces') + 1], '24')
        self.assertIn('--report', panels)
        weld = ubc.script_argv('weld', {'max-tris': 3, 'max-p90': 1.35}, 'UV_Steel', work, 'Steel', 4096, 20.0)
        self.assertTrue(weld[0].endswith('uv_weld_micro.py'))
        self.assertEqual(weld[weld.index('--max-tris') + 1], '3')
        self.assertEqual(weld[weld.index('--max-p90') + 1], '1.35')
        self.assertEqual(weld[weld.index('--report') + 1], str(work / 'weld-Steel-report.json'))


class IslandStatsTests(unittest.TestCase):
    def test_micro_islands_and_mixing_are_counted_per_material(self):
        import numpy as np
        island = np.array([0, 0, 0, 1, 2, 2, 3, 3, 3, 3])
        material = np.array([0, 0, 0, 0, 1, 1, 1, 1, 1, 0])      # island 3 mixes the materials
        stats = ubc.island_stats(island, material, ['Skin', 'Steel'], 10)
        self.assertEqual(stats['islands_mixing_materials'], 1)
        self.assertEqual((stats['uv_islands'], stats['micro_islands_1_3_tris'], stats['one_triangle_islands']), (4, 3, 1))
        self.assertEqual(stats['per_material']['Skin'], {'islands': 3, 'micro_islands_1_3_tris': 2, 'one_triangle_islands': 1})


def load_fold_repair_pack_without_blender():
    """uv_fold_repair_pack.py imports bpy at the top: stub it for the pure pack options, then restore sys.modules."""
    saved = {name: sys.modules.get(name) for name in ('bpy', 'bmesh')}
    sys.modules['bpy'], sys.modules['bmesh'] = types.ModuleType('bpy'), types.ModuleType('bmesh')
    try:
        spec = importlib.util.spec_from_file_location('uv_fold_repair_pack_stubbed',
                                                      Path(__file__).resolve().parents[1] / 'uv_fold_repair_pack.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    return module


class PackOptionsTests(unittest.TestCase):
    def test_pack_without_rotation_keeps_margin_and_shape(self):
        fold = load_fold_repair_pack_without_blender()
        default = fold.pack_options(0.0058)
        self.assertEqual((default['rotate'], default['rotate_method'], default['shape_method'], default['margin_method']),
                         (True, 'CARDINAL', 'CONCAVE', 'ADD'))                  # grimoire route untouched
        fixed = fold.pack_options(0.0058, rotate=False)
        self.assertFalse(fixed['rotate'])
        self.assertEqual({k: v for k, v in fixed.items() if k != 'rotate'}, {k: v for k, v in default.items() if k != 'rotate'})


if __name__ == '__main__':
    unittest.main()
