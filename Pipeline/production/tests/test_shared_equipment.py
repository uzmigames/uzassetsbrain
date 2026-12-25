"""Two disposable runner creatures; no production assets, apps or remote reviewers.

Reference-package validation has its own suite. These tests stub only that prerequisite
and use actual init/next/submit/share/status command paths plus a local fake panel.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from Pipeline.production import run, shared_equipment as shared


PANEL = r'''
import json, pathlib, sys
prompt, folder, *args = sys.argv[1:]
models = args[:args.index('--img')]
text = pathlib.Path(prompt).read_text(encoding='utf8')
checks = next(json.loads(line.split(': ', 1)[1]) for line in text.splitlines() if line.startswith('STAGE_CHECKS: '))
out = pathlib.Path(folder)
status = {}
for name in models:
    response = {'pass': True, 'differences': [], 'checks': [
        {'item': item, 'images': checks['images'], 'observation': 'Synthetic fixture shows the assigned shape in the registered image.'}
        for item in checks['items']]}
    (out / (name.replace('/', '_').replace('.', '-') + '.md')).write_text(json.dumps(response))
    status[name] = {'status': 'ok'}
(out / '_status.json').write_text(json.dumps(status))
'''


class SharedEquipmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        recipes = self.root / 'recipes'
        recipes.mkdir()
        self.panel = self.root / 'panel.py'
        self.panel.write_text(PANEL, encoding='utf8')
        self.recipe = {
            'slice_kind': 'garment', 'owner_checkpoint_after': 'fit', 'required_refs': ['canonical'], 'reviewers_default': ['fixture/one'],
            'kinds': {'garment': {'stages': [
                {'id': 'source', 'mode': 'interactive', 'time_box_h': 2, 'attempts': 3,
                 'instructions': ['Author source'], 'tools': [],
                 'outputs': {'high': 'high.blend', 'board': 'board.png'},
                 'review': {'images': ['output:board'], 'reviewers': 'default', 'checklist': ['Construction matches']}},
                {'id': 'fit', 'mode': 'interactive', 'time_box_h': 2, 'attempts': 3,
                 'instructions': ['Fit source'], 'tools': [], 'outputs': {'placed': 'placed.blend'}}]}}}
        (recipes / 'fixture.json').write_text(json.dumps(self.recipe), encoding='utf8')
        for name, value in [('ROOT', self.root), ('RECIPES', recipes), ('PANEL', self.panel)]:
            patcher = patch.object(run, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(run.Production, 'reference_status', return_value={'ready': True, 'reason': 'isolated fixture'})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.a, self.b = self.create('A'), self.create('B')

    def cli(self, *args, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = run.main(list(map(str, args)))
        self.assertEqual(result, code, output.getvalue())
        return output.getvalue()

    def create(self, name):
        creature = self.root / 'Creatures/Test' / name
        (creature / 'Concept').mkdir(parents=True)
        Image.new('RGB', (16, 16), (80, 120, 160)).save(creature / 'Concept/front.png')
        (run.RECIPES / f'{name}.json').write_text(json.dumps(self.recipe), encoding='utf8')
        self.cli('init', creature, '--recipe', name, '--piece', 'Hat:garment:Outfit',
                 '--ref', 'canonical=Concept/front.png')
        return creature

    def p(self, creature):
        return run.Production(str(creature))

    def candidate(self, creature, review=True):
        self.cli('next', creature)
        p = self.p(creature)
        state = p.state('Hat', 'source')
        out = p.attempt_dir('Hat', 'source', state['attempt'])
        (out / 'high.blend').write_text('immutable equipment fixture', encoding='utf8')
        Image.new('RGB', (16, 16), (80, 120, 160)).save(out / 'board.png')
        self.cli('submit', creature)
        if review:
            self.cli('review', creature)
        return out

    def bind(self, target=None, source=None, name='hat', code=0):
        return self.cli('share-equipment', target or self.b, '--piece', 'Hat', '--stage', 'source', '--name', name,
                        '--source-creature', source or self.a, '--source-piece', 'Hat', '--source-stage', 'source', code=code)

    def complete_target(self):
        self.candidate(self.b)
        self.cli('next', self.b)
        p = self.p(self.b)
        out = p.attempt_dir('Hat', 'fit', p.state('Hat', 'fit')['attempt'])
        (out / 'placed.blend').write_text('placed fixture')
        self.cli('submit', self.b)

    def test_cli_binding_is_reference_not_stage_pass_and_resolves_exact_output(self):
        source = self.candidate(self.a)
        before = self.p(self.a).path.read_bytes()
        self.assertIn('SHARED EQUIPMENT', self.bind())
        p = self.p(self.b)
        self.assertEqual(p.state('Hat', 'source')['status'], 'pending')
        self.assertEqual(p.state('Hat', 'source')['attempts_used'], 0)
        self.assertEqual(Path(p.expand('{shared:hat.high}', 'Hat', 'source', self.root, {})), source / 'high.blend')
        self.assertEqual(before, self.p(self.a).path.read_bytes())
        count = len(p.events)
        self.bind()
        self.assertEqual(len(self.p(self.b).events), count)
        self.complete_target()
        self.assertEqual(self.p(self.b).state('Hat', 'fit')['status'], 'done')

    def test_pending_and_review_pending_and_rejected_sources_refused(self):
        self.bind(code=1)
        self.candidate(self.a, review=False)
        self.bind(code=1)
        p = self.p(self.a)
        p.append('review', 'Hat', 'source', attempt=1, passed=False,
                 verdicts={'fixture/one': {'pass': False, 'differences': ['fixture rejected']}},
                 differences=['fixture rejected'])
        self.bind(code=1)
        self.assertFalse(shared.bindings(self.p(self.b)))

    def test_changed_bytes_invalidate_target_once_and_do_not_refund_budget(self):
        source = self.candidate(self.a)
        self.bind()
        self.complete_target()
        before = self.p(self.b)
        old_events = [e['hash'] for e in before.events]
        budgets = {s: before.state('Hat', s) for s in ('source', 'fit')}
        original = (source / 'high.blend').read_bytes()
        (source / 'high.blend').write_text('changed source')
        self.assertIn('BLOCKED: shared equipment hat', self.cli('status', self.b))
        after = self.p(self.b)
        self.assertEqual([e['hash'] for e in after.events[:len(old_events)]], old_events)
        for stage, old in budgets.items():
            new = after.state('Hat', stage)
            self.assertNotEqual(new['status'], 'done')
            for key in ('attempts_used', 'attempts_max', 'started', 'deadline'):
                self.assertEqual(new[key], old[key])
        count = len(after.events)
        self.cli('status', self.b)
        self.assertEqual(len(self.p(self.b).events), count)
        (source / 'high.blend').write_bytes(original)
        self.cli('next', self.b, code=1)
        self.bind()
        self.cli('next', self.b)
        self.assertEqual(self.p(self.b).state('Hat', 'source')['attempt'], 2)

    def test_reopened_source_invalidates_even_while_old_files_remain(self):
        source = self.candidate(self.a)
        self.bind()
        self.complete_target()
        self.p(self.a).append('invalidated', 'Hat', 'source', reason=['fixture source reopened'])
        self.assertTrue((source / 'high.blend').exists())
        self.cli('next', self.b, code=1)
        self.assertNotEqual(self.p(self.b).state('Hat', 'fit')['status'], 'done')
        self.assertIn('CHANGED shared equipment', self.cli('verify', self.b, code=1))

    def test_self_and_transitive_cycles_refused(self):
        self.candidate(self.a)
        self.bind(target=self.a, source=self.a, code=2)
        self.bind()
        self.candidate(self.b)
        self.bind(target=self.a, source=self.b, code=2)
        self.assertFalse(shared.bindings(self.p(self.a)))

    def test_transitive_dependency_change_propagates_without_mutating_middle_source(self):
        self.candidate(self.a)
        self.bind()
        self.candidate(self.b)
        c = self.create('C')
        self.bind(target=c, source=self.b)
        self.candidate(c)
        before = self.p(self.b).path.read_bytes()
        self.p(self.a).append('invalidated', 'Hat', 'source', reason=['upstream reopened'])
        self.assertIn('BLOCKED', self.cli('status', c))
        self.assertEqual(before, self.p(self.b).path.read_bytes())
        self.assertNotEqual(self.p(c).state('Hat', 'source')['status'], 'done')

    def test_missing_output_and_escaping_paths_refused(self):
        self.candidate(self.a)
        self.bind()
        p = self.p(self.b)
        for ref in ('hat.missing', '../hat.high', 'hat../high', 'unknown.high'):
            with self.assertRaises(run.Invalid):
                p.expand('{shared:' + ref + '}', 'Hat', 'source', self.root, {})
        self.bind(source=self.root.parent, name='outside', code=2)
        a = self.p(self.a)
        result = next(e for e in a.events if e['action'] == 'result')
        result['data']['artifacts']['high'][0]['path'] = '../outside.blend'
        previous = None
        for event in a.events:
            event['prev'] = previous
            event['hash'] = run.event_hash(event)
            previous = event['hash']
        # Deliberately corrupt a disposable fixture, never a production ledger.
        a.path.write_text(json.dumps(a.data), encoding='utf8')
        self.bind(name='unsafe', code=2)

    def test_assembly_and_explicit_consumers_invalidate_across_piece_order(self):
        self.candidate(self.a)
        recipe = json.loads(json.dumps(self.recipe))
        recipe.update(slice_kind='body', owner_checkpoint_after='rig', assembly_kind='assembly',
                      assembled_high_checkpoint={'stage': 'assembled_high',
                                                 'prerequisites': {'body': 'high', 'garment': 'fit'}})
        def stage(name, instruction='fixture'):
            return {'id': name, 'mode': 'interactive', 'time_box_h': 2,
                    'instructions': [instruction], 'tools': [], 'outputs': {}}
        recipe['kinds'] = {'body': {'stages': [stage('high'), stage('rig', '{shared:hat.high}')]},
                           'garment': recipe['kinds']['garment'],
                           'assembly': {'stages': [stage('assembled_high')]}}
        recipe['kinds']['assembly']['stages'][0].update(
            outputs={'scene': 'assembly.blend', 'board': 'board.png', 'report': 'report.json'},
            gates=[{'id': 'fixture', 'verdict': '{out}/report.json',
                    'pass': [{'key': 'status', 'equals': 'pass'}]}],
            review={'images': ['ref:canonical', 'output:board'], 'reviewers': 'default',
                    'checklist': ['Assembly matches']})
        (run.RECIPES / 'assembled.json').write_text(json.dumps(recipe))
        c = self.root / 'Creatures/Test/Assembled'
        (c / 'Concept').mkdir(parents=True)
        Image.new('RGB', (16, 16)).save(c / 'Concept/front.png')
        self.cli('init', c, '--recipe', 'assembled', '--piece', 'Body:body', '--piece', 'Hat:garment:Outfit',
                 '--ref', 'canonical=Concept/front.png')
        self.bind(target=c)
        p = self.p(c)
        # Seed finished stages only in this disposable invalidation fixture.
        for piece, step in p.order():
            p.append('open', piece, step, attempt=1, dir=run.rel(p.attempt_dir(piece, step, 1)), token='fixture')
            p.append('result', piece, step, attempt=1, passed=True, artifacts={}, failures=[])
            if p.stage_def(piece, step).get('review'):
                p.append('review', piece, step, attempt=1, passed=True,
                         verdicts={'fixture/one': {'pass': True, 'differences': []}}, differences=[])
        self.p(self.a).append('invalidated', 'Hat', 'source', reason=['fixture reopened'])
        self.cli('status', c)
        p = self.p(c)
        self.assertEqual(p.state('Body', 'high')['status'], 'done')
        for piece, step in [('Body', 'rig'), ('Hat', 'source'), ('Hat', 'fit'), ('Assembly', 'assembled_high')]:
            self.assertNotEqual(p.state(piece, step)['status'], 'done')
            self.assertEqual(p.state(piece, step)['attempts_used'], 1)

    def test_source_artifact_mutation_during_snapshot_is_refused(self):
        source = self.candidate(self.a) / 'high.blend'
        original = run.sha256
        changed = False
        def mutate(path):
            nonlocal changed
            value = original(path)
            if Path(path) == source and not changed:
                changed = True
                source.write_text('source modified concurrently')
            return value
        with patch.object(run, 'sha256', side_effect=mutate):
            self.bind(code=1)
        self.assertFalse(shared.bindings(self.p(self.b)))

    def test_owner_continuation_policy_does_not_convert_to_acceptance(self):
        self.candidate(self.a)
        original = run.Production.state
        def continued(p, piece, stage):
            result = original(p, piece, stage)
            if p.creature == self.a and stage == 'source':
                result['owner_continued'] = True
            return result
        with patch.object(run.Production, 'state', continued):
            self.assertIn('excluded by this binding policy', self.bind(code=1))
        self.assertFalse(shared.bindings(self.p(self.b)))

    def test_stale_source_recipe_and_reference_refuse_binding(self):
        self.candidate(self.a)
        original = run.Production.reference_status
        def reference(p):
            return {'ready': False, 'reason': 'source contract changed'} if p.creature == self.a else original(p)
        with patch.object(run.Production, 'reference_status', reference):
            self.bind(code=1)
        source_recipe = self.p(self.a).recipe_path
        source_recipe.write_text(source_recipe.read_text() + '\n')
        self.bind(code=1)
        self.assertFalse(shared.bindings(self.p(self.b)))

    def test_source_ledger_mutation_during_snapshot_is_refused(self):
        self.candidate(self.a)
        original = run.sha256
        ledger = self.p(self.a).path
        calls = 0
        def unstable(path):
            nonlocal calls
            value = original(path)
            if Path(path) == ledger:
                calls += 1
                if calls == 3:
                    return 'changed-during-snapshot'
            return value
        with patch.object(run, 'sha256', side_effect=unstable):
            self.bind(code=1)
        self.assertFalse(shared.bindings(self.p(self.b)))


if __name__ == '__main__':
    unittest.main()
