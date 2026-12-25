import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import bake_stage  # noqa: E402


class SpecCase(unittest.TestCase):
    def test_spec_binds_every_set_by_hash_with_the_fixed_tolerances(self):
        with tempfile.TemporaryDirectory() as tmp:
            maps = Path(tmp) / 'maps'
            maps.mkdir()
            for s in ('Body__Upper', 'Head'):
                for suffix in ('_Normal.png', '_Normal_coverage.png', '_Normal_raw.png', '_Normal_stages.png', '_AO.png', '_AO_hits.png'):
                    (maps / (s + suffix)).write_bytes(suffix.encode() + s.encode())
            mesh = Path(tmp) / 'mesh.npz'
            mesh.write_bytes(b'npz')
            spec = bake_stage.prepaint_spec('Wanderer', ['Body__Upper', 'Head'], maps, 4096, 0.02, 0.01, mesh, Path(tmp) / 'bc')
            self.assertEqual(spec['schema'], 'prepaint-spec-v1')
            self.assertEqual([r['values'] for r in spec['regions']], [[0], [1]])
            self.assertEqual(spec['uv']['min_density_px_cm'], 30)
            self.assertEqual((spec['uv']['max_overlap_pairs'], spec['uv']['max_flips'], spec['uv']['max_zero_area']), (0, 0, 0))
            self.assertEqual(spec['bake']['max_miss_texels'], 0)
            sets = spec['texture_sets']
            self.assertEqual([s['material_slots'] for s in sets], [[0], [1]])
            head = sets[1]['bake']
            self.assertTrue(head['normal']['path'].endswith('Head_Normal.png'))
            self.assertEqual(head['normal']['green'], '+Y')
            self.assertEqual(head['hits']['cage'], {'extrusion_m': 0.01, 'use_cage': False})
            self.assertEqual(head['hits']['ray'], {'max_distance_m': 0.02})
            self.assertEqual(head['ao']['hits']['channel'], 0)
            self.assertEqual(head['binding']['mesh_sha256'], bake_stage.sha(mesh))
            self.assertEqual(head['binding']['normal_sha256'], bake_stage.sha(maps / 'Head_Normal.png'))
            self.assertEqual(head['binding']['hits_sha256'], bake_stage.sha(maps / 'Head_Normal_coverage.png'))
            json.dumps(spec)

    def test_main_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(bake_stage.main(['--out', tmp, '--name', 'Wanderer', '--high', f'{tmp}/none.blend', '--posed', f'{tmp}/none.blend', '--sets', 'Head']), 2)
            Path(tmp, 'h.blend').write_bytes(b'x')
            self.assertEqual(bake_stage.main(['--out', tmp, '--name', 'bad name', '--high', f'{tmp}/h.blend', '--posed', f'{tmp}/h.blend', '--sets', 'Head']), 2)
            self.assertEqual(bake_stage.main(['--out', tmp, '--name', 'Wanderer', '--high', f'{tmp}/h.blend', '--posed', f'{tmp}/h.blend', '--sets', 'Body Upper']), 2)

    def test_sets_from_reads_the_low_uv_report_and_checks_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'h.blend').write_bytes(b'x')
            report = Path(tmp, 'report.json')
            report.write_text(json.dumps({'uv_validation_sets': {}}), encoding='utf8')
            base = ['--out', tmp, '--name', 'Wanderer', '--high', f'{tmp}/h.blend', '--posed', f'{tmp}/h.blend']
            self.assertEqual(bake_stage.main(base + ['--sets-from', str(report)]), 2)
            report.write_text(json.dumps({'uv_validation_sets': {'Head': {}, 'Body Upper': {}}}), encoding='utf8')
            self.assertEqual(bake_stage.main(base + ['--sets-from', str(report)]), 2)


if __name__ == '__main__':
    unittest.main()
