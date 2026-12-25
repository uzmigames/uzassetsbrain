import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import mh_conform_low as low  # noqa: E402


def validation(p10, passed=True):
    return {'numerical_gate_pass': passed, 'texel_density_area_weighted_p10_p50_p90': [p10, p10 + 3, p10 + 6], 'uv_islands': 10}


class PlanCase(unittest.TestCase):
    def test_density_fits_one_tile_or_fails(self):
        self.assertEqual(low.density_for(9000, 4096, 30), 34.0)          # sqrt(0.62 * 4096^2 / 9000)
        self.assertEqual(low.density_for(1500, 4096, 30), 83.27)
        self.assertEqual(low.density_for(50, 4096, 30), 120.0)           # capped
        self.assertIsNone(low.density_for(20000, 4096, 30))              # cannot reach the floor in one tile
        self.assertIsNone(low.density_for(0, 4096, 30))

    def test_upper_height_holds_a_third_of_the_area_by_island_centroid(self):
        islands = [[1.6, 10.0], [1.4, 10.0], [1.2, 10.0], [1.0, 10.0], [0.8, 10.0], [0.6, 10.0]]
        self.assertAlmostEqual(low.upper_height(islands), 1.3)
        self.assertAlmostEqual(low.upper_height(list(reversed(islands)), 0.5), 1.1)
        self.assertAlmostEqual(low.upper_height([[1.5, 1.0], [1.3, 30.0], [0.9, 1.0], [0.5, 1.0], [0.2, 1.0]], 0.5), 1.1)  # the large island stays above, nearest to half
        height = low.upper_height([[z / 100, 1.0] for z in range(100)])
        self.assertEqual(sum(1 for z in range(100) if z / 100 >= height), 33)

    def test_floor_retry_takes_the_pack_scale_out_of_the_floor(self):
        per_set = {'Body__Left': {'texel_density_area_weighted_p10_p50_p90': [41.9, 43.5, 45.8], 'surface_fraction_density_below_floor': 4e-05},
                   'Body__Upper': {'texel_density_area_weighted_p10_p50_p90': [42.6, 43.9, 45.1], 'surface_fraction_density_below_floor': 0.0},
                   'Head': {'texel_density_area_weighted_p10_p50_p90': [65.6, 66.2, 66.7]}}
        retry = low.floor_retry(per_set, {'Body__Left': 47.39, 'Body__Upper': 42.56, 'Head': 66.69}, 30)
        self.assertEqual(retry, {'Body__Left': round(30 * 47.39 / 43.5, 3)})
        work = Path('/w')
        steps, final = low.pack_commands(work, 13, work / 'uv-13.blend', 4096, {'Body__Left': 47.39}, retry)
        self.assertEqual(steps[0][3], ['Body__Left', '4096', '47.39', str(work / 'uv-14.blend'), str(retry['Body__Left'])])
        self.assertEqual(final, work / 'uv-15.blend')

    def test_contract_regions_and_the_visible_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'contract.json'
            self.assertEqual(low.contract_regions(None), [])
            path.write_text(json.dumps({'height_m': 1.76}), encoding='utf8')
            self.assertEqual(low.contract_regions(path), [])
            path.write_text(json.dumps({'anatomy_scope': {'mode': 'visible_regions', 'visible_regions': ['head_neck', 'hands']}}), encoding='utf8')
            self.assertEqual(low.contract_regions(path), ['head_neck', 'hands'])
            path.write_text(json.dumps({'anatomy_scope': {'mode': 'visible_regions', 'visible_regions': ['torso']}}), encoding='utf8')
            with self.assertRaises(ValueError):
                low.contract_regions(path)
        step = low.split_command(Path('/w'), 4, Path('/w/uv-04.blend'), None, visible=True)
        self.assertEqual(json.loads(step[3][0])['sets'], [{'name': 'Visible', 'rules': []}])
        self.assertEqual(['Body__' + s['name'] for s in json.loads(step[3][0])['sets']], low.VISIBLE_SETS)

    def test_merge_takes_the_worst_set_and_all_passes(self):
        merged = low.merge_uv_reports({'Body__Upper': validation(33.1), 'Body__Lower': validation(31.2), 'Head': validation(80.0)})
        self.assertEqual(merged['uv_validation']['texel_density_area_weighted_p10_p50_p90'][0], 31.2)
        self.assertTrue(merged['uv_validation']['numerical_gate_pass'])
        self.assertEqual(merged['uv_validation']['sets'], ['Body__Lower', 'Body__Upper', 'Head'])
        merged = low.merge_uv_reports({'Body__Upper': validation(33.1, passed=False), 'Head': validation(80.0)})
        self.assertFalse(merged['uv_validation']['numerical_gate_pass'])

    def test_chain_steps_open_the_previous_file(self):
        work = Path('/w')
        chart, split = low.chart_commands(work, 4096, 1.19)
        self.assertEqual([s[0] for s in chart], ['Body charts', 'Body repair', 'Head charts', 'Head repair', 'Body split'])
        config = json.loads(chart[4][3][0])
        self.assertEqual(config['low'], 'Body')
        self.assertEqual(config['sets'], [{'name': 'Upper', 'rules': [{'zmin': 1.19}]}, {'name': 'Left', 'rules': [{'xmin': 0.0}]},
                                          {'name': 'Right', 'rules': []}])
        self.assertEqual(['Body__' + s['name'] for s in config['sets']], low.BODY_SETS)
        packs, final = low.pack_commands(work, len(chart), split, 4096, {'Body__Upper': 40.0, 'Head': 83.0})
        self.assertEqual([s[0] for s in packs], ['Body__Upper normalize', 'Body__Upper pack', 'Head normalize', 'Head pack'])
        for i, (label, src, script, args, out) in enumerate(chart + packs):
            self.assertEqual(src, work / f'uv-{i:02d}.blend', label)
            self.assertEqual(out, work / f'uv-{i + 1:02d}.blend', label)
            self.assertTrue(script.is_file(), script)
        self.assertEqual(final, work / 'uv-09.blend')
        self.assertEqual(packs[0][3], ['Body__Upper', '4096', '40.0', str(work / 'uv-06.blend')])
        self.assertEqual(packs[1][3][packs[1][3].index('--margin-px') + 1], '10.5')

    def test_a0_spec_is_whole_body_with_fixed_tolerances(self):
        high = low.ROOT / '_tmp/x/high/body.blend'
        bare = low.ROOT / '_tmp/x/qa/low-bare.blend'
        spec = low.a0_spec(high, bare, ['Body__Upper', 'Body__Lower', 'Head'], 'Wanderer', low.ROOT / '_tmp/x/qa')
        self.assertEqual(spec['schema'], 'preservation/1')
        self.assertEqual(spec['high'], {'file': '_tmp/x/high/body.blend', 'objects': ['High']})
        self.assertEqual(spec['low']['objects'], ['Body__Upper', 'Body__Lower', 'Head'])
        self.assertEqual(spec['tolerances']['distance']['p95_mm'], 20.0)
        self.assertEqual([v['id'] for v in spec['review']['views']], ['front', 'back', 'left', 'right', 'three-quarter'])
        self.assertTrue(all(not v for v in spec['features'].values()))
        self.assertEqual(spec['covered_regions'], [])
        spec = low.a0_spec(high, bare, ['Head'], 'Wanderer', low.ROOT / '_tmp/x/qa', [0.74, 1.04])
        self.assertEqual(spec['covered_regions'][0]['region']['box_m'], [[-0.22, -0.3, 0.74], [0.22, 0.3, 1.04]])
        zone = {'id': 'mouth', 'box_m': [[-0.03, -0.11, 1.51], [0.06, 0.0, 1.6]]}
        spec = low.a0_spec(high, bare, ['Head'], 'Wanderer', low.ROOT / '_tmp/x/qa', [0.74, 1.04], [zone])
        self.assertEqual([r['id'] for r in spec['covered_regions']], ['underwear'])        # zones never exclude high samples
        self.assertEqual([(z['id'], z['box_m']) for z in spec['construction_zones']], [('mouth', zone['box_m'])])

    def test_exported_fbx_takes_the_part_with_bytes(self):
        exported = [{'fbx': 'E:/u/MH_Wanderer_Hands_Head.fbx', 'ok': True, 'bytes': 9},
                    {'fbx': 'E:/u/MH_Wanderer_Hands_Body.fbx', 'ok': True, 'bytes': 0},
                    {'fbx': 'E:/u/MH_Wanderer_Hands_Body.FBX', 'ok': True, 'bytes': 5}]
        self.assertEqual(low.exported_fbx(exported, 'body'), Path('E:/u/MH_Wanderer_Hands_Body.FBX'))
        with self.assertRaises(low.Failed):
            low.exported_fbx(exported[:2], 'body')

    def test_base_mode_needs_its_donor(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('h.blend', 'base.blend', 'b.fbx', 'hd.fbx'):
                Path(tmp, name).write_bytes(b'x')
            calls = []
            real = low.blender

            def fake(blend, script, script_args, log, timeout_min=30):
                calls.append(Path(script).name)
                work = Path(tmp) / 'out' / 'low' / 'work'
                (work / 'probe.json').write_text(json.dumps({k: 1 for k in ('height_m', 'bone_count', 'facial_bones', 'front_axis', 'armature_identity')}),
                                                 encoding='utf8')
                (work / 'Wanderer_Low.blend').write_bytes(b'x')
                return 0.1
            low.blender = fake
            try:
                code = low.main(['--out', f'{tmp}/out', '--high', f'{tmp}/h.blend', '--name', 'Wanderer', '--regional', '--base', f'{tmp}/base.blend',
                                 '--fbx-body', f'{tmp}/b.fbx', '--fbx-head', f'{tmp}/hd.fbx'])
            finally:
                low.blender = real
            self.assertEqual(code, 1)
            report = json.loads(Path(tmp, 'out', 'low', 'report.json').read_text(encoding='utf8'))
            self.assertIn('--donor', report['failures'][0])
            self.assertEqual(calls, ['base_probe_blender.py'])            # stops before adopting the base

    def test_a0_fail_makes_the_tool_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            verdict = Path(tmp) / 'verdict.json'
            self.assertEqual(low.a0_failures(None, verdict), [])                      # no --run-a0: the runner's gate decides
            self.assertEqual(low.a0_failures({'exit': 0, 'verdict': 'pass'}, verdict), [])
            self.assertEqual(low.a0_failures({'exit': 1, 'verdict': None}, verdict), ['A0 no verdict (exit 1): see qa/a0'])
            self.assertEqual(low.a0_failures({'exit': 1, 'verdict': 'pass'}, verdict), ['A0 pass (exit 1): see qa/a0'])
            verdict.write_text(json.dumps({'status': 'fail', 'failures': ['geometry:self_intersections', 'silhouette:front']}), encoding='utf8')
            self.assertEqual(low.a0_failures({'exit': 1, 'verdict': 'fail'}, verdict),
                             ['A0 fail (exit 1): geometry:self_intersections, silhouette:front'])

    def test_main_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(low.main(['--out', tmp, '--high', f'{tmp}/none.blend', '--name', 'Wanderer']), 2)
            Path(tmp, 'h.blend').write_bytes(b'x')
            self.assertEqual(low.main(['--out', tmp, '--high', f'{tmp}/h.blend', '--name', 'bad name']), 2)


if __name__ == '__main__':
    unittest.main()
