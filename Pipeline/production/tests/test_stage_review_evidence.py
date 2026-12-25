import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from Pipeline.production.stage_review_evidence import (
    EvidenceError, collect_report_evidence, parse_stage_verdict,
    verify_report_artifacts,
)


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self.good = {'pass': True, 'differences': [], 'checks': [
            {'item': 1, 'images': [1, 2],
             'observation': 'Skull outline retains the reference nasal arch.'},
            {'item': 2, 'images': [2],
             'observation': 'Cheek checker squares keep equal width and height.'},
        ]}

    def parse(self, value):
        return parse_stage_verdict(json.dumps(value), ['shape', 'checker'], [1, 2])

    def test_complete_pass_preserves_nested_evidence(self):
        self.assertEqual(self.parse(self.good), self.good)

    def test_real_fail_without_checks(self):
        value = {'pass': False, 'differences': ['Tail cards form a rectangular root in side view.']}
        self.assertEqual(self.parse(value), value)

    def test_concise_fail_without_checks(self):
        value = {'pass': False, 'differences': ['Skull: nasal bridge collapsed']}
        self.assertEqual(self.parse(value), value)

    def test_missing_assigned_view_rejected(self):
        candidate = copy.deepcopy(self.good)
        candidate['checks'][0]['images'] = [2]
        with self.assertRaisesRegex(EvidenceError, 'every supplied image'):
            self.parse(candidate)

    def test_empty_pass_and_fail_rejected(self):
        for passed in (True, False):
            with self.assertRaises(EvidenceError):
                self.parse({'pass': passed, 'differences': []})

    def test_wrong_types_and_contradiction(self):
        for key, value in [('pass', 1), ('pass', 'true'), ('differences', ''),
                           ('differences', [True]), ('checks', {}),
                           ('differences', ['Skull misses the entire nasal arch.'])]:
            candidate = dict(self.good, **{key: value})
            with self.subTest(key=key, value=value), self.assertRaises(EvidenceError):
                self.parse(candidate)

    def test_check_item_and_image_validation(self):
        for field, value in [('item', True), ('item', 0), ('item', 3), ('item', 2),
                             ('images', [True]), ('images', [3]), ('images', []),
                             ('images', [1, 1]), ('observation', 'PASS'),
                             ('observation', '   '), ('observation', 42)]:
            candidate = copy.deepcopy(self.good)
            candidate['checks'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(EvidenceError):
                self.parse(candidate)

    def test_malformed_ambiguous_and_duplicate_json(self):
        for text in ('{', '[]', '{"pass":true,"pass":false,"differences":[]}',
                     json.dumps(self.good) + json.dumps(self.good),
                     'Some prose ' + json.dumps(self.good),
                     '{"pass":NaN,"differences":[]}',
                     json.dumps(self.good)[:-1] + ',"score":1e999}'):
            with self.subTest(text=text), self.assertRaises(EvidenceError):
                parse_stage_verdict(text, ['shape', 'checker'], [1, 2])

    def test_fenced_json(self):
        self.assertEqual(parse_stage_verdict('```json\n' + json.dumps(self.good) + '\n```',
                                            ['shape', 'checker'], [1, 2]), self.good)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = {'hair': {'crossings_after': 0}, 'uv_validation': {
            'numerical_gate_pass': True,
            'sets': [{'name': 'Bone_1', 'anisotropy': [1.04, 1.12],
                      'density': [30.2, 33.3, 35.8]}]}}
        self.path = self.root / 'report.json'
        self.path.write_text(json.dumps(self.data), encoding='utf8')
        self.record = {'path': 'report.json',
                       'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest()}
        self.selectors = {'report.json': {
            'hair.crossings_after': 'integer',
            'uv_validation.numerical_gate_pass': 'boolean',
            'uv_validation.sets.*.name': 'string',
            'uv_validation.sets.*.anisotropy.*': 'number',
            'uv_validation.sets.*.density.*': 'number',
        }}

    def collect(self):
        return collect_report_evidence(self.root, [self.record], self.selectors)

    def test_numeric_values_and_hash_identity_retained(self):
        result = self.collect()
        self.assertEqual(result['artifacts'], [self.record])
        fields = result['reports'][0]['fields']
        self.assertEqual(fields['hair.crossings_after'], 0)
        self.assertEqual(fields['uv_validation.sets.0.anisotropy.1'], 1.12)
        self.assertEqual(fields['uv_validation.sets.0.density.0'], 30.2)
        verify_report_artifacts(self.root, result['artifacts'])

    def test_stale_hash_before_and_after_panel(self):
        result = self.collect()
        self.path.write_text('{}', encoding='utf8')
        with self.assertRaises(EvidenceError):
            self.collect()
        with self.assertRaises(EvidenceError):
            verify_report_artifacts(self.root, result['artifacts'])

    def test_path_escape(self):
        for path in ('../report.json', str(self.path.resolve())):
            with self.subTest(path=path), self.assertRaises(EvidenceError):
                verify_report_artifacts(self.root, [dict(self.record, path=path)])

    def test_missing_and_wrongly_typed_fields(self):
        for selector, kind in [('hair.absent', 'integer'),
                               ('hair.crossings_after', 'boolean'),
                               ('uv_validation.numerical_gate_pass', 'integer'),
                               ('uv_validation.numerical_gate_pass', 'number')]:
            self.selectors = {'report.json': {selector: kind}}
            with self.subTest(selector=selector, kind=kind), self.assertRaises(EvidenceError):
                self.collect()

    def test_unregistered_report(self):
        with self.assertRaises(EvidenceError):
            collect_report_evidence(self.root, [], self.selectors)


if __name__ == '__main__':
    unittest.main()
