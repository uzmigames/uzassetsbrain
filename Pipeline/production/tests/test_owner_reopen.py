"""Owner-directed reopen of one done stage of one piece: only that piece's stage onward and the assembly reopen."""
import os
import unittest
from unittest.mock import patch

import test_run as fixture
from test_run import OWNER, run


class OwnerReopenCase(unittest.TestCase):
    setUp = fixture.RunCase.setUp
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    prod = fixture.RunCase.prod
    assembled_recipe = fixture.RunCase.assembled_recipe

    def continued_source(self):
        self.recipe['kinds']['separate_part']['stages'][0]['review'] = {
            'images': ['ref:canonical', 'output:high'], 'reviewers': 'default', 'checklist': ['source detail']}
        self.assembled_recipe()
        self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass":false,"differences":["overlaps other parts"]}'):
            self.prod().review('Eyes')
        self.prod().accept(OWNER[0], continue_with_deviations=True, piece='Eyes')

    def test_reopen_redoes_only_that_piece_and_keeps_budget(self):
        self.continued_source()
        p = self.prod()
        before = p.state('Eyes', 'source')
        body = p.state('00-Body', p.stages('00-Body')[0]['id'])
        message = p.reopen('Eyes', 'source', OWNER[1])
        self.assertIn('Eyes/source', message)
        q = self.prod()
        after = q.state('Eyes', 'source')
        self.assertEqual(after['status'], 'pending')
        self.assertEqual(after['attempts_used'], before['attempts_used'])
        self.assertEqual(after['deadline'], before['deadline'])
        self.assertEqual(q.state('00-Body', q.stages('00-Body')[0]['id']), body)    # sibling untouched
        self.assertEqual(q.current('Eyes')[1], 'source')

    def test_reopen_after_the_assembly_prerequisite_keeps_the_assembly(self):
        # dummy head UV redo: a low/UV, bake or paint redo leaves the accepted assembly alone; a
        # source or fit redo still reopens it
        paint = {'id': 'paint', 'mode': 'interactive', 'time_box_h': 1, 'instructions': ['paint'],
                 'outputs': {'board': 'review/board.png'}}
        self.assembled_recipe(after_fit=[paint])
        p = self.prod()
        assembly = next(x['id'] for x in p.pieces if x['kind'] == 'assembly')
        with patch.object(run.Production, 'preflight'), \
             patch.object(run.Production, 'state', return_value={'status': 'done'}), \
             patch.object(run.Production, 'history', return_value=[{'action': 'result'}]), \
             patch.object(run.Production, 'append') as append:
            p.reopen('Eyes', 'paint', OWNER[1])
            later = {(c.args[1], c.args[2]) for c in append.call_args_list}
            append.reset_mock()
            p.reopen('Eyes', 'source', OWNER[1])
            earlier = {(c.args[1], c.args[2]) for c in append.call_args_list}
        self.assertEqual(later, {('Eyes', 'paint')})
        self.assertIn((assembly, 'assembled_high'), earlier)
        self.assertIn(('Eyes', 'fit'), earlier)

    def test_restore_assembly_after_a_downstream_reopen(self):
        # the invalidation a reopen of a stage after the prerequisite made (old rule) is restored; one of the
        # prerequisite itself is not
        self.continued_source()
        p = self.prod()
        assembly = next(x['id'] for x in p.pieces if x['kind'] == 'assembly')
        p.append('invalidated', assembly, 'assembled_high', by='owner', quote=OWNER[1],
                 reason=['owner reopened Eyes/source for a redo'])
        with self.assertRaisesRegex(run.Blocked, 'built from'):
            self.prod().restore_assembly()

    def test_panel_reopens_with_context_evidence(self):
        # a technique the panel chose may reopen a done stage
        import json
        self.continued_source()
        context = self.prod().creature / 'Temp/coordination/reopen/context.json'
        context.parent.mkdir(parents=True)
        context.write_text(json.dumps({'technique': 'remove the generated hands at source'}))
        relative = 'Temp/coordination/reopen/context.json'
        with self.assertRaisesRegex(run.Blocked, 'context-evidence'):
            self.prod().reopen('Eyes', 'source', panel=True)
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": false, "differences": ["not bounded"]}'):
            self.assertIn('REOPEN REFUSED', self.prod().reopen('Eyes', 'source', panel=True, context_evidence=relative))
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": true, "differences": []}'):
            self.assertIn('REOPENED by the panel', self.prod().reopen('Eyes', 'source', panel=True, context_evidence=relative))
        event = next(e for e in reversed(self.prod().events) if e['action'] == 'invalidated')
        self.assertEqual(event['data']['by'], 'panel')
        self.assertEqual(event['data']['context_evidence']['path'], relative)
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'pending')
        # a budget decision on the reopened stage still shows its earlier results and the next repair entry
        repair = self.prod().creature / 'Concept/Parts/repairs/Eyes-a2.json'
        repair.parent.mkdir(parents=True)
        repair.write_text(json.dumps({'failed_check': 'overlap', 'change': 'new method', 'entry': {}}))
        p = self.prod()
        records = p.repair_decision_evidence('Eyes', 'source', p.state('Eyes', 'source'))
        self.assertTrue(any(r['path'].endswith('Concept/Parts/repairs/Eyes-a2.json') for r in records))
        questions = []
        with patch.object(run.Production, 'panel_decision',
                          lambda self, piece, stage, question, *a, **k: (questions.append(question) or
                                                                         (False, {}, ['x'], None, None))):
            self.prod().decide(attempts=1, panel=True, lane='Eyes')
        self.assertIn('before_reopen', questions[0])
        self.assertIn('Eyes-a2.json', questions[0])
        facts = json.loads(questions[0].split('not coordinator text):\n', 1)[1].split('\n\n', 1)[0])
        self.assertEqual(facts['grants_and_reopens'][-1]['by'], 'panel')
        self.assertEqual(facts['state']['attempts_used'], 1)

    def test_refuses_unverified_words_and_not_done_stage(self):
        self.continued_source()
        with self.assertRaises(run.Blocked):
            self.prod().reopen('Eyes', 'source', 'words the owner never said')
        with self.assertRaises(run.Blocked):
            self.prod().reopen('Eyes', 'fit', OWNER[1])                        # fit not done yet
        with self.assertRaises(run.Invalid):
            self.prod().reopen('Eyes', 'paint-nope', OWNER[1])


if __name__ == '__main__':
    unittest.main()
