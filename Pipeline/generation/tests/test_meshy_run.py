import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import meshy_run  # noqa: E402


class FakeSession:
    """A Meshy session whose task walks through the given statuses, one per poll."""
    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.state = {'tasks': {'body': {'id': 'abc', 'status': 'PENDING'}}}
        self.polls = 0

    def poll(self):
        self.polls += 1
        if self.statuses:
            self.state['tasks']['body']['status'] = self.statuses.pop(0)


class HeightCase(unittest.TestCase):
    def test_height_comes_from_the_creature_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / 'plan.json'
            plan.write_text(json.dumps({'height_m': 1.76, 'pieces': {}}))
            self.assertEqual(meshy_run.read_height(plan), 1.76)
            for bad in ({'height_m': True}, {'height_m': '1.76'}, {'height_m': 0}):
                plan.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    meshy_run.read_height(plan)
            plan.write_text(json.dumps({'pieces': {}}))
            with self.assertRaises(KeyError):
                meshy_run.read_height(plan)


class RepairCase(unittest.TestCase):
    def test_repair_record_replaces_images_only_from_attempt_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            creature = Path(tmp) / 'Horse'
            repairs = creature / 'Concept/repairs'
            repairs.mkdir(parents=True)
            (creature / 'Concept/new.png').write_bytes(b'png')
            record = {'failed_check': 'hair melted', 'change': 'hair removed', 'images': ['Concept/new.png'], 'views': ['side']}
            (repairs / 'body-a2.json').write_text(json.dumps(record))
            self.assertIsNone(meshy_run.repair_input(repairs, 'body', creature / 'Project/a1'))
            self.assertIsNone(meshy_run.repair_input(None, 'body', creature / 'Project/a2'))
            images, views, kept = meshy_run.repair_input(repairs, 'body', creature / 'Project/a2')
            self.assertEqual((images, views, kept['change']), ([(creature / 'Concept/new.png').resolve()], ['side'], 'hair removed'))
            for bad in ({**record, 'change': ''}, {**record, 'images': ['../outside.png']}):
                (repairs / 'body-a2.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    meshy_run.repair_input(repairs, 'body', creature / 'Project/a2')


class WaitCase(unittest.TestCase):
    def test_waits_until_terminal_status(self):
        session = FakeSession(['IN_PROGRESS', 'IN_PROGRESS', 'SUCCEEDED'])
        slept = []
        record = meshy_run.wait_for(session, 'body', 600, 20, sleep=slept.append, clock=lambda: 0)
        self.assertEqual(record['status'], 'SUCCEEDED')
        self.assertEqual((session.polls, slept), (3, [20, 20, 20]))

    def test_failed_and_canceled_are_terminal(self):
        for status in ('FAILED', 'CANCELED'):
            record = meshy_run.wait_for(FakeSession([status]), 'body', 600, 1, sleep=lambda s: None, clock=lambda: 0)
            self.assertEqual(record['status'], status)

    def test_timeout_raises(self):
        clock = iter([0, 0, 100, 700])
        with self.assertRaises(meshy_run.Failed) as caught:
            meshy_run.wait_for(FakeSession(['IN_PROGRESS'] * 10), 'body', 600, 1, sleep=lambda s: None, clock=lambda: next(clock))
        self.assertIn('not finished after 10 min', str(caught.exception))

    def test_rejected_submission_does_not_wait(self):
        session = FakeSession([])
        session.state['tasks']['body']['status'] = 'SUBMIT_REJECTED'
        with self.assertRaises(meshy_run.Failed):
            meshy_run.wait_for(session, 'body', 600, 1, sleep=lambda s: None)


class MainCase(unittest.TestCase):
    def test_input_rules_and_glb_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'a1'
            self.assertEqual(meshy_run.main(['--out', str(out), '--images', f'{tmp}/missing.png']), 2)
            image = Path(tmp) / 'front.png'
            image.write_bytes(b'png')
            self.assertEqual(meshy_run.main(['--out', str(out), '--images', str(image), '--views', 'front', 'back']), 2)
            self.assertEqual(meshy_run.main(['--out', str(out), '--images', str(image), '--glb', f'{tmp}/none.glb']), 2)
            glb = Path(tmp) / 'model.glb'
            glb.write_bytes(b'glb')
            self.assertEqual(meshy_run.main(['--out', str(out), '--images', str(image), '--glb', str(glb), '--no-import']), 0)
            report = json.loads((out / 'high' / 'report.json').read_text(encoding='utf8'))
            self.assertEqual((report['status'], report['views'], report['meshy']['skipped']), ('pass', ['front'], True))

    def test_the_outline_of_a_mesh(self):
        import numpy as np
        flat = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 2], [0, 0, 2]], float), np.array([[0, 1, 2]])        # half of a sheet that looks to -Y
        front = meshy_run.mesh_mask(*flat, (0, -1, 0))
        self.assertAlmostEqual(front.mean(), .5, 2)
        self.assertTrue(front[512, -9] and not front[512, 9])
        self.assertGreater(meshy_run.silhouette_iou(front, front), .99)
        back = meshy_run.mesh_mask(*flat, (0, 1, 0))                                                       # the other way round
        self.assertTrue(back[512, 9] and not back[512, -9])

    def test_an_import_that_fails_is_a_failed_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'a1'
            image, glb = Path(tmp) / 'front.png', Path(tmp) / 'model.glb'
            image.write_bytes(b'png')
            glb.write_bytes(b'glb')
            self.assertEqual(meshy_run.main(['--out', str(out), '--images', str(image), '--glb', str(glb), '--import-timeout-min', '1']), 1)        # not a GLB
            report = json.loads((out / 'high' / 'report.json').read_text(encoding='utf8'))
            self.assertEqual(report['status'], 'fail')
            self.assertIn('The import failed', report['failures'][0])


if __name__ == '__main__':
    unittest.main()
