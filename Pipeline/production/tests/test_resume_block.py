import contextlib
import io
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixtures

run = fixtures.run


class ResumeBlockTests(unittest.TestCase):
    write_recipe = fixtures.RunCase.write_recipe
    init = fixtures.RunCase.init
    prod = fixtures.RunCase.prod
    to_paint = fixtures.RunCase.to_paint

    def setUp(self):
        scratch = run.ROOT / '_tmp'
        scratch.mkdir(exist_ok=True)
        original = tempfile.TemporaryDirectory
        with patch.object(tempfile, 'TemporaryDirectory', side_effect=lambda: original(dir=scratch)):
            fixtures.RunCase.setUp(self)
        self.recipe['slice_visible_deadline_h'] = 1
        self.write_recipe()
        self.to_paint()
        self.start = datetime.fromisoformat(self.prod().events[0]['utc']) + timedelta(days=1)
        self.current = self.start + timedelta(minutes=10)
        self.end = self.start + timedelta(hours=3)
        run.now = lambda: self.current

    def tearDown(self):
        fixtures.RunCase.tearDown(self)

    def register(self, stages=('00-Body/low_uv', '00-Body/paint', 'Eyes/source'), **kwargs):
        args = dict(quote=fixtures.OWNER[1], started=self.start.isoformat(), deadline=self.end.isoformat(),
                    stages=list(stages), block_id='fixture-block')
        args.update(kwargs)
        return run.resume_block.register(self.prod(), api=run, **args)

    def test_one_event_preserves_history_and_only_selected_budgets(self):
        p = self.prod()
        old = p.events[:]
        before = {target: p.state(*target) for target in [('00-Body', 'low_uv'), ('00-Body', 'paint'), ('00-Body', 'high')]}
        self.register()
        p = self.prod()
        self.assertEqual(p.events[:-1], old)
        self.assertEqual(p.events[-1]['action'], 'owner_resume_block')
        for target in [('00-Body', 'low_uv'), ('00-Body', 'paint')]:
            state = p.state(*target)
            self.assertEqual(state['attempts_used'], before[target]['attempts_used'])
            self.assertEqual(state['attempts_max'], before[target]['attempts_max'] + 1)
        self.assertEqual(p.state('00-Body', 'high'), before[('00-Body', 'high')])
        self.assertEqual(p.state('00-Body', 'low_uv')['status'], 'done')
        self.assertNotEqual(p.state('00-Body', 'paint')['status'], 'done')
        self.assertEqual(p.visible_deadline(), self.end)
        self.assertEqual(datetime.fromisoformat(p.state('00-Body', 'low_uv')['deadline']), self.start + timedelta(hours=2))
        self.assertEqual(datetime.fromisoformat(p.state('Eyes', 'source')['deadline']), self.start + timedelta(hours=1))

    def test_repeated_quote_id_and_legacy_grant_rejected(self):
        self.register()
        before = self.prod().path.read_bytes()
        for kwargs in [dict(block_id='another-id'), dict(quote=fixtures.OWNER[2])]:
            with self.assertRaises(run.Blocked):
                self.register(**kwargs)
        with self.assertRaises(run.Blocked):
            self.prod().decide(fixtures.OWNER[1], attempts=1, lane='00-Body')
        self.assertEqual(before, self.prod().path.read_bytes())

    def test_quote_spent_by_legacy_decision_cannot_fund_block(self):
        self.prod().decide(fixtures.OWNER[1], attempts=1, hours=.5, lane='00-Body')
        with self.assertRaises(run.Blocked):
            self.register()

    def test_invalid_requests_leave_ledger_unchanged(self):
        before = self.prod().path.read_bytes()
        cases = [dict(quote='invented approval'), dict(stages=[]), dict(stages=['00-Body/not-a-stage']),
                 dict(stages=['00-Body/paint', '00-Body/paint']), dict(deadline=(self.start + timedelta(hours=4)).isoformat()),
                 dict(started=(self.current + timedelta(seconds=1)).isoformat()),
                 dict(deadline=self.current.isoformat()), dict(started=self.start.replace(tzinfo=None).isoformat()),
                 dict(block_id='../escape')]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises((run.Invalid, run.Blocked, ValueError)):
                self.register(**kwargs)
        self.assertEqual(before, self.prod().path.read_bytes())

    def test_grant_survives_invalidation_without_acceptance_or_budget_reset(self):
        self.register()
        before = self.prod().state('00-Body', 'low_uv')
        self.prod().append('invalidated', '00-Body', 'low_uv', reason=['fixture recipe change'])
        state = self.prod().state('00-Body', 'low_uv')
        self.assertEqual(state['status'], 'pending')
        for field in ('attempts_used', 'attempts_max', 'deadline', 'started'):
            self.assertEqual(state[field], before[field])
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'paint')
        self.current = self.end + timedelta(seconds=1)
        self.assertEqual(self.prod().state('00-Body', 'low_uv')['status'], 'blocked')

    def test_recipe_changes_cannot_extend_granted_stage_box(self):
        self.register()
        p = self.prod()
        stage = p.recipe['kinds']['body']['stages'][1]
        stage['time_box_h'] = 5
        self.assertEqual(datetime.fromisoformat(p.state('00-Body', 'low_uv')['deadline']), self.start + timedelta(hours=2))
        stage['time_box_h'] = .5
        self.assertEqual(datetime.fromisoformat(p.state('00-Body', 'low_uv')['deadline']), self.start + timedelta(minutes=30))

    def test_equipment_grant_does_not_extend_slice_and_dependency_stays(self):
        old = self.prod().visible_deadline()
        self.register(stages=['Eyes/source'])
        self.assertEqual(self.prod().visible_deadline(), old)
        with self.assertRaises(run.Blocked):
            self.prod().open_next('Eyes')

    def test_cli_and_quote_only_adoption_do_not_spend_grant_twice(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = run.main(['resume-block', str(self.creature), '--quote', fixtures.OWNER[1],
                             '--started', self.start.isoformat(), '--deadline', self.end.isoformat(),
                             '--stage', '00-Body/paint'])
        self.assertEqual(code, 0, output.getvalue())
        self.prod().decide(fixtures.OWNER[1], adopt_recipe=True, lane='00-Body')
        self.assertEqual(sum(e['action'] == 'owner_resume_block' for e in self.prod().events), 1)
        self.assertEqual(self.prod().state('00-Body', 'paint')['attempts_max'], 3)


if __name__ == '__main__':
    unittest.main()
