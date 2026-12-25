"""Offline tests for shared rules propagation and reference-only session boundaries."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'Pipeline/production'))
from Pipeline.production import directives, reference_gate
from Pipeline.generation import model_panel
from Pipeline.mcp import codex_run
import guard_hook
import run


class DirectivesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in directives.SOURCES:
            (self.root / name).write_text(f'Unique full rule from {name}\nNever skip reference review.', encoding='utf8')
        self.rules, self.hashes = directives.load(self.root)
        self.prompt = self.root / 'task.md'
        self.prompt.write_text('Scoped task', encoding='utf8')

    def test_load_full_sources_and_computed_hashes(self):
        for name in directives.SOURCES:
            raw = (self.root / name).read_bytes()
            self.assertIn(raw.decode(), self.rules)
            self.assertEqual(self.hashes[name], hashlib.sha256(raw).hexdigest())

    def test_missing_or_empty_directives_fail_closed(self):
        path = self.root / 'AGENTS.override.md'
        path.unlink()
        with self.assertRaises(OSError):
            directives.load(self.root)
        path.write_text(' \n')
        with self.assertRaises(ValueError):
            directives.load(self.root)

    def test_panel_actual_request_contains_all_directives(self):
        out = self.root / 'panel'
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"content":[{"type":"text","text":"ok"}]}'
        with patch.object(model_panel, 'load_directives', return_value=(self.rules, self.hashes)), \
             patch.object(model_panel, 'env', side_effect=lambda name: 'https://example.invalid' if name.endswith('URL') else 'dummy'), \
             patch.object(model_panel.urllib.request, 'urlopen', return_value=response) as network, \
             patch.object(sys, 'argv', ['model_panel.py', str(self.prompt), str(out), 'test/model', '--serial']), \
             contextlib.redirect_stdout(io.StringIO()):
            model_panel.main()
        payload = json.loads(network.call_args.args[0].data)
        self.assertEqual(payload['system'], self.rules + '\n\n' + model_panel.API_PANEL_ROLE)
        self.assertIn('No tools, filesystem', payload['system'])
        self.assertIn('state exactly what is missing', payload['system'])
        self.assertIn('owner decisions and explicit approval scope', payload['system'])
        self.assertEqual(payload['messages'][0]['content'][-1]['text'], 'Scoped task')
        self.assertEqual((out / '_directives.md').read_bytes().decode('utf8'), self.rules)
        self.assertEqual((out / '_api-role.md').read_text(encoding='utf8'), model_panel.API_PANEL_ROLE)

    def test_panel_missing_rules_never_reaches_network(self):
        with patch.object(model_panel, 'load_directives', side_effect=FileNotFoundError('AGENTS')), \
             patch.object(model_panel.urllib.request, 'urlopen') as network, \
             patch.object(sys, 'argv', ['model_panel.py', str(self.prompt), str(self.root / 'panel'), 'test/model']):
            with self.assertRaises(FileNotFoundError):
                model_panel.main()
            network.assert_not_called()

    def codex(self, scope, extra):
        return codex_run.main(['--scope', str(scope), '--prompt', str(self.prompt), *extra])

    def test_reference_prep_launch_is_scoped_and_includes_rules(self):
        manual = self.root / 'Docs/Manual/03-conceito-e-referencias.md'
        manual.parent.mkdir(parents=True)
        manual.write_text('Reference manual content', encoding='utf8')
        scope = self.root / 'Creatures/Undead/Test/Concept/prep'
        with patch.object(codex_run, 'ROOT', self.root), \
             patch.object(codex_run, 'load_directives', return_value=(self.rules, self.hashes)), \
             patch.object(codex_run, 'locate', return_value=('missing', self.root / 'production.json')), \
             patch.object(codex_run, 'run_session', return_value=SimpleNamespace(returncode=0)) as launch, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.codex(scope, ['--reference-prep', '--image-gen']), 0)
        self.assertEqual(launch.call_args.kwargs['cwd'], scope)
        sent = launch.call_args.kwargs['input'].decode()
        for expected in (self.rules, 'REFERENCE PREPARATION ONLY', 'No 3D generation', 'Reference manual content', 'Scoped task'):
            self.assertIn(expected, sent)

    def test_reference_prep_accepts_private_concepts_workspace(self):
        manual = self.root / 'Docs/Manual/03-conceito-e-referencias.md'
        manual.parent.mkdir(parents=True)
        manual.write_text('Reference manual content', encoding='utf8')
        scope = self.root / 'concepts/Undead/01-Skeleton'
        with patch.object(codex_run, 'ROOT', self.root), \
             patch.object(codex_run, 'load_directives', return_value=(self.rules, self.hashes)), \
             patch.object(codex_run, 'locate', return_value=('legacy', None)), \
             patch.object(codex_run, 'run_session', return_value=SimpleNamespace(returncode=0)) as launch, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.codex(scope, ['--reference-prep', '--image-gen']), 0)
            self.assertEqual(self.codex(scope, ['--reference-prep']), 1)
        self.assertEqual(launch.call_count, 1)
        self.assertEqual(launch.call_args.kwargs['cwd'], scope)
        self.assertIn('REFERENCE PREPARATION ONLY', launch.call_args.kwargs['input'].decode())

    def test_reference_prep_invalid_scope_or_stage_never_launches(self):
        concept = self.root / 'Creatures/Undead/Test/Concept'
        cases = [(concept, ['--reference-prep']),
                 (concept, ['--reference-prep', '--image-gen', '--stage', 'high']),
                 (concept, ['--reference-prep', '--image-gen', '--piece', 'Body']),
                 (concept.parent / 'Project', ['--reference-prep', '--image-gen']),
                 (self.root / '_tmp/prep', ['--reference-prep', '--image-gen'])]
        with patch.object(codex_run, 'ROOT', self.root), \
             patch.object(codex_run, 'load_directives', return_value=(self.rules, self.hashes)), \
             patch.object(codex_run, 'locate', return_value=('legacy', None)), \
             patch.object(codex_run, 'run_session') as launch, contextlib.redirect_stdout(io.StringIO()):
            for scope, extra in cases:
                with self.subTest(scope=scope, extra=extra):
                    self.assertEqual(self.codex(scope, extra), 1)
            launch.assert_not_called()

    def test_codex_missing_directives_never_launches(self):
        with patch.object(codex_run, 'load_directives', side_effect=FileNotFoundError('AGENTS')), \
             patch.object(codex_run, 'run_session') as launch, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.codex(self.root, []), 1)
            launch.assert_not_called()

    def test_uninitialized_character_cannot_take_legacy_path(self):
        scope = self.root / 'Creatures/Undead/Test/Concept'
        scope.mkdir(parents=True)
        with patch.object(codex_run, 'ROOT', self.root), \
             patch.object(codex_run, 'load_directives', return_value=(self.rules, self.hashes)), \
             patch.object(codex_run, 'locate', return_value=('legacy', None)), \
             patch.object(codex_run, 'run_session') as launch, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.codex(scope, ['--image-gen']), 1)
            launch.assert_not_called()

    def test_registered_reference_outside_project_is_protected(self):
        path = 'creatures/undead/test/concept/front.png'
        info = {'project': 'creatures/undead/test/project', 'open': [], 'registered': {path}}
        self.assertIsNotNone(guard_hook.writable(path, [info]))
        self.assertIsNone(guard_hook.writable('creatures/undead/test/concept/front-v2.png', [info]))

    def test_guard_suppresses_stale_open_attempt(self):
        state = self.root / 'Creatures/Undead/Test/Project/production.json'
        state.parent.mkdir(parents=True)
        attempt = 'Creatures/Undead/Test/Project/Body/Stages/01-high/a1'
        state.write_text(json.dumps({'events': [{'action': 'open', 'piece': 'Body', 'stage': 'high', 'data': {'dir': attempt}}]}))
        with patch.object(run, 'Production') as production:
            production.return_value.reference_status.return_value = {'ready': False, 'reason': 'reference tampered'}
            info = guard_hook.productions(self.root)[0]
            self.assertEqual(info['open'], [])
            self.assertIsNotNone(guard_hook.writable(attempt.lower() + '/mesh.blend', [info]))
            production.return_value.reference_status.return_value = {'ready': True, 'reason': 'ready'}
            self.assertEqual(guard_hook.productions(self.root)[0]['open'], [attempt.lower()])

    def test_guard_takes_a_hash_again_only_when_the_file_changed(self):
        picture, kept = self.root / 'front.png', {}
        picture.write_bytes(b'one')
        with patch.object(run, 'sha256', side_effect=run.sha256) as real:
            ask = guard_hook.remembering(kept, 'file', real)
            first = ask(picture)
            self.assertEqual((ask(picture), real.call_count), (first, 1))
            picture.write_bytes(b'two')                                    # the same size, a new date
            os.utime(picture, ns=(1, 1))
            self.assertEqual((ask(picture), real.call_count), (hashlib.sha256(b'two').hexdigest(), 2))
            picture.write_bytes(b'three')
            os.utime(picture, ns=(1, 1))                                   # the same date, a new size
            self.assertEqual((ask(picture), real.call_count), (hashlib.sha256(b'three').hexdigest(), 3))
        picture.unlink()
        with self.assertRaises(OSError):
            ask(picture)

    def test_guard_decides_as_before_with_kept_hashes(self):
        picture = self.root / 'front.png'
        picture.write_bytes(b'one')
        wanted = hashlib.sha256(b'one').hexdigest()
        asked = lambda: [{'open': ['attempt'] if run.sha256(picture) == wanted else []}]
        with patch.object(guard_hook, 'KEPT', self.root / 'kept/hashes.json'), patch.object(guard_hook, 'productions', asked):
            def once():                                                    # as one run of the hook: it changes these three
                with patch.object(run, 'sha256', run.sha256), patch.object(reference_gate, 'sha', reference_gate.sha), \
                        patch.object(reference_gate, 'pixels_sha', reference_gate.pixels_sha):
                    return guard_hook.productions_quickly()
            self.assertEqual([once(), once()], [[{'open': ['attempt']}]] * 2)
            self.assertTrue(guard_hook.KEPT.is_file())
            picture.write_bytes(b'tampered')
            self.assertEqual(once(), [{'open': []}])
            for broken in ('{"half', '[]', json.dumps({f'file|{picture}': 'text'})):
                guard_hook.KEPT.write_text(broken, encoding='utf8')
                self.assertEqual(once(), [{'open': []}])


if __name__ == '__main__':
    unittest.main()
