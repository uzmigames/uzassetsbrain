from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import decision_evidence as evidence


class DecisionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.creature = self.root / 'Creatures/Undead/Test'
        self.folder = self.creature / 'Project/Body/Stages/03-high/a2/review'
        self.folder.mkdir(parents=True)
        self.old = {'schema': 'production-recipe-v1', 'reviewers_default': ['model'],
                    'kinds': {'body': {'note': 'preserve full rig', 'stages': [
                        {'id': 'base', 'build': 'x' * 15000},
                        {'id': 'high', 'review': {'checklist': ['keep profile', 'keep every finger']},
                         'argv': ['tool', '--front']}]}}}
        self.new = deepcopy(self.old)
        self.new['kinds']['body']['stages'][1]['argv'] = ['tool', '--side']

    def artifact(self, name):
        path = self.folder / name
        path.write_bytes(b'fixture image bytes ' + name.encode())
        return {'path': path.relative_to(self.root).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def build(self, artifacts=None, history=(), **kwargs):
        return evidence.build(self.old, self.new, root=self.root, creature=self.creature, piece='Body', stage='high',
                              artifacts=artifacts or {}, history=history, **kwargs)

    def test_late_stage_delta_and_complete_checklist(self):
        self.assertGreater(json.dumps(self.old).index('keep profile'), 12000)
        self.new['kinds']['body']['stages'][1]['review']['checklist'].append('z' * 13000 + 'END CHECKLIST')
        result = self.build()
        delta = result['record']['recipe_delta']
        self.assertEqual(delta['changed_stage_count'], 1)
        changed = delta['changed_stages'][0]
        self.assertEqual(changed['new'], self.new['kinds']['body']['stages'][1])
        self.assertIn('END CHECKLIST', result['question'])
        self.assertEqual(delta['unchanged_stage_count'], 1)
        unchanged = delta['unchanged_stages'][0]
        self.assertEqual(unchanged['old_sha256'], unchanged['new_sha256'])
        self.assertEqual(unchanged['old_sha256'], evidence.digest(self.old['kinds']['body']['stages'][0]))

    def test_top_level_kind_metadata_and_order_recorded(self):
        self.new['reviewers_default'] = ['other']
        self.new['kinds']['body']['note'] = 'changed note'
        self.new['kinds']['body']['stages'].reverse()
        delta = evidence.recipe_delta(self.old, self.new)
        self.assertEqual(delta['top_level']['reviewers_default']['new'], ['other'])
        self.assertEqual(delta['kind_metadata']['body']['note']['new'], 'changed note')
        self.assertEqual(delta['stage_order']['body'], {'old': ['base', 'high'], 'new': ['high', 'base']})

    def test_failure_context_and_bounded_ordered_visuals(self):
        artifacts = {'board': [self.artifact('front.png'), self.artifact('side.png')],
                     'closes': [self.artifact('hand.png')]}
        history = [{'action': 'review', 'piece': 'Body', 'stage': 'high',
                    'data': {'attempt': 2, 'passed': False, 'differences': ['cheek hollow missing', 'finger rings']}},
                   {'action': 'review', 'piece': 'Other', 'stage': 'high',
                    'data': {'differences': ['unrelated secret context']}}]
        result = self.build(artifacts, history, max_images=2, request={'attempts': 1, 'paid_job_authorized': False})
        self.assertEqual([p.name for p in result['images']], ['front.png', 'side.png'])
        self.assertEqual(len(result['record']['omitted_images']), 1)
        self.assertIn('cheek hollow missing', result['question'])
        self.assertNotIn('unrelated secret context', result['question'])
        self.assertIn('not a geometry pass', result['question'])
        self.assertIn('separate existing authorization', result['question'])

    def test_external_or_other_stage_path_rejected_before_read(self):
        for path in (self.root.parent / 'external-secret.png', self.creature / 'Project/Body/Stages/04-low/a1/secret.png'):
            with self.subTest(path=path), patch.object(Path, 'read_bytes', side_effect=AssertionError('must not read')):
                with self.assertRaisesRegex(ValueError, 'outside current stage'):
                    self.build({'board': [{'path': str(path), 'sha256': 'fake'}]})

    def test_changed_registered_image_refused(self):
        item = self.artifact('front.png')
        (self.root / item['path']).write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'missing or changed'):
            self.build({'board': [item]})

    def test_failed_attempt_artifacts_come_only_from_its_registered_result(self):
        current = {'board': [self.artifact('current.png')]}
        history = [{'action': 'result', 'piece': 'Body', 'stage': 'high',
                    'data': {'attempt': 1, 'artifacts': {'board': [{'path': 'old.png'}]}}},
                   {'action': 'result', 'piece': 'Body', 'stage': 'high',
                    'data': {'attempt': 2, 'passed': True, 'artifacts': current}},
                   {'action': 'review', 'piece': 'Body', 'stage': 'high',
                    'data': {'attempt': 2, 'passed': False, 'differences': ['cheek defect']}}]
        self.assertEqual(evidence.attempt_artifacts(history, 'Body', 'high', 2), current)
        self.assertEqual(evidence.attempt_artifacts(history, 'Body', 'high', 3), {})
        self.assertEqual(evidence.attempt_artifacts([], 'Body', 'high', 2), {})
        self.assertEqual(evidence.attempt_artifacts(history, 'Body', 'other', 2), {})
        self.assertEqual(evidence.attempt_artifacts(history, 'Body', 'high', None), {})

    def test_explicit_creature_outside_repository_keeps_stage_scope(self):
        repository = self.root / 'separate-repository'
        repository.mkdir()
        item = self.artifact('front.png')
        actual_path = self.root / item['path']
        item['path'] = str(actual_path)
        result = evidence.build(self.old, self.new, root=repository, creature=self.creature,
                                piece='Body', stage='high', history=[], artifacts={'board': [item]})
        self.assertEqual(result['images'], [actual_path])
        self.assertEqual(result['record']['images'][0]['path'], actual_path.as_posix())
        item['path'] = str(self.root / 'another-creature/secret.png')
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('must not read')):
            with self.assertRaisesRegex(ValueError, 'outside current stage'):
                evidence.build(self.old, self.new, root=repository, creature=self.creature,
                               piece='Body', stage='high', history=[], artifacts={'board': [item]})

    def pilot(self):
        from PIL import Image
        folder = self.root / 'Docs/analysis/tool/pilots/check'
        folder.mkdir(parents=True, exist_ok=True)
        image = folder / 'board.png'
        Image.new('RGB', (4, 4)).save(image)
        item = {'path': image.relative_to(self.root).as_posix(),
                'sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
                'label': 'Pilot comparison', 'provenance': 'Isolated candidate; no stage acceptance'}
        data = {'schema': 'production-decision-pilot-v1', 'piece': 'Body', 'stage': 'high', 'images': [item]}
        manifest = folder / 'manifest.json'
        manifest.write_text(json.dumps(data))
        return manifest, data, image

    def test_pilot_is_separate_and_does_not_register_stage_artifacts(self):
        manifest, data, image = self.pilot()
        artifacts = {}
        result = self.build(artifacts, pilot_manifest=manifest)
        self.assertEqual(artifacts, {})
        self.assertEqual(result['record']['images'], [])
        self.assertEqual(result['images'], [image])
        self.assertEqual(result['record']['pilot_evidence']['images'][0]['evidence_role'], 'unregistered_pipeline_pilot')
        self.assertIn('cannot satisfy a stage gate', result['question'])

    def test_pilot_stale_hash_and_nonimage_rejected(self):
        manifest, data, image = self.pilot()
        image.write_bytes(b'not an image')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.build(pilot_manifest=manifest)
        data['images'][0]['sha256'] = hashlib.sha256(image.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'decode'):
            self.build(pilot_manifest=manifest)

    def test_pilot_scope_rejected_before_read_and_lane_bound(self):
        manifest, data, image = self.pilot()
        data['images'][0]['path'] = '../secret.png'
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'scope'):
            self.build(pilot_manifest=manifest)
        data['stage'] = 'paint'
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'piece/stage'):
            self.build(pilot_manifest=manifest)
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('must not read')):
            with self.assertRaisesRegex(ValueError, 'scope'):
                self.build(pilot_manifest=self.root / 'private.json')

    def test_pilot_symlink_escape_rejected(self):
        manifest, data, image = self.pilot()
        target = self.root / 'outside.png'
        target.write_bytes(image.read_bytes())
        image.unlink()
        try:
            image.symlink_to(target)
        except OSError:
            self.skipTest('symlink creation unavailable')
        with self.assertRaisesRegex(ValueError, 'scope'):
            self.build(pilot_manifest=manifest)

    def test_pilot_slots_are_reserved_before_the_boards_fill_the_budget(self):
        manifest, data, image = self.pilot()
        boards = [self.artifact(f'board-{i}.png') for i in range(3)]
        result = self.build({'board': boards}, pilot_manifest=manifest, max_images=2)
        self.assertEqual(len(result['record']['images']), 1)               # one registered board, the rest omitted
        self.assertEqual(len(result['record']['omitted_images']), 2)
        self.assertEqual(len(result['record']['pilot_evidence']['images']), 1)
        self.assertIn(image, result['images'])

    def test_pilot_duplicate_and_combined_image_budget(self):
        manifest, data, image = self.pilot()
        with self.assertRaisesRegex(ValueError, 'limit'):
            self.build({'board': [self.artifact('registered.png')]}, pilot_manifest=manifest, max_images=1)
        data['images'].append(deepcopy(data['images'][0]))
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.build(pilot_manifest=manifest)


if __name__ == '__main__':
    unittest.main()
