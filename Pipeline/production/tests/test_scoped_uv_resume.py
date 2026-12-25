"""An explicit scoped block must survive the unrelated expired painted-slice clock."""
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixtures

run = fixtures.run


class ScopedUVResumeTests(unittest.TestCase):
    write_recipe = fixtures.RunCase.write_recipe
    init = fixtures.RunCase.init
    prod = fixtures.RunCase.prod

    def setUp(self):
        fixtures.RunCase.setUp(self)
        self.recipe['slice_visible_deadline_h'] = 1
        uv = self.recipe['kinds']['body']['stages'][1]
        uv.update(mode='interactive', instructions=['Repair the isolated UV'], tools=[])
        self.recipe['kinds']['body']['stages'].insert(2, {
            'id': 'bake', 'mode': 'interactive', 'time_box_h': 1,
            'instructions': ['Bake'], 'tools': [], 'outputs': {'bake': 'bake.json'}})
        self.write_recipe()
        self.init()
        self.prod().open_next('00-Body')
        self.start = datetime.fromisoformat(self.prod().events[0]['utc']) + timedelta(days=1)
        self.current = self.start + timedelta(minutes=10)
        self.end = self.start + timedelta(hours=1)
        run.now = lambda: self.current

    def tearDown(self):
        fixtures.RunCase.tearDown(self)

    def grant(self, stages=('00-Body/low_uv',)):
        return run.resume_block.register(self.prod(), fixtures.OWNER[1], self.start.isoformat(),
                                         self.end.isoformat(), list(stages), 'scoped-uv', run)

    def test_active_uv_opens_and_submits_but_bake_and_global_clock_stay_blocked(self):
        old_visible = self.prod().visible_deadline()
        self.grant()
        self.assertEqual(self.prod().visible_deadline(), old_visible)
        self.assertIn('OPEN 00-Body/low_uv', self.prod().open_next('00-Body'))
        p = self.prod()
        out = p.attempt_dir('00-Body', 'low_uv', 1)
        (out / 'low').mkdir()
        (out / 'low/l.blend').write_text('fixture low')
        (out / 'low/v.json').write_text(json.dumps({'status': 'pass'}))
        self.assertIn('PASSED', self.prod().submit('00-Body'))
        with self.assertRaises(run.Blocked):
            self.prod().open_next('00-Body')
        piece, stage, state = self.prod().current('00-Body')
        self.assertEqual((piece, stage, state['status']), ('00-Body', 'bake', 'blocked'))
        self.assertEqual(self.prod().visible_deadline(), old_visible)

    def test_expired_block_cannot_bypass_visible_clock(self):
        self.grant()
        self.current = self.end + timedelta(seconds=1)
        self.assertEqual(self.prod().current('00-Body')[2]['status'], 'blocked')
        with self.assertRaises(run.Blocked):
            self.prod().open_next('00-Body')

    def test_other_stage_or_piece_grant_does_not_authorize_uv(self):
        self.grant(('00-Body/bake', 'Eyes/source'))
        self.assertFalse(self.prod().active_scoped_resume('00-Body', 'low_uv', self.prod().state('00-Body', 'low_uv')))
        with self.assertRaises(run.Blocked):
            self.prod().open_next('00-Body')

    def test_newer_expired_panel_stop_caps_an_older_owner_block(self):
        self.grant()
        p = self.prod()
        p.append('panel_resume_block', by='panel', id='newer-stop',
                 started_utc=(self.start + timedelta(minutes=1)).isoformat(),
                 deadline_utc=(self.start + timedelta(minutes=5)).isoformat(),
                 stages=[['00-Body', 'low_uv']], stage_time_box_h={'00-Body/low_uv': 2})
        state = self.prod().state('00-Body', 'low_uv')
        self.assertEqual(state['status'], 'blocked')
        self.assertFalse(self.prod().active_scoped_resume('00-Body', 'low_uv', state))
        with self.assertRaises(run.Blocked):
            self.prod().open_next('00-Body')

    def test_active_panel_scope_has_same_stage_only_behavior(self):
        p = self.prod()
        p.append('panel_resume_block', by='panel', id='panel-uv',
                 started_utc=self.start.isoformat(), deadline_utc=self.end.isoformat(),
                 stages=[['00-Body', 'low_uv']], stage_time_box_h={'00-Body/low_uv': 2})
        self.assertIn('OPEN 00-Body/low_uv', self.prod().open_next('00-Body'))
        self.assertFalse(self.prod().active_scoped_resume('00-Body', 'bake', self.prod().state('00-Body', 'bake')))

    def test_stage_deadline_and_attempt_block_are_not_overridden(self):
        self.grant()
        p = self.prod()
        state = p.state('00-Body', 'low_uv')
        self.assertFalse(p.active_scoped_resume('00-Body', 'low_uv', dict(state, status='blocked', why=['attempts spent'])))
        self.assertFalse(p.active_scoped_resume('00-Body', 'low_uv', dict(state, deadline=self.current.isoformat())))
        self.current = self.start - timedelta(seconds=1)
        self.assertFalse(p.active_scoped_resume('00-Body', 'low_uv', state))

    def test_support_only_selection_uses_same_exact_scope(self):
        self.grant()
        p = self.prod()
        # Exercise this route's selection guard without constructing an unrelated
        # full anatomy/assembly fixture; dependencies and state remain real.
        with patch.object(p, 'delivery_stages', side_effect=p.stages), \
                patch.object(p, 'pre_slice_authorized', return_value=False):
            lanes = p.support_only_lanes()
        self.assertEqual(lanes[0][:2], ('00-Body', 'low_uv'))
        self.assertNotEqual(lanes[0][2]['status'], 'blocked')
        self.current = self.end + timedelta(seconds=1)
        with patch.object(p, 'delivery_stages', side_effect=p.stages), \
                patch.object(p, 'pre_slice_authorized', return_value=False):
            self.assertEqual(p.support_only_lanes()[0][2]['status'], 'blocked')


if __name__ == '__main__':
    unittest.main()
