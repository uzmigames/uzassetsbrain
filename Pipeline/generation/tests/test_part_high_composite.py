import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import sys
import shutil
import tempfile
from types import SimpleNamespace
import unittest
import uuid
from unittest.mock import patch

REPO = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(REPO))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


GENERATION = Path(__file__).resolve().parents[1]
composite = load('Pipeline.generation.part_high_composite', GENERATION / 'part_high_composite.py')
stage = load('Pipeline.generation.part_high_stage', GENERATION / 'part_high_stage.py')
stage.ROOT = REPO


class CompositeTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get('COMPOSITE_TEST_TMP'):
            self.root = Path(os.environ['COMPOSITE_TEST_TMP']) / ('test-' + uuid.uuid4().hex)
            self.root.mkdir()
            self.addCleanup(shutil.rmtree, self.root)
        else:                                      # inside the repository: the stage reports inputs relative to it
            (REPO / '_tmp').mkdir(exist_ok=True)
            self.temp = tempfile.TemporaryDirectory(dir=REPO / '_tmp')
            self.addCleanup(self.temp.cleanup)
            self.root = Path(self.temp.name).resolve()
        self.image = self.root / 'ref.png'
        self.image.write_bytes(b'fake reference')
        self.item = {'method': 'composite', 'components': [
            {'method': 'meshy', 'name': name, 'images': [str(self.image)],
             'views': ['front'], 'height_m': .4} for name in ('Head_Skin', 'Head_Hair')]}
        self.refs = patch.object(stage.meshy_session, 'workspace_path', side_effect=Path)
        self.refs.start()
        self.addCleanup(self.refs.stop)
        self.out = self.root / 'attempt'
        self.st = {'deadline': (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
        self.args = SimpleNamespace(submit_only=False, generate=True, finish=False)
        self.calls = []
        self.fake_stage = SimpleNamespace(check_item=stage.check_item, run_source=self.build,
            meshy_session=SimpleNamespace(read_dotenv_key=lambda key: 'test-only'),
            BLENDER='unused', run_bounded=self.compose, task_name=lambda p, piece: piece)

    def build(self, args, child, piece, production, st, item, refs, **kwargs):
        self.calls.append(item['name'])
        if args.submit_only:
            return
        (child / 'high').mkdir(exist_ok=True)
        (child / 'review').mkdir(exist_ok=True)
        (child / 'meshy').mkdir(exist_ok=True)
        blend, glb = child / 'high/source.blend', child / 'meshy/source.glb'
        blend.write_bytes(b'fixture-blend')
        glb.write_bytes(b'fixture-glb')
        board = child / 'review/source-board-front.png'
        board.write_bytes(b'fixture-board')
        imported = {'status': 'pass', 'blend': str(blend), 'glb': str(glb), 'components': [{'name': 'mesh'}]}
        (child / 'high/import-report.json').write_text(json.dumps(imported))
        (child / 'high/report.json').write_text(json.dumps({'status': 'pass', 'boards': [str(board)]}))

    def compose(self, cmd, env, log, timeout):
        out = Path(cmd[cmd.index('--out') + 1])
        records = json.loads((out / 'composite-sources.json').read_text())['components']
        (out / 'high').mkdir(exist_ok=True)
        blend = out / 'high/composite.blend'
        blend.write_bytes(b'fixture-composite')
        (out / 'high/import-report.json').write_text(json.dumps({
            'status': 'pass', 'blend': str(blend), 'component_sources': records}))
        return 0, .01, False

    def run_composite(self):
        _, images = stage.check_item(self.item)
        return composite.generate(self.fake_stage, self.args, self.out, 'Piece', None,
                                  self.st, self.item, images, None)

    def test_schema_has_no_parent_images_and_rejects_invalid_components(self):
        self.assertEqual(len(stage.check_item(self.item)[1]), 2)
        for replacement in ({'name': '../escape'}, {'name': 'head_skin'}, {'method': 'composite'},
                            {'height_m': float('nan')}, {'height_m': 0}, {'height_m': True},
                            {'views': ['left']}, {'mirror_pair': True, 'method': 'authored_glb'}):
            candidate = copy.deepcopy(self.item)
            candidate['components'][1].update(replacement)
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                stage.check_item(candidate)

    def test_generated_component_may_be_a_mirror_pair(self):
        candidate = copy.deepcopy(self.item)
        candidate['components'][1]['mirror_pair'] = True
        self.assertEqual(len(stage.check_item(candidate)[1]), 2)

    def test_composite_repair_preserves_registered_plan(self):
        plan = self.root / 'plan.json'
        plan.write_text(json.dumps({'pieces': {'Piece': {'method': 'invalid'}}}))
        original = plan.read_bytes()
        (self.root / 'repairs').mkdir()
        (self.root / 'repairs/Piece-a2.json').write_text(json.dumps({
            'failed_check': 'fused hair', 'change': 'independent generation', 'entry': self.item}))
        item, images, record, supplement = stage.source_input(plan, 'Piece', 2)
        self.assertEqual(item['method'], 'composite')
        self.assertEqual(len(images), 2)
        self.assertEqual(record['failed_check'], 'fused hair')
        self.assertIsNone(supplement)
        self.assertEqual(plan.read_bytes(), original)

    def test_retry_preserves_completed_components_and_evidence(self):
        self.run_composite()
        self.run_composite()
        self.assertEqual(self.calls, ['Head_Skin', 'Head_Hair'])
        report = json.loads((self.out / 'high/report.json').read_text())
        self.assertEqual(len(report['boards']), 2)
        self.assertEqual(report['artistic_status'], 'pending')
        self.assertEqual(report['fit_status'], 'pending')

    def test_partial_failure_resumes_only_unfinished_component(self):
        original = self.fake_stage.run_source
        def fail_second(*args, **kwargs):
            if args[5]['name'] == 'Head_Hair':
                raise RuntimeError('interrupted download')
            return original(*args, **kwargs)
        self.fake_stage.run_source = fail_second
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            self.run_composite()
        self.fake_stage.run_source = original
        self.run_composite()
        self.assertEqual(self.calls, ['Head_Skin', 'Head_Hair'])

    def test_changed_references_fail_before_any_more_submits(self):
        self.run_composite()
        self.image.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Pinned'):
            self.run_composite()
        self.assertEqual(len(self.calls), 2)

    def test_changed_source_and_board_fail_instead_of_overwriting(self):
        self.run_composite()
        path = self.out / 'components/Head_Skin/high/source.blend'
        path.write_bytes(b'changed source')
        with self.assertRaisesRegex(ValueError, 'Pinned'):
            self.run_composite()
        self.assertEqual(path.read_bytes(), b'changed source')

    def reuse_item(self, **change):
        previous = self.out / 'high/report.json'
        reuse = {'method': 'reuse', 'name': 'Head_Skin', 'report': str(previous),
                 'report_sha256': composite.sha(previous)}
        reuse.update(change)
        return {'method': 'composite', 'components': [reuse, copy.deepcopy(self.item['components'][1])]}

    def test_reuse_keeps_the_registered_skin_and_generates_only_the_hair(self):
        self.run_composite()
        previous = json.loads((self.out / 'high/report.json').read_text())['component_sources'][0]
        item = self.reuse_item()
        self.out = self.root / 'attempt3'
        self.calls.clear()
        _, images = stage.check_item(item)
        composite.generate(self.fake_stage, self.args, self.out, 'Piece', None, self.st, item, images, None)
        self.assertEqual(self.calls, ['Head_Hair'])
        report = json.loads((self.out / 'high/report.json').read_text())
        reused = report['component_sources'][0]
        self.assertEqual({k: reused[k] for k in previous}, previous)
        self.assertIn('reused_from', reused)
        self.assertEqual(report['artistic_status'], 'pending')

    def test_reuse_refuses_a_changed_report_or_component_file(self):
        self.run_composite()
        with self.assertRaisesRegex(ValueError, 'report missing or changed'):
            stage.check_item(self.reuse_item(report_sha256='0' * 64))
        (self.out / 'components/Head_Skin/high/source.blend').write_bytes(b'edited skin')
        with self.assertRaisesRegex(ValueError, 'file missing or changed'):
            stage.check_item(self.reuse_item())

    def test_reuse_refuses_an_unknown_component_or_reuse_only(self):
        self.run_composite()
        with self.assertRaisesRegex(ValueError, 'not in the registered composite report'):
            stage.check_item(self.reuse_item(name='Head_Teeth'))
        item = self.reuse_item()
        item['components'][1] = dict(item['components'][0], name='Head_Hair')
        with self.assertRaisesRegex(ValueError, 'at least one component'):
            stage.check_item(item)

    def test_generation_views_send_only_the_chosen_view_and_keep_all_for_review(self):
        views = ['front', 'back', 'side', 'three_quarter']
        refs = []
        for view in views:
            path = self.root / f'{view}.png'
            path.write_bytes(b'\x89PNG\r\n\x1a\n' + view.encode())
            refs.append(str(path.relative_to(REPO)))
        item = {'method': 'meshy', 'images': refs, 'views': views, 'height_m': .3,
                'generation_views': ['three_quarter']}
        with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p, root=REPO: (Path(root) / p).resolve()):
            _, images = stage.check_item(item)
            self.assertEqual(len(images), 4)
            sent = stage.command(item, stage.generation_images(item, images), 'Hair')
            self.assertEqual(sent['image'], refs[3])
            self.assertNotIn('images', sent)
            for bad in ([], ['left'], ['front', 'front'], 'front'):
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'generation_views'):
                    stage.check_item(dict(item, generation_views=bad))

    def test_deadline_blocks_submission(self):
        self.st['deadline'] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        with self.assertRaisesRegex(RuntimeError, 'deadline'):
            self.run_composite()
        self.assertEqual(self.calls, [])

    def test_lock_rejects_concurrent_submit(self):
        self.out.mkdir()
        with composite.exclusive(self.out / 'composite.lock'):
            with self.assertRaises(OSError):
                self.run_composite()
        self.assertEqual(self.calls, [])

    def test_environment_only_key_reused_without_child_environment_leak(self):
        keys = []
        original = self.fake_stage.run_source
        def capture(*args, **kwargs):
            keys.append(kwargs['credential'])
            self.assertNotIn('MESHY_API_KEY', os.environ)
            return original(*args, **kwargs)
        self.fake_stage.run_source = capture
        with patch.dict(os.environ, {'MESHY_API_KEY': 'fixture-secret'}):
            self.run_composite()
        self.assertEqual(keys, ['fixture-secret', 'fixture-secret'])

    def test_real_journals_submit_each_component_once_across_retries(self):
        self.image.write_bytes(b'\x89PNG\r\n\x1a\nfixture')
        self.args.submit_only = True
        self.args.generate = False
        production = SimpleNamespace(creature=self.root / 'Fixture')
        with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p, root=REPO: (Path(root) / p).resolve()), \
                patch.object(stage.meshy_session, 'read_dotenv_key', return_value='test-key'), \
                patch.object(stage.meshy_session.MeshySession, 'api', return_value=({'result': 'fixture-id'}, None)) as api:
            for _ in range(2):
                _, images = stage.check_item(self.item)
                composite.generate(stage, self.args, self.out, 'Piece', production,
                                   self.st, self.item, images, None)
            self.assertEqual(api.call_count, 2)
        for name in ('Head_Skin', 'Head_Hair'):
            journal = json.loads((self.out / 'components' / name / 'meshy/manifest.json').read_text())
            self.assertEqual(list(journal['tasks']), ['Fixture-Piece-' + name])

    def test_uncertain_paid_submit_is_never_repeated(self):
        self.image.write_bytes(b'\x89PNG\r\n\x1a\nfixture')
        self.args.submit_only = True
        self.args.generate = False
        production = SimpleNamespace(creature=self.root / 'Fixture')
        with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p, root=REPO: (Path(root) / p).resolve()), \
                patch.object(stage.meshy_session, 'read_dotenv_key', return_value='test-key'), \
                patch.object(stage.meshy_session.MeshySession, 'api', side_effect=[TimeoutError('uncertain'), ({'result': 'fixture-id'}, None)]) as api:
            _, images = stage.check_item(self.item)
            with self.assertRaises(TimeoutError):
                composite.generate(stage, self.args, self.out, 'Piece', production,
                                   self.st, self.item, images, None)
            for _ in range(2):
                composite.generate(stage, self.args, self.out, 'Piece', production,
                                   self.st, self.item, images, None)
            self.assertEqual(api.call_count, 2)
        journal = json.loads((self.out / 'components/Head_Skin/meshy/manifest.json').read_text())
        self.assertEqual(journal['tasks']['Fixture-Piece-Head_Skin']['status'], 'SUBMISSION_UNKNOWN_DO_NOT_RETRY')

    def test_finish_never_creates_a_paid_task(self):
        self.args.generate = False
        self.args.finish = True
        production = SimpleNamespace(creature=self.root / 'Fixture')
        with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p, root=REPO: (Path(root) / p).resolve()), \
                patch.object(stage.meshy_session, 'read_dotenv_key', return_value='test-key'), \
                patch.object(stage.meshy_session.MeshySession, 'api') as api:
            _, images = stage.check_item(self.item)
            with self.assertRaisesRegex(RuntimeError, 'finish never creates'):
                composite.generate(stage, self.args, self.out, 'Piece', production,
                                   self.st, self.item, images, None)
            api.assert_not_called()


if __name__ == '__main__':
    unittest.main()
