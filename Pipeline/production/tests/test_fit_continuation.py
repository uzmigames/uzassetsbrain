import os
import unittest
from unittest.mock import patch
import test_run as fixture
from test_run import OWNER, run


class FitContinuationCase(unittest.TestCase):
    setUp = fixture.RunCase.setUp
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    prod = fixture.RunCase.prod
    assembled_recipe = fixture.RunCase.assembled_recipe

    def source_review(self, accept=True):
        self.recipe['kinds']['separate_part']['stages'][0]['review'] = {
            'images': ['ref:canonical', 'output:high'],
            'reviewers': 'default', 'checklist': ['source detail']}
        self.assembled_recipe()
        self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass":false,"differences":["minor source detail"]}'):
            self.prod().review('Eyes')
        if accept:
            self.prod().accept(OWNER[0], continue_with_deviations=True, piece='Eyes')

    def test_continued_source_exposes_fit_and_keeps_deviations(self):
        self.source_review()
        p = self.prod()
        self.assertEqual(p.current('Eyes')[1], 'fit')
        state = p.state('Eyes', 'source')
        self.assertTrue(state['owner_continued'])
        self.assertTrue(state['retained_differences'])
        self.assertFalse(next(e for e in reversed(p.history('Eyes', 'source')) if e['action'] == 'review')['data']['passed'])
        p.open_next('Eyes')
        evidence = self.prod().assembled_inputs()['parts']['Eyes'][0]
        self.assertTrue(evidence['owner_continued'])
        self.assertEqual(evidence['retained_differences'], state['retained_differences'])

    def test_fit_only_adoption_preserves_source_history_hashes_and_budget(self):
        self.source_review()
        before = self.prod().state('Eyes', 'source')
        history = self.prod().history('Eyes', 'source')
        self.recipe['kinds']['separate_part']['stages'][1]['argv'].append('changed-fit.txt')
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        after = self.prod().state('Eyes', 'source')
        self.assertEqual(self.prod().history('Eyes', 'source'), history)
        for key in ('artifacts', 'attempts_used', 'deadline', 'owner_continued', 'retained_differences'):
            self.assertEqual(after[key], before[key], key)
        self.assertEqual(self.prod().current('Eyes')[1], 'fit')

    def test_base_dependency_releases_anatomy_fit_but_not_assembly_or_low(self):
        body = self.recipe['kinds']['body']['stages']
        base = dict(body[0], id='base')
        body.insert(0, base)
        anatomy = self.recipe['kinds'].pop('separate_part')
        anatomy['stages'][0].update(
            outputs={'high': 'high/*.blend'},
            argv=[fixture.PY, str(self.dir / 'tool.py'), '{out}', 'high/head.blend'])
        anatomy['stages'].append({
            'id': 'fit', 'mode': 'auto', 'time_box_h': 1,
            'argv': [fixture.PY, str(self.dir / 'tool.py'), '{out}', 'fit.blend'],
            'outputs': {'placed': 'fit.blend'}})
        self.recipe['kinds']['anatomy_part'] = anatomy
        self.recipe['required_pieces'] = {'anatomy_part': ['head']}
        self.recipe['lanes']['requires'] = {'anatomy_part': ['body/high']}
        self.recipe['assembly_kind'] = 'assembly'
        self.recipe['kinds']['assembly'] = {'stages': [{
            'id': 'assembled_high', 'mode': 'interactive', 'time_box_h': 1,
            'instructions': ['Review assembly'], 'tools': [],
            'outputs': {'scene': 'assembly.blend', 'board': 'board.png', 'report': 'report.json'},
            'gates': [{'id': 'fit', 'verdict': '{out}/report.json',
                       'pass': [{'key': 'status', 'equals': 'pass'}]}],
            'review': {'images': ['ref:canonical', 'output:board'],
                       'reviewers': 'default', 'checklist': ['Assembly fit']}}]}
        self.recipe['assembled_high_checkpoint'] = {
            'stage': 'assembled_high', 'prerequisites': {'body': 'high', 'anatomy_part': 'fit'}}
        self.write_recipe()
        self.init(pieces=('00-Body:body:G_Body', 'Head:anatomy_part:G_Head'))
        self.prod().open_next('00-Body')
        self.prod().open_next('Head')
        self.assertEqual(self.prod().current('Head')[2]['status'], 'blocked')
        self.assertEqual(self.prod().state('00-Body', 'base')['status'], 'done')
        self.assertNotEqual(self.prod().state('00-Body', 'high')['status'], 'done')
        self.recipe['lanes']['requires']['anatomy_part'] = ['body/base']
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.assertEqual(self.prod().current('Head')[1], 'fit')
        self.assertNotEqual(self.prod().current('Head')[2]['status'], 'blocked')
        self.prod().open_next('Head')
        self.assertEqual(self.prod().state('Head', 'fit')['status'], 'done')
        with self.assertRaises(run.Blocked):
            self.prod().assembled_inputs()
        with self.assertRaises(run.Blocked):
            self.prod().open_next('Assembly')
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'low_uv')
        self.assertFalse(self.prod().assembled_ready())
        self.prod().open_next('00-Body')
        self.assertEqual(self.prod().state('00-Body', 'high')['status'], 'done')
        self.assertEqual(self.prod().current('Assembly')[1], 'assembled_high')
        self.prod().assembled_inputs()
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'low_uv')

    def test_stale_continued_source_cannot_open_fit(self):
        self.source_review()
        self.prod().artifacts_of('source.high', 'Eyes')[0].write_text('changed source')
        with self.assertRaises(run.Blocked):
            self.prod().open_next('Eyes')
        self.assertFalse(self.prod().state('Eyes', 'source').get('owner_continued', False))

    def test_failed_technical_source_cannot_be_continued(self):
        self.source_review(accept=False)
        self.prod().append('result', 'Eyes', 'source', attempt=1, passed=False,
                           failures=['technical failure'], artifacts={}, gates=[])
        with self.assertRaisesRegex(run.Blocked, 'failed technical result'):
            self.prod().accept(OWNER[0], continue_with_deviations=True, piece='Eyes')
        self.assertNotEqual(self.prod().current('Eyes')[1], 'fit')


if __name__ == '__main__':
    unittest.main()


