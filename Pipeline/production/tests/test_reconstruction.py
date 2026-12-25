import contextlib
import io
import json
import os
import tempfile
import shutil
import unittest
import uuid
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixtures

run = fixtures.run


class ReconstructionTests(unittest.TestCase):
    write_recipe = fixtures.RunCase.write_recipe
    prod = fixtures.RunCase.prod

    def setUp(self):
        scratch = Path(os.environ.get('UZ_RECONSTRUCTION_TEST_DIR', run.ROOT / '_tmp'))
        scratch.mkdir(parents=True, exist_ok=True)
        class ScratchDirectory:
            def __init__(self):
                self.name = str(scratch / ('case-' + uuid.uuid4().hex))
                Path(self.name).mkdir()
            def cleanup(self):
                shutil.rmtree(self.name)
        with patch.object(tempfile, 'TemporaryDirectory', ScratchDirectory):
            fixtures.RunCase.setUp(self)
        body = self.recipe['kinds'].pop('body')
        body['stages'][0]['id'] = 'source'
        body['stages'].insert(1, {'id': 'fit', 'mode': 'auto', 'time_box_h': 1,
                               'argv': [fixtures.PY, str(self.dir / 'tool.py'), '{out}', 'fit.blend'],
                               'outputs': {'placed': 'fit.blend'}})
        self.recipe['kinds']['anatomy_part'] = body
        self.recipe['slice_kind'] = 'anatomy_part'
        self.recipe['piece_order'] = ['anatomy_part', 'separate_part', 'assembly']
        self.recipe['slice_visible_deadline_h'] = 1
        self.recipe['lanes']['requires'] = {}
        self.recipe['assembly_kind'] = 'assembly'
        eye_source = self.recipe['kinds']['separate_part']['stages'][0]
        eye_source['outputs'] = {'high': 'high/*.blend'}
        eye_source['argv'] = [fixtures.PY, str(self.dir / 'tool.py'), '{out}', 'high/eye.blend']
        self.recipe['kinds']['separate_part']['stages'].append(deepcopy(body['stages'][1]))
        self.recipe['kinds']['assembly'] = {'stages': [
            {'id': 'assembled_high', 'mode': 'interactive', 'time_box_h': 1,
             'outputs': {'scene': 'assembly.blend', 'board': 'board.png', 'report': 'report.json'},
             'gates': [{'id': 'fit', 'verdict': '{out}/report.json', 'pass': [{'key': 'status', 'equals': 'pass'}]}],
             'review': {'images': ['ref:canonical', 'output:board'], 'reviewers': 'default',
                        'checklist': ['All parts have correct proportions and fit']},
             'instructions': ['Review saved original highs'], 'tools': []},
            {'id': 'engine_check', 'mode': 'missing', 'time_box_h': 1, 'outputs': {}, 'build': 'engine'}]}
        self.recipe['assembled_high_checkpoint'] = {'stage': 'assembled_high',
            'prerequisites': {'anatomy_part': 'fit', 'separate_part': 'fit'}}
        self.write_recipe()
        fixtures.RunCase.init(self, ('03-Head:anatomy_part:Head_Skin,Head_Hair', 'Eyes:separate_part:Eyes',
                                    'Other:separate_part:Other'))
        self.prod().open_next('03-Head')
        self.prod().open_next('03-Head')
        self.prod().open_next('Eyes')
        self.prod().open_next('Eyes')
        self.prod().open_next('Other')
        self.prod().open_next('Other')
        self.prod().open_next('Assembly')
        self.start = run.now() + timedelta(days=1)
        self.current = self.start + timedelta(minutes=1)
        self.end = self.start + timedelta(hours=2)
        run.now = lambda: self.current
        self.context = self.creature / 'Temp/coordination/resume.json'
        self.context.parent.mkdir(parents=True)
        self.evidence_image = self.context.parent / 'failure.png'
        fixtures.image(self.evidence_image, (17, 28, 39))
        self.context.write_text(json.dumps({'images': [{'path': 'Temp/coordination/failure.png',
            'sha256': run.sha256(self.evidence_image), 'label': 'Current failed layout'}], 'blocker': {
            'id': 'OCC-0001', 'first_failure_utc': (self.start - timedelta(days=1)).isoformat(),
            'methods_spent': 3, 'diagnosis': 'Fused source cannot meet construction UV gate',
            'changed_input': 'Generate separate bald head and solid stylized hair',
            'stop_condition': 'One source attempt and fixed UTC deadline'}}))
        old = json.loads((self.creature / 'Concept/reference-package.json').read_text())
        contract = json.loads((self.creature / old['contract']).read_text())
        contract['source_reconstructions'] = {'03-Head': {'reference_scope': 'head_neck',
            'construction': 'Separate head and stylized solid hair authoring sources',
            'dependent_stages': [['Eyes', 'fit']]}}
        contract['texture_sets'] = {'03-Head': ['Head_Skin', 'Head_Hair']}
        self.contract = self.creature / 'Concept/contract-v2.json'
        self.contract.write_text(json.dumps(contract))
        old['contract'] = 'Concept/contract-v2.json'
        fixtures.image(self.creature / 'Concept/bald-front.png', (77, 88, 99))
        old['anatomy']['front'] = 'Concept/bald-front.png'
        self.manifest = 'Concept/reference-package-v2.json'
        (self.creature / self.manifest).write_text(json.dumps(old))

    def tearDown(self):
        fixtures.RunCase.tearDown(self)

    def resume(self, **kw):
        args = dict(started=self.start.isoformat(), deadline=self.end.isoformat(),
                    stages=['03-Head/source', '03-Head/fit', '03-Head/paint', 'Assembly/assembled_high'],
                    block_id='grant-1', context_evidence=str(self.context), api=run)
        args.update(kw)
        return run.reconstruction.resume(self.prod(), **args)

    def test_panel_resume_preserves_history_spent_counts_and_stricter_box(self):
        p = self.prod()
        old = deepcopy(p.events)
        head = p.state('03-Head', 'source')
        other = p.state('Other', 'source')
        self.assertIn('BLOCK RESUMED BY PANEL', self.resume())
        p = self.prod()
        self.assertEqual(old, p.events[:len(old)])
        self.assertEqual(p.events[-1]['action'], 'panel_resume_block')
        current = p.state('03-Head', 'source')
        self.assertEqual(current['attempts_used'], head['attempts_used'])
        self.assertEqual(current['started'], head['started'])
        self.assertEqual(current['attempts_max'], head['attempts_max'] + 1)
        self.assertEqual(current['status'], 'done')
        self.assertEqual(p.state('Other', 'source'), other)
        self.assertEqual(p.visible_deadline(), self.end)
        self.assertEqual(p.state('03-Head', 'fit')['deadline'], (self.start + timedelta(hours=1)).isoformat())
        self.assertEqual(p.state('03-Head', 'paint')['deadline'], self.end.isoformat())
        self.assertEqual(p.events[-1]['data']['blocker']['methods_spent'], 3)
        with self.assertRaises(run.Blocked):
            self.resume()

    def test_invalid_resume_and_missing_evidence_fail_closed(self):
        original = self.prod().path.read_bytes()
        cases = [dict(context_evidence=None), dict(stages=['Other/unknown']), dict(stages=[]),
                 dict(stages=['03-Head/fit', '03-Head/fit']), dict(block_id=None),
                 dict(deadline=(self.start + timedelta(hours=4)).isoformat()),
                 dict(started=self.start.replace(tzinfo=None).isoformat())]
        for args in cases:
            with self.subTest(args=args), self.assertRaises((run.Blocked, run.Invalid, ValueError)):
                self.resume(**args)
        self.assertEqual(original, self.prod().path.read_bytes())

    def test_panel_no_or_missing_vote_never_grants(self):
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass":false,"differences":["missing proof"]}'):
            self.assertTrue(self.resume().startswith('DECISION REFUSED'))
        self.assertFalse(any(e['action'] == 'panel_resume_block' for e in self.prod().events))
        with patch.dict(os.environ, PANEL_SKIP='b/two.1'):
            self.assertTrue(self.resume().startswith('DECISION REFUSED'))
        self.assertFalse(any(e['action'] == 'panel_resume_block' for e in self.prod().events))

    def time_panel(self, votes, unavailable=None):
        self.recipe['reviewers_default'] = ['a/one', 'b/two.1', 'c/three']
        self.write_recipe()
        p = self.prod()
        p.unavailable = unavailable or {}
        differences = [f'{who}: denied' for who, v in votes.items() if not v['pass']]
        with patch.object(run.Production, 'panel', return_value=(not differences, votes, differences, self.creature)):
            return p.panel_decision('character', 'resume_block', 'grant time', [], 'resume-block',
                                    require_unanimous=True)[0]

    def test_time_grant_split_denied_unanimity_passes(self):
        votes = {name: {'pass': True, 'differences': []} for name in ('a/one', 'b/two.1', 'c/three')}
        self.assertTrue(self.time_panel(votes))
        votes['c/three'] = {'pass': False, 'differences': ['not justified']}
        self.assertFalse(self.time_panel(votes))
        self.assertFalse(self.prod().events[-1]['data']['passed'])

    def test_time_grant_only_quota_can_excuse_third_vote(self):
        votes = {name: {'pass': True, 'differences': []} for name in ('a/one', 'b/two.1')}
        self.assertTrue(self.time_panel(votes, {'c/three': 'Provider usage limit reached'}))
        self.assertFalse(self.time_panel(votes, {'c/three': 'HTTP timeout'}))
        self.assertFalse(self.time_panel(votes))
        self.assertFalse(self.time_panel({'a/one': votes['a/one']},
                                        {'b/two.1': 'usage limit', 'c/three': 'usage limit'}))

    def test_resume_requests_unanimity_for_checkpoint_too(self):
        calls = []
        def denied(p, *args, **kwargs):
            calls.append(kwargs)
            return False, {}, ['denied'], self.creature, None
        with patch.object(run.Production, 'panel_decision', denied):
            self.assertTrue(self.resume(stages=['Assembly/assembled_high']).startswith('DECISION REFUSED'))
        self.assertTrue(calls[0]['require_unanimous'])

    def test_scoped_references_invalidate_head_attachment_and_assembly_only(self):
        p = self.prod()
        before = {x: p.state(*x) for x in p.order()}
        old = deepcopy(p.events)
        self.assertIn('REFERENCES PASSED', p.references(self.manifest, reconstruct_piece='03-Head'))
        p = self.prod()
        self.assertEqual(old, p.events[:len(old)])
        for pair in [('03-Head', 'source'), ('03-Head', 'fit'), ('Eyes', 'fit'), ('Assembly', 'assembled_high')]:
            self.assertNotEqual(p.state(*pair)['status'], 'done')
            for key in ('attempts_used', 'attempts_max', 'started', 'deadline'):
                self.assertEqual(p.state(*pair)[key], before[pair][key])
        for pair in [('Eyes', 'source'), ('Other', 'source'), ('Other', 'fit')]:
            self.assertEqual(p.state(*pair), before[pair])
        self.assertTrue(p.reference_status()['ready'])
        self.assertFalse(p.assembled_ready())
        self.assertFalse(p.changed_artifacts())
        run.Production.check_chain(p.data)

    def test_unrelated_contract_or_reference_changes_rejected(self):
        original = self.prod().path.read_bytes()
        raw = self.contract.read_text()
        for key, value in [('height_m', 5), ('construction', 'changed entire creature'),
                           ('texture_sets', {'03-Head': ['Skin'], 'Other': ['New']})]:
            data = json.loads(raw)
            data[key] = value
            self.contract.write_text(json.dumps(data))
            with self.assertRaises(run.Invalid):
                self.prod().references(self.manifest, reconstruct_piece='03-Head')
        self.contract.write_text(raw)
        path = self.creature / self.manifest
        data = json.loads(path.read_text())
        data['details']['hand_front'] = data['details']['face']
        path.write_text(json.dumps(data))
        with self.assertRaises((run.Invalid, ValueError)):
            self.prod().references(self.manifest, reconstruct_piece='03-Head')
        self.assertEqual(original, self.prod().path.read_bytes())

    def test_changed_registered_artifact_cannot_sneak_through(self):
        p = self.prod()
        source = p.state('Other', 'source')['artifacts']['high'][0]['path']
        Path(run.ROOT / source).write_text('unrelated modified geometry')
        for action in (lambda: p.references(self.manifest, reconstruct_piece='03-Head'), self.resume):
            with self.assertRaises(run.Blocked):
                action()

    def test_old_package_must_remain_and_dependency_cannot_reopen_source(self):
        data = json.loads(self.contract.read_text())
        data['source_reconstructions']['03-Head']['dependent_stages'] = [['Eyes', 'source']]
        self.contract.write_text(json.dumps(data))
        with self.assertRaises(run.Invalid):
            self.prod().references(self.manifest, reconstruct_piece='03-Head')
        old = self.creature / 'Concept/contract.json'
        old.write_text(old.read_text() + '\n')
        with self.assertRaises(run.Blocked):
            self.prod().references(self.manifest, reconstruct_piece='03-Head')

    def test_evidence_change_during_panel_never_grants(self):
        original = run.Production.panel_decision
        def changed(p, *args, **kwargs):
            outcome = original(p, *args, **kwargs)
            self.context.write_text('{}')
            return outcome
        with patch.object(run.Production, 'panel_decision', changed), self.assertRaises(run.Blocked):
            self.resume()
        self.assertFalse(any(e['action'] == 'panel_resume_block' for e in self.prod().events))

    def test_original_blocker_history_cannot_restart_and_same_input_cannot_regrant(self):
        self.resume()
        with self.assertRaises(run.Blocked):
            self.resume(block_id='grant-2')
        raw = self.context.read_text()
        for key, value in [('methods_spent', 0), ('first_failure_utc', self.start.isoformat())]:
            data = json.loads(raw)
            data['blocker']['changed_input'] = 'New diagnosed construction'
            data['blocker'][key] = value
            self.context.write_text(json.dumps(data))
            with self.assertRaises(run.Blocked):
                self.resume(block_id='grant-2')

    def test_routine_hours_cannot_move_fixed_panel_stop(self):
        self.resume()
        p = self.prod()
        before = p.state('03-Head', 'fit')['deadline']
        p.append('decision', '03-Head', 'fit', by='panel', hours=8, attempts=0)
        p.append('decision', '03-Head', 'paint', by='panel', hours=8, attempts=0, visible_deadline=True)
        self.assertEqual(p.state('03-Head', 'fit')['deadline'], before)
        self.assertEqual(p.visible_deadline(), self.end)
        self.current = self.end + timedelta(seconds=1)
        self.assertEqual(self.prod().state('03-Head', 'paint')['status'], 'blocked')

    def test_reference_pass_without_per_item_evidence_never_invalidates(self):
        old = self.prod().state('03-Head', 'source')
        with patch.dict(os.environ, REFERENCE_RAW_VERDICT='1'):
            self.assertIn('REFERENCES FAILED', self.prod().references(self.manifest, reconstruct_piece='03-Head'))
        self.assertEqual(self.prod().state('03-Head', 'source'), old)
        self.assertFalse(any(e['action'] == 'invalidated' and e['data'].get('reconstruction')
                             for e in self.prod().events))
        self.assertFalse(self.prod().reference_status()['ready'])
        self.assertIn('REFERENCES PASSED', self.prod().references(self.manifest, reconstruct_piece='03-Head'))

    def test_cli_panel_authority_and_reference_flag(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = run.main(['resume-block', str(self.creature), '--panel', '--context-evidence', str(self.context),
                             '--id', 'cli-grant', '--started', self.start.isoformat(), '--deadline', self.end.isoformat(),
                             '--stage', '03-Head/source'])
        self.assertEqual(code, 0, output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = run.main(['references', str(self.creature), '--manifest', self.manifest, '--reconstruct-piece', '03-Head'])
        self.assertEqual(code, 0, output.getvalue())

    def test_resumption_attaches_actual_verified_images(self):
        original = run.Production.panel_decision
        seen = []
        def capture(p, piece, stage, question, images, *args, **kwargs):
            seen.extend(images)
            return original(p, piece, stage, question, images, *args, **kwargs)
        with patch.object(run.Production, 'panel_decision', capture):
            self.resume()
        self.assertEqual(seen, [self.evidence_image.resolve()])

    def test_images_missing_stale_fake_or_outside_scope_fail_before_panel(self):
        original = self.context.read_text()
        for items in (None, [], [{'path': 'Temp/coordination/missing.png', 'sha256': '0' * 64, 'label': 'missing'}],
                      [{'path': 'Temp/coordination/failure.png', 'sha256': '0' * 64, 'label': 'stale'}],
                      [{'path': '../other.png', 'sha256': '0' * 64, 'label': 'outside'}]):
            data = json.loads(original)
            data['images'] = items
            self.context.write_text(json.dumps(data))
            with patch.object(run.Production, 'panel_decision') as panel, self.assertRaises(ValueError):
                self.resume()
            panel.assert_not_called()
        self.context.write_text(original)
        self.evidence_image.write_text('Not an image')
        data = json.loads(original)
        data['images'][0]['sha256'] = run.sha256(self.evidence_image)
        self.context.write_text(json.dumps(data))
        with patch.object(run.Production, 'panel_decision') as panel, self.assertRaises(OSError):
            self.resume()
        panel.assert_not_called()

    def test_image_change_during_transport_cannot_grant(self):
        original = run.Production.panel_decision
        def change(p, *args, **kwargs):
            result = original(p, *args, **kwargs)
            fixtures.image(self.evidence_image, (12, 34, 56))
            return result
        with patch.object(run.Production, 'panel_decision', change), self.assertRaises(ValueError):
            self.resume()
        self.assertFalse(any(e['action'] == 'panel_resume_block' for e in self.prod().events))

    def test_adoption_build_attaches_context_images(self):
        context = run.load_context_evidence(self.creature, self.context)
        p = self.prod()
        result = run.build_decision_evidence(p.recipe, p.recipe, root=run.ROOT, creature=self.creature,
            piece='03-Head', stage='source', history=[], artifacts={}, context=context)
        self.assertEqual(result['images'], [self.evidence_image.resolve()])

    def test_adoption_and_budget_decisions_attach_and_recheck_context_images(self):
        original = run.Production.panel_decision
        seen = []
        def capture(p, piece, stage, question, images, *args, **kwargs):
            seen.append(images)
            return original(p, piece, stage, question, images, *args, **kwargs)
        with patch.object(run.Production, 'panel_decision', capture):
            self.prod().decide(panel=True, attempts=1, lane='Assembly', context_evidence=str(self.context))
            self.prod().decide(panel=True, adopt_recipe=True, lane='Assembly', context_evidence=str(self.context))
        self.assertEqual(seen, [[self.evidence_image.resolve()], [self.evidence_image.resolve()]])
        def change(p, *args, **kwargs):
            result = original(p, *args, **kwargs)
            fixtures.image(self.evidence_image, (11, 22, 33))
            return result
        with patch.object(run.Production, 'panel_decision', change), self.assertRaises(ValueError):
            self.prod().decide(panel=True, adopt_recipe=True, lane='Assembly', context_evidence=str(self.context))


if __name__ == '__main__':
    unittest.main()
