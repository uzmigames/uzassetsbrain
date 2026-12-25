import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixtures

run = fixtures.run


class SlicePaintResumeTests(unittest.TestCase):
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
        self.later = datetime.fromisoformat(self.prod().events[0]['utc']) + timedelta(hours=6)
        run.now = lambda: self.later

    def tearDown(self):
        fixtures.RunCase.tearDown(self)

    def test_explicit_slice_lane_resumes_both_clocks_once(self):
        p = self.prod()
        p.decide(fixtures.OWNER[1], attempts=1, hours=.5, lane='00-Body')
        p = self.prod()
        expected = self.later + timedelta(minutes=30)
        self.assertEqual(p.visible_deadline(), expected)
        self.assertEqual(datetime.fromisoformat(p.state('00-Body', 'paint')['deadline']), expected)
        self.assertEqual(p.events[-1]['data']['owner_resume_visible_deadline'], expected.isoformat())
        self.assertNotIn('no painted slice', str(p.available()))

    def test_legacy_targeted_resume_derived_without_ledger_mutation(self):
        p = self.prod()
        expected = self.later + timedelta(minutes=20)
        p.append('decision', '00-Body', 'paint', by='owner', quote=fixtures.OWNER[1],
                 hours=1/3, attempts=1, visible_deadline=False, owner_resume_deadline=expected.isoformat())
        before = p.path.read_bytes()
        self.assertEqual(self.prod().visible_deadline(), expected)
        self.assertEqual(self.prod().visible_deadline(), expected)
        self.assertEqual(p.path.read_bytes(), before)

    def test_equipment_and_panel_resumes_cannot_extend_slice(self):
        expected = self.prod().visible_deadline()
        for piece, stage, by in [('Eyes', 'paint', 'owner'), ('00-Body', 'rig', 'owner'), ('00-Body', 'paint', 'panel')]:
            p = self.prod()
            p.append('decision', piece, stage, by=by, hours=.5, attempts=1,
                     owner_resume_deadline=(self.later + timedelta(minutes=30)).isoformat())
            self.assertEqual(self.prod().visible_deadline(), expected)


if __name__ == '__main__':
    unittest.main()
