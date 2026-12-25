import argparse
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from Pipeline.retopology import part_low_uv_stage as stage


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=stage.ROOT / '_tmp')
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name).resolve()
        self.src = self.folder / 'source'
        self.src.mkdir()
        (self.src / 'high.blend').write_bytes(b'untouched high')
        (self.src / 'labels.npy').write_bytes(b'labels')
        stage.write(self.src / 'legend.json', {'layers': [{'colour': 'red', 'rgb': [255, 0, 0]}]})
        stage.write(self.src / 'spec.json', {'high': str(self.src / 'high.blend'),
                   'legend': str(self.src / 'legend.json'), 'object': 'High'})
        self.inputs = stage.input_snapshot(self.src / 'spec.json', self.src / 'labels.npy')
        self.args = argparse.Namespace(spec=str(self.src / 'spec.json'), labels=str(self.src / 'labels.npy'),
            out=str(self.folder / 'result'), name='Fixture', material='Outfit', target_faces=96,
            pilot=True, creature=None, piece=None, deadline_utc='2099-01-01T00:00:00Z', timeout_min=2)

    def test_snapshot_pins_every_input_and_detects_change(self):
        self.assertEqual(set(self.inputs), {'spec', 'labels', 'high', 'legend'})
        stage.unchanged(self.inputs)
        (self.src / 'labels.npy').write_bytes(b'changed labels')
        with self.assertRaisesRegex(ValueError, 'changed'):
            stage.unchanged(self.inputs)

    def test_pilot_only_generic_subtree_and_absolute_deadline(self):
        with self.assertRaisesRegex(ValueError, 'generic pilots'):
            stage.authorize(self.args, self.inputs)
        with patch.object(stage, 'PILOTS', self.folder):
            _, _, record = stage.authorize(self.args, self.inputs)
            self.assertEqual(record['production_readiness'], 'not_adopted')
            self.args.deadline_utc = None
            with self.assertRaisesRegex(ValueError, 'absolute deadline'):
                stage.authorize(self.args, self.inputs)

    def test_existing_result_and_source_overlap_refused(self):
        with patch.object(stage, 'PILOTS', self.folder):
            self.args.out = str(self.src)
            with self.assertRaisesRegex(ValueError, 'contains source'):
                stage.authorize(self.args, self.inputs)
            self.args.out = str(self.folder / 'result')
            (Path(self.args.out) / 'low').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'already contains'):
                stage.authorize(self.args, self.inputs)

    def test_fixed_command_has_no_density_or_geometry_repair_flags(self):
        cmd = stage.command(self.args, self.folder / 'low')
        for pair in (('--method', 'decimate'), ('--unwrap', 'xatlas'), ('--resolution', '4096'),
                     ('--single-set', 'Outfit')):
            self.assertEqual(cmd[cmd.index(pair[0]) + 1], pair[1])
        self.assertIn('--thin-sheet', cmd)
        for flag in ('--min-density', '--project-max', '--cull-hidden', '--remesh-from'):
            self.assertNotIn(flag, cmd)

    def test_invalid_command_rejected_before_launch(self):
        self.args.material = '../bad'
        with self.assertRaises(ValueError):
            stage.command(self.args, self.folder / 'low')
        self.args.material = 'Outfit'
        self.args.target_faces = 0
        with self.assertRaises(ValueError):
            stage.command(self.args, self.folder / 'low')

    def output(self):
        low = self.folder / 'low'
        low.mkdir()
        (low / 'low.blend').write_bytes(b'saved low')
        mesh = {'geometry_id_sha256': 'geometry', 'face_ids_sha256': 'ids',
                'per_corner_uv_id_sha256': 'corners', 'id_counts': {'0': 1}}
        uv = {'numerical_gate_pass': True, 'density_floor_px_cm': None,
              'uv_occupancy': 0.01, 'texel_density_area_weighted_p10_p50_p90': [1, 1, 1],
              'uv_islands': 9999}
        report = {'status': 'pass', 'single_set': True, 'material_count': 1, 'uv_tiles_count': 1,
                  'resolution': 4096, 'min_density_px_per_cm': None, 'split_sets': {},
                  'materials': {'Outfit': 1}, 'texture_sets': {'Outfit': {}}}
        manifest = {'schema': 'piece-id-manifest-v1', 'material': 'Fixture_Outfit', 'saved_mesh': mesh,
                    'before_uv': {'geometry_id_sha256': 'geometry'},
                    'geometry_and_ids_preserved_during_uv': True,
                    'low_blend_sha256': stage.sha256(low / 'low.blend'),
                    'source_sha256': {v['path']: v['sha256'] for v in self.inputs.values()}}
        verification = {'status': 'pass', 'saved_mesh': mesh, 'uv_validation': uv,
                        'low_blend_sha256': manifest['low_blend_sha256']}
        stage.write(low / 'low-report.json', report)
        stage.write(low / 'id-manifest.json', manifest)
        stage.write(low / 'saved-verification.json', verification)
        for view in stage.VIEWS:
            (low / f'checker-{view}.png').write_bytes(b'fixture placeholder')
        return low

    def test_diagnostics_do_not_gate(self):
        result = stage.collect(self.output(), self.inputs, 'Fixture', 'Outfit')
        self.assertEqual(result['artistic_status'], 'pending')
        self.assertEqual(result['uv_validation']['uv_occupancy'], .01)

    def test_corrupt_manifest_low_and_saved_signatures_refused(self):
        low = self.output()
        manifest = stage.read(low / 'id-manifest.json')
        for field, value in [('source_sha256', {}), ('saved_mesh', {}), ('low_blend_sha256', 'wrong'),
                             ('geometry_and_ids_preserved_during_uv', False)]:
            with self.subTest(field=field):
                changed = copy.deepcopy(manifest)
                changed[field] = value
                stage.write(low / 'id-manifest.json', changed)
                with self.assertRaises(ValueError):
                    stage.collect(low, self.inputs, 'Fixture', 'Outfit')
        stage.write(low / 'id-manifest.json', manifest)
        (low / 'low.blend').write_bytes(b'changed low')
        with self.assertRaisesRegex(ValueError, 'changed after verification'):
            stage.collect(low, self.inputs, 'Fixture', 'Outfit')

    def test_failed_saved_uv_and_density_floor_rejected(self):
        low = self.output()
        original = stage.read(low / 'saved-verification.json')
        for key, value in [('numerical_gate_pass', False), ('density_floor_px_cm', 30)]:
            changed = copy.deepcopy(original)
            changed['uv_validation'][key] = value
            stage.write(low / 'saved-verification.json', changed)
            with self.assertRaisesRegex(ValueError, 'technical UV gate'):
                stage.collect(low, self.inputs, 'Fixture', 'Outfit')

    def test_canonical_piece_material_and_logical_sets_are_distinct(self):
        low = self.output()
        original = stage.read(low / 'id-manifest.json')
        for wrong in ('Outfit', 'Other_Outfit', 'Fixture_Leather'):
            stage.write(low / 'id-manifest.json', dict(original, material=wrong))
            with self.assertRaisesRegex(ValueError, 'material/schema'):
                stage.collect(low, self.inputs, 'Fixture', 'Outfit')
        stage.write(low / 'id-manifest.json', original)
        report = stage.read(low / 'low-report.json')
        for key in ('materials', 'texture_sets'):
            changed = dict(report)
            changed[key] = {'Fixture_Outfit': {}}
            stage.write(low / 'low-report.json', changed)
            with self.assertRaisesRegex(ValueError, f'logical {key}'):
                stage.collect(low, self.inputs, 'Fixture', 'Outfit')

    def production(self):
        outer = self
        class Production:
            creature = outer.folder
            refs = {k: v['path'] for k, v in outer.inputs.items() if k != 'high'}
            refs_sha256 = {k: v['sha256'] for k, v in outer.inputs.items() if k != 'high'}
            def __init__(self, *args): pass
            def can(self, *args): pass
            def order(self): return [('piece', 'fit')]
            def attempt_dir(self, *args): return Path(outer.args.out)
            def state(self, piece, name):
                if name == 'low_uv':
                    return {'attempt': 1, 'deadline': '2099-01-01T00:00:00+00:00'}
                return {'status': 'done', 'artifacts': {'placed': [outer.inputs['high']]}}
        self.args.pilot = False
        self.args.creature = str(self.folder)
        self.args.piece = 'piece'
        return Production

    def test_production_requires_registered_inputs_and_exact_attempt(self):
        from Pipeline.production import run
        production = self.production()
        with patch.object(run, 'Production', production):
            _, _, auth = stage.authorize(self.args, self.inputs)
            self.assertEqual(auth['mode'], 'production_attempt')
            production.refs_sha256['labels'] = 'stale'
            with self.assertRaisesRegex(ValueError, 'labels: source must'):
                stage.authorize(self.args, self.inputs)

    def test_expired_deadline_never_launches(self):
        self.args.deadline_utc = '2000-01-01T00:00:00Z'
        with patch.object(stage, 'PILOTS', self.folder), patch.object(stage, 'launch') as launch:
            with self.assertRaisesRegex(ValueError, 'deadline expired'):
                stage.execute(self.args)
            launch.assert_not_called()
            self.assertFalse(Path(self.args.out).exists())


if __name__ == '__main__':
    unittest.main()
