"""The lean review of the factory recipes: two reviews, one round, only real breaks fail."""
import json
import os
import unittest
from unittest.mock import patch

import test_run as fixture
from test_run import OWNER, image, run

FAIL = json.dumps({'pass': False, 'differences': ['tusks became needles: make them thick'], 'notes': ['plate edge thin']})
PASS = json.dumps({'pass': True, 'differences': [], 'notes': ['stance a little low']})


class LeanReviewCase(unittest.TestCase):
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    prod = fixture.RunCase.prod

    def setUp(self):
        fixture.RunCase.setUp(self)
        heavy = {'images': ['ref:canonical', 'output:board'], 'reviewers': 'default', 'checklist': ['every plate matches'] * 9}
        stage = lambda name, **more: dict({'id': name, 'mode': 'interactive', 'time_box_h': 4, 'instructions': ['work in {out}'],
                                           'outputs': {'board': 'review/board-*.png'}}, **more)
        self.recipe.update(archetype='test', reviews='lean', owner_checkpoint_after='engine_check', required_pieces={}, lanes={},
                           kinds={'body': {'stages': [stage('source', review=heavy), stage('bake'), stage('paint'),
                                                      stage('engine_check', review=heavy), stage('final')]}})
        self.write_recipe()
        self.init(pieces=('00-Body:body:G_Body',))

    def attempt(self):
        self.prod().open_next('00-Body')
        p = self.prod()
        piece, stage, st = p.current('00-Body')
        image(p.attempt_dir(piece, stage, st['attempt']) / 'review' / 'board-1.png', (st['attempt'] * 9, 9, 9))
        return self.prod().submit('00-Body')

    def review(self, answer):
        with patch.dict(os.environ, REVIEW_VERDICT=answer, STAGE_RAW_VERDICT='1'):
            return self.prod().review('00-Body')

    def status(self, stage):
        return self.prod().state('00-Body', stage)['status']

    def test_only_the_high_and_the_paint_are_reviewed_and_the_producer_closes_the_engine(self):
        for stage, reviewed in (('source', True), ('bake', False), ('paint', True), ('engine_check', False)):
            self.assertEqual('run.py review' in self.attempt(), reviewed, stage)
            if reviewed:
                self.assertIn('NOTES', self.review(PASS))
            self.assertEqual(self.status(stage), 'done', stage)
        self.assertIn('not an owner approval', self.prod().accept())
        self.assertEqual(self.prod().events[-1]['data']['by'], 'producer')
        self.assertEqual(self.prod().current('00-Body')[1], 'final')

    def test_one_reviewer_gets_the_two_reasons_and_not_the_list_of_the_recipe(self):
        self.attempt()
        self.review(PASS)
        started = next(e['data'] for e in self.prod().events if e['action'] == 'review_started')
        text = (run.ROOT / started['dir'] / 'prompt.md').read_text(encoding='utf8')
        self.assertEqual(len(started['reviewers']), 1)
        self.assertNotIn('every plate matches', text)
        self.assertNotIn('In doubt, fail', text)
        self.assertIn('In doubt, it is a note', text)

    def test_the_repair_closes_the_stage_without_a_second_review(self):
        self.attempt()
        answer = self.review(FAIL)
        self.assertIn('tusks became needles', answer)
        self.assertIn('REPAIR ONLY THESE', answer)
        self.assertEqual(self.status('source'), 'failed')
        self.assertNotIn('run.py review', self.attempt())
        self.assertEqual(self.status('source'), 'done')
        self.assertEqual(self.prod().current('00-Body')[1], 'bake')

    def test_a_review_that_fails_on_the_last_attempt_still_leaves_its_repair(self):
        self.recipe['kinds']['body']['stages'][0]['attempts'] = 1
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.attempt()
        self.review(FAIL)
        self.assertEqual(self.status('source'), 'failed')      # not blocked: no vote and no owner needed
        self.attempt()
        self.assertEqual(self.status('source'), 'done')

    def test_an_unreadable_answer_is_no_verdict_and_spends_nothing(self):
        self.attempt()
        for answer in ('I looked at it and it is fine.', '{"pass": false, "differences": []}',
                       '{"pass": true, "differences": ["a hole"]}'):
            self.assertIn('REVIEW NOT COMPLETED', self.review(answer))
            self.assertEqual(self.status('source'), 'awaiting_review')
        self.assertIn('REVIEW PASSED', self.review('Here it is:\n```json\n' + PASS + '\n```'))

    def test_more_than_three_blocking_points_become_notes(self):
        verdict = run.lean_review.parse(json.dumps({'pass': False, 'differences': list('abcde'), 'notes': ['n']}))
        self.assertEqual((verdict['differences'], verdict['notes']), (list('abc'), ['n', 'd', 'e']))

    def test_other_recipes_keep_their_own_review_and_need_words_to_be_accepted(self):
        own = {'images': ['output:board'], 'reviewers': 'default', 'checklist': ['x']}
        self.assertIs(run.lean_review.spec({'archetype': 'humanoid'}, {'id': 'high', 'review': own}, [], {}), own)


if __name__ == '__main__':
    unittest.main()
