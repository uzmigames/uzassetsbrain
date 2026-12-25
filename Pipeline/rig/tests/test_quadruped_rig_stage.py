import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from Pipeline.rig import quadruped_rig_stage as stage


class QuadrupedStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.low = self.root / 'low.blend'
        self.low.write_bytes(b'source')
        self.out = self.root / 'attempt'
        self.poses, self.limits = stage.contract()
        self.build = {'bone_count': 1, 'vertices': 10, 'max_influences': 1,
                      'bones': {'root': {}}, 'unweighted_vertices': 0}
        self.rom = {pose: {**{key: 0 for key in self.limits}, 'stretch_p99': 0,
                          'joint_contacts': 0, 'technical_status': 'pass'} for pose in self.poses}
        self.rom['technical_status'] = 'pass'
        self.calls = []
        self.skip = None
        self.addCleanup(patch.stopall)
        patch.object(stage.common, 'BLENDER', self.low).start()
        patch.object(stage.common, 'blender', side_effect=self.fake_blender).start()

    def write_json(self, path, value):
        path.write_text(json.dumps(value), encoding='utf8')

    def fake_blender(self, blend, script, args, log, timeout_min):
        self.calls.append((script, args, timeout_min))
        output = Path(args[-1])
        if script == stage.BUILD:
            if self.skip != 'rig':
                (output / 'rig.blend').write_bytes(b'rig')
            self.write_json(output / 'rig-report.json', self.build)
        else:
            self.write_json(output / 'rom-report.json', self.rom)
            review = output / 'review'
            review.mkdir()
            self.write_json(review / 'rom-bones.json', {})
            for pose in self.poses:
                for view in stage.VIEWS:
                    if self.skip != 'image':
                        Image.new('RGB', (2, 2)).save(review / f'rom-{pose}-{view}.png')
            for view in stage.VIEWS:
                Image.new('RGB', (2, 2)).save(review / f'weights-{view}.png')
        return 1.0

    def run_stage(self):
        return stage.run(self.low, self.out, 'Horse', 10)

    def report(self):
        return json.loads((self.out / 'rig/report.json').read_text())

    def test_success_preserves_source_and_metrics(self):
        self.assertEqual(self.run_stage(), 0)
        self.assertEqual([call[0] for call in self.calls], [stage.BUILD, stage.ROM])
        self.assertEqual(self.low.read_bytes(), b'source')
        self.assertEqual(self.report()['rom'], self.rom)
        self.assertEqual(self.report()['visual_acceptance'], 'pending')

    def test_upstream_failure_keeps_metrics(self):
        pose = next(iter(self.poses))
        self.rom[pose]['hair_bone_contacts'] = 1
        self.rom[pose]['technical_status'] = 'fail'
        self.rom['technical_status'] = 'fail'
        original = copy.deepcopy(self.rom)
        self.assertEqual(self.run_stage(), 1)
        self.assertEqual(self.report()['rom'], original)
        self.assertEqual(self.report()['failed_poses'], [pose])
        self.assertEqual(json.loads((self.out / 'rom/rom-report.json').read_text()), original)

    def test_unweighted_stops_before_rom(self):
        self.build['unweighted_vertices'] = 1
        self.assertEqual(self.run_stage(), 1)
        self.assertEqual(len(self.calls), 1)

    def test_missing_rig_stops_before_rom(self):
        self.skip = 'rig'
        self.assertEqual(self.run_stage(), 1)
        self.assertEqual(len(self.calls), 1)

    def test_missing_review_fails(self):
        self.skip = 'image'
        self.assertEqual(self.run_stage(), 1)

    def test_invalid_metrics_fail(self):
        for value in (None, True, -1, float('nan'), float('inf')):
            with self.subTest(value=value):
                data = copy.deepcopy(self.rom)
                data[next(iter(self.poses))]['hair_bone_contacts'] = value
                with self.assertRaises(stage.common.Failed):
                    stage.validate_rom(data, self.poses, self.limits)

    def test_nonfinite_json_produces_failure_report(self):
        self.rom[next(iter(self.poses))]['stretch_p99'] = float('nan')
        self.assertEqual(self.run_stage(), 1)
        self.assertIn('Nonfinite', self.report()['errors'][0])

    def test_missing_pose_and_false_pass_rejected(self):
        pose = next(iter(self.poses))
        del self.rom[pose]
        with self.assertRaises(stage.common.Failed):
            stage.validate_rom(self.rom, self.poses, self.limits)
        self.rom[pose] = {**{key: 0 for key in self.limits}, 'stretch_p99': 0,
                          'joint_contacts': 0, 'technical_status': 'fail'}
        with self.assertRaises(stage.common.Failed):
            stage.validate_rom(self.rom, self.poses, self.limits)

    def test_bad_paths_and_arguments_never_launch(self):
        cases = [(self.low, self.root, 'Horse', 10),
                 (self.root / 'missing.blend', self.out, 'Horse', 10),
                 (self.low, self.out, '../Horse', 10),
                 (self.low, self.out, 'Horse', 0),
                 (self.low, self.out, 'Horse', 181),
                 (self.low, self.out, 'Horse', float('nan'))]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                stage.run(*args)
        self.assertEqual(self.calls, [])

    def test_stale_output_rejected(self):
        (self.out / 'rig').mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.run_stage()
        self.assertEqual(self.calls, [])

    def test_shared_timeout_decreases(self):
        with patch.object(stage.time, 'monotonic', side_effect=[0, 1, 61, 62, 63]):
            self.assertEqual(self.run_stage(), 0)
        self.assertAlmostEqual(self.calls[0][2], 599 / 60)
        self.assertAlmostEqual(self.calls[1][2], 539 / 60)

    def test_expired_budget_prevents_rom(self):
        with patch.object(stage.time, 'monotonic', side_effect=[0, 1, 601, 602]):
            self.assertEqual(self.run_stage(), 1)
        self.assertEqual(len(self.calls), 1)

    def test_process_failure_propagates(self):
        with patch.object(stage.common, 'blender', side_effect=stage.common.Failed('timeout')):
            self.assertEqual(self.run_stage(), 1)
        self.assertEqual(self.report()['errors'], ['timeout'])


if __name__ == '__main__':
    unittest.main()
