"""Bake prerequisite, concealed AO lineage and preview folder regressions."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bake_stage as bake
from Pipeline.production import run as production


class BakeAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mesh = self.root / 'mesh.npz'
        self.mesh.write_bytes(b'mesh')

    def test_context_requires_exact_open_bake_attempt_and_current_artifacts(self):
        p = Mock()
        state = {'status': 'open', 'attempt': 1, 'token': 'bake-token'}
        p.available.return_value = [('Body', 'bake', state)]
        p.attempt_dir.return_value = self.root
        p.changed_artifacts.return_value = []
        with patch.object(production, 'locate', return_value=('production', self.root / 'Project/production.json')), patch.object(production, 'Production', return_value=p):
            self.assertEqual(bake.bake_context(self.root), (p, 'Body', state))
            with self.assertRaises(bake.Failed):
                bake.bake_context(self.root / 'nested')
            p.changed_artifacts.return_value = ['changed']
            with self.assertRaises(bake.Failed):
                bake.bake_context(self.root)
            p.changed_artifacts.return_value = []
            p.available.return_value = [('Body', 'paint', state)]
            with self.assertRaises(bake.Failed):
                bake.bake_context(self.root)

    def test_owner_preview_folder_needs_the_owner_record(self):
        character = self.root / 'Creatures/Undead/Walker'
        for sub in ('Concept', 'Project', 'Temp/painter-preview/01-Head'):
            (character / sub).mkdir(parents=True)
        out = character / 'Temp/painter-preview/01-Head'
        with self.assertRaises(bake.Failed):            # a character without a ledger, no record: refused
            bake.bake_context(out)
        record = character / 'Temp/painter-preview/owner-preview.json'
        record.write_text(json.dumps({'owner_quote': 'open it for me', 'utc': '2026-10-15T13:39Z'}), encoding='utf8')
        self.assertIsNone(bake.bake_context(out))
        record.write_text(json.dumps({'owner_quote': ' ', 'utc': '2026-10-15T13:39Z'}), encoding='utf8')
        with self.assertRaises(bake.Failed):
            bake.bake_context(out)
        record.write_text(json.dumps({'owner_quote': 'open it for me', 'utc': '2026-10-15T13:39Z'}), encoding='utf8')
        self.assertFalse(production.owner_preview(character / 'Temp/other'))
        self.assertFalse(production.owner_preview(character / 'Project/painter-preview'))
        self.assertFalse(production.owner_preview_paint(out))          # viewing words do not allow painting
        record.write_text(json.dumps({'owner_quote': 'open it for me', 'utc': '2026-10-15T13:39Z',
                                      'paint_quote': 'paint it', 'paint_utc': '2026-10-16T05:11Z'}), encoding='utf8')
        self.assertTrue(production.owner_preview_paint(out))
        self.assertFalse(production.owner_preview_paint(character / 'Temp/other'))

    def test_upstream_requires_passes_and_registered_unchanged_inputs(self):
        p = Mock()
        state = {'status': 'done', 'attempt': 1, 'artifacts': {'mesh': [{'path': str(self.mesh), 'sha256': bake.sha(self.mesh)}]}}
        events = [{'action': action, 'hash': action, 'data': {'attempt': 1, 'passed': True}} for action in ('result', 'review')]
        p.state.return_value = state
        p.history.return_value = events
        with patch.object(bake, 'bake_context', return_value=(p, 'Body', {})):
            self.assertEqual(bake.upstream_prerequisites(self.root, [self.mesh])['visual_gate'], 'pass')
            events[-1]['data']['passed'] = False
            with self.assertRaises(bake.Failed):
                bake.upstream_prerequisites(self.root, [self.mesh])
            events[-1]['data']['passed'] = True
            self.mesh.write_bytes(b'changed')
            with self.assertRaises(bake.Failed):
                bake.upstream_prerequisites(self.root, [self.mesh])
            with self.assertRaises(bake.Failed):
                bake.upstream_prerequisites(self.root, [self.root / 'unregistered'])
        with patch.object(bake, 'bake_context', return_value=None):
            self.assertEqual(bake.upstream_prerequisites(self.root, [self.mesh]), {'geometry_gate': 'pending', 'visual_gate': 'pending'})

    def ao_fixture(self):
        ao, hits = self.root / 'ao.png', self.root / 'hits.png'
        ao.write_bytes(b'ao')
        hits.write_bytes(b'hits')
        spec = {'mesh': str(self.mesh), 'concealed': bake.CONCEALED,
                'texture_sets': [{'name': 'Head', 'bake': {'ao': {'path': str(ao), 'hits': {'path': str(hits)}}}}]}
        path = self.root / 'spec.json'
        path.write_text(json.dumps(spec), encoding='utf8')
        verdict = {'evidence': {'spec': {'sha256': bake.sha(path)}, 'mesh': {'sha256': bake.sha(self.mesh)},
                               'validator_sha256': bake.sha(bake.QA / 'gate_prepaint.py'),
                               'texture_sets_sha256': bake.sha(bake.QA / 'texture_sets.py')},
                   'texture_sets': [{'name': 'Head', 'evidence': {'ao': {'sha256': bake.sha(ao), 'hit_sha256': bake.sha(hits)}},
                                     'checks': [{'check': 'bake.ao_classification', 'status': 'pass', 'projection_miss': 0,
                                                 'concealed_projection_miss': 3, 'invalid': 0}]}]}
        return path, verdict, {'Head': {'ao': {'miss_centre_texels': 3}}}

    def test_concealed_misses_require_current_complete_classification(self):
        path, verdict, counts = self.ao_fixture()
        self.assertEqual(bake.ao_failures(counts, path, verdict), [])
        for key, value in [('projection_miss', 1), ('invalid', 1), ('concealed_projection_miss', 2), ('status', 'fail')]:
            changed = copy.deepcopy(verdict)
            changed['texture_sets'][0]['checks'][0][key] = value
            self.assertTrue(bake.ao_failures(counts, path, changed), key)
        self.assertTrue(bake.ao_failures(counts, path, None))
        for key in ('spec', 'mesh', 'validator_sha256', 'texture_sets_sha256'):
            changed = copy.deepcopy(verdict)
            changed['evidence'].pop(key)
            self.assertTrue(bake.ao_failures(counts, path, changed), key)
        for filename in ('ao.png', 'hits.png', 'mesh.npz'):
            target = self.root / filename
            original = target.read_bytes()
            target.write_bytes(b'stale')
            self.assertTrue(bake.ao_failures(counts, path, verdict), filename)
            target.write_bytes(original)
        verdict['texture_sets'][0]['checks'] = []
        self.assertTrue(bake.ao_failures(counts, path, verdict))
        path.write_text('{}', encoding='utf8')
        self.assertTrue(bake.ao_failures(counts, path, verdict))


if __name__ == '__main__':
    unittest.main()
