import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import uuid
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('candidate_composite_gate', Path(__file__).parents[1] / 'gate_composite_fit.py')
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


class CompositeFitTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).parents[3] / '_tmp' / 'test-temp'
        scratch.mkdir(parents=True, exist_ok=True)
        self.base = scratch / uuid.uuid4().hex
        self.base.mkdir()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.source, self.placed = self.base / 'source.blend', self.base / 'placed.blend'
        self.source.write_bytes(b'fixture-source')
        self.placed.write_bytes(b'fixture-placed')
        self.names = ['Head_Skin__000', 'Head_Hair__000', 'Head_Hair__001']
        self.groups = ['Head_Skin', 'Head_Hair']
        sources = []
        for name in self.groups:
            blend = self.base / (name + '.blend')
            report = self.base / (name + '.json')
            blend.write_bytes(name.encode())
            report.write_text('{}')
            sources.append({'name': name, 'blend': str(blend), 'sha256': gate.sha256(blend),
                            'import_report': str(report), 'import_report_sha256': gate.sha256(report)})
        self.report = {'high': {'composite_sha256': gate.sha256(self.source),
                               'components': [{'name': name, 'component': name.split('__')[0]} for name in self.names],
                               'component_sources': sources}}
        self.report_path = self.base / 'report.json'
        self.report_path.write_text(json.dumps(self.report))
        meta = {'vertices': 8, 'polygons': 6, 'uv_sha256': 'uv', 'material_sha256': 'material', 'linked': True}
        self.inventory = {side: {name: dict(meta) for name in self.names} for side in ('source', 'placed')}

    def test_source_hash_mismatch_rejected(self):
        self.source.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Composite source hash'):
            gate.source_names(self.report, self.source)

    def test_missing_source_group_rejected(self):
        self.report['high']['components'] = self.report['high']['components'][1:]
        with self.assertRaisesRegex(ValueError, 'omits or mislabels'):
            gate.source_names(self.report, self.source)

    def test_duplicate_mesh_rejected(self):
        self.report['high']['components'].append(copy.deepcopy(self.report['high']['components'][0]))
        with self.assertRaisesRegex(ValueError, 'complete named mesh inventory'):
            gate.source_names(self.report, self.source)

    def test_changed_component_source_rejected(self):
        Path(self.report['high']['component_sources'][0]['blend']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Independent component source changed'):
            gate.source_names(self.report, self.source)

    def test_hidden_extra_source_mesh_rejected(self):
        self.inventory['source']['Hidden_Extra'] = self.inventory['source'][self.names[0]]
        self.assertTrue(gate.check_inventory(self.names, self.groups, self.inventory))

    def test_missing_placed_mesh_rejected(self):
        del self.inventory['placed'][self.names[-1]]
        self.assertIn('Missing source or placed mesh: ' + self.names[-1],
                      gate.check_inventory(self.names, self.groups, self.inventory))

    def test_uv_or_material_changes_rejected(self):
        for key in ('uv_sha256', 'material_sha256'):
            actual = copy.deepcopy(self.inventory)
            actual['placed'][self.names[1]][key] = 'changed'
            self.assertIn(self.names[1] + ': changed ' + key,
                          gate.check_inventory(self.names, self.groups, actual))

    def test_unlinked_placed_mesh_rejected(self):
        self.inventory['placed'][self.names[0]]['linked'] = False
        self.assertTrue(gate.check_inventory(self.names, self.groups, self.inventory))

    def test_all_meshes_including_second_hair_object_get_rigid_gate(self):
        checked = []

        def run(source, placed, name, destination, blender):
            checked.append(name)
            data = {'status': 'pass', 'mode': 'rigid'}
            for side, path in (('source', self.source), ('placed', self.placed)):
                data[side] = {'object': name, 'file_sha256': gate.sha256(path)}
            destination.write_text(json.dumps(data))
            return data

        with patch.object(gate, 'inventory', return_value=self.inventory), patch.object(gate, 'run_component', side_effect=run):
            result = gate.evaluate(self.source, self.report_path, self.placed, self.base / 'qa/verdict.json')
        self.assertEqual(checked, self.names)
        self.assertEqual(result['status'], 'pass')
        self.assertEqual(set(result['rigid_verdicts']), set(self.names))

    def test_one_failed_component_fails_composite(self):
        def run(*args):
            raise ValueError('deformed mesh')

        with patch.object(gate, 'inventory', return_value=self.inventory), patch.object(gate, 'run_component', side_effect=run):
            result = gate.evaluate(self.source, self.report_path, self.placed, self.base / 'qa/verdict.json')
        self.assertEqual(result['status'], 'fail')
        self.assertEqual(len(result['failures']), 3)


if __name__ == '__main__':
    unittest.main()
