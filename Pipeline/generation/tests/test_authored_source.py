"""authored_glb sources: a hand-built GLB (solid hair clumps) is hash-pinned, imported without recentring or rescaling,
never reads the Meshy credential, and composes beside an exactly reused skin."""
import copy
import hashlib
import json
import os
import shutil
import subprocess
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
import sys
sys.path.insert(0, str(REPO))
from Pipeline.generation import part_high_stage as stage          # noqa: E402
from Pipeline.generation import part_high_composite as composite  # noqa: E402

BLENDER = Path(stage.BLENDER)
MAKE_GLB = r'''
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
for i, (x, z) in enumerate(((0.0, 1.02), (0.05, 1.10))):
    bpy.ops.mesh.primitive_cone_add(radius1=0.02, depth=0.08, location=(x, 0.0, z))
    ob = bpy.context.object
    ob.name = f'Clump_{i:02d}'
    m = bpy.data.materials.new('Hair')
    ob.data.materials.append(m)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AuthoredSourceCase(unittest.TestCase):
    def setUp(self):
        self.root = REPO / '_tmp' / ('authored-' + uuid.uuid4().hex)
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.glb = self.root / 'hair.glb'
        self.glb.write_bytes(b'glTF fixture bytes')
        self.refs = []
        for view in ('front', 'back', 'side', 'three_quarter'):
            path = self.root / f'{view}.png'
            path.write_bytes(b'\x89PNG\r\n\x1a\n' + view.encode())
            self.refs.append(str(path.relative_to(REPO)))
        self.item = {'method': 'authored_glb', 'name': 'Head_Hair', 'glb': str(self.glb.relative_to(REPO)),
                     'glb_sha256': sha(self.glb), 'images': self.refs,
                     'views': ['front', 'back', 'side', 'three_quarter'], 'height_m': 0.32}

    def test_hash_path_and_type_are_checked_before_any_use(self):
        stage.check_item(self.item)
        for change in ({'glb_sha256': '0' * 64}, {'glb': '../outside.glb'}, {'glb': str(self.root / 'hair.glb')},
                       {'glb': self.refs[0]}, {'mirror_pair': True}, {'glb': ''}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                stage.check_item(dict(self.item, **change))

    def test_composite_with_reuse_and_authored_never_reads_the_meshy_key(self):
        calls = []

        def build(args, child, piece, production, st, item, refs, **kwargs):
            calls.append((item['name'], kwargs.get('credential')))
            for folder in ('high', 'review', 'authored'):
                (child / folder).mkdir(exist_ok=True)
            (child / 'high/source.blend').write_bytes(b'blend ' + item['name'].encode())
            (child / 'authored/source.glb').write_bytes(b'glb')
            boards = []
            for view in item['views']:
                board = child / f'review/source-board-{view}.png'
                board.write_bytes(view.encode())
                boards.append(str(board))
            (child / 'high/import-report.json').write_text(json.dumps({
                'status': 'pass', 'blend': str(child / 'high/source.blend'), 'glb': str(child / 'authored/source.glb'),
                'components': [{'name': 'mesh'}]}))
            (child / 'high/report.json').write_text(json.dumps({'status': 'pass', 'boards': boards}))

        def compose(cmd, env, log, timeout):
            out = Path(cmd[cmd.index('--out') + 1])
            records = json.loads((out / 'composite-sources.json').read_text())['components']
            (out / 'high').mkdir(exist_ok=True)
            (out / 'high/c.blend').write_bytes(b'c')
            (out / 'high/import-report.json').write_text(json.dumps(
                {'status': 'pass', 'blend': str(out / 'high/c.blend'), 'component_sources': records}))
            return 0, .01, False

        fake = SimpleNamespace(check_item=stage.check_item, run_source=build, BLENDER='unused', run_bounded=compose,
                               task_name=lambda p, piece: piece,
                               meshy_session=SimpleNamespace(read_dotenv_key=lambda key: self.fail('key read')))
        st = {'deadline': (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
        args = SimpleNamespace(submit_only=False, generate=True, finish=False)
        first = {'method': 'composite', 'components': [
            dict(copy.deepcopy(self.item), name='Head_Skin'), copy.deepcopy(self.item)]}
        _, images = stage.check_item(first)
        composite.generate(fake, args, self.root / 'a2', 'Piece', None, st, first, images, None)
        previous = self.root / 'a2/high/report.json'
        second = {'method': 'composite', 'components': [
            {'method': 'reuse', 'name': 'Head_Skin', 'report': str(previous), 'report_sha256': sha(previous)},
            copy.deepcopy(self.item)]}
        calls.clear()
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('MESHY_API_KEY', None)
            _, images = stage.check_item(second)
            composite.generate(fake, args, self.root / 'a3', 'Piece', None, st, second, images, None)
        self.assertEqual(calls, [('Head_Hair', None)])
        report = json.loads((self.root / 'a3/high/report.json').read_text())
        self.assertEqual(report['component_sources'][0]['sha256'], sha(self.root / 'a2/components/Head_Skin/high/source.blend'))
        self.assertEqual(len(report['boards']), 8)

    def test_bad_close_views_are_refused(self):
        good = {'name': 'foot', 'azimuth': 0, 'elevation': 0, 'width_m': .3, 'at': [0, 0, 0]}
        self.assertEqual(stage.detail_views({}), [])
        self.assertEqual(stage.detail_views({'details': [good]}), [good])
        for bad in ([dict(good, name='../x')], [dict(good, width_m=0)], [dict(good, at=[0, 0])], [good, good],
                    [dict(good, azimuth=float('nan'))], [dict(good, name=str(i)) for i in range(11)], 'foot',
                    [{'name': 'foot'}]):
            with self.assertRaises(ValueError):
                stage.detail_views({'details': bad})

    def test_counts_on_a_copy_are_optional_and_checked(self):
        self.assertEqual(stage.count_triangles({}), 0)
        self.assertEqual(stage.check_item(dict(self.item, count_triangles=300000))[0]['count_triangles'], 300000)
        for bad in (True, 5000, -1, 3e5, '300000'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                stage.check_item(dict(self.item, count_triangles=bad))

    @unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
    def test_real_import_keeps_world_positions_and_writes_the_boards(self):
        from PIL import Image
        script = self.root / 'make_glb.py'
        script.write_text(MAKE_GLB)
        subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python', str(script), '--', str(self.glb)],
                       capture_output=True, timeout=300, check=True)
        for ref in self.refs:
            Image.new('RGB', (64, 64), (200, 40, 30)).save(REPO / ref)
        item = dict(self.item, glb_sha256=sha(self.glb), details=[
            {'name': 'clump-side', 'azimuth': 90, 'elevation': 10, 'width_m': .2, 'at': [0, 0, 1.06]}])
        out = self.root / 'attempt'
        out.mkdir()
        st = {'deadline': (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()}
        args = SimpleNamespace(submit_only=False, generate=True, finish=False)
        production = SimpleNamespace(creature=Path('Fixture'))
        _, images = stage.check_item(item)
        with patch.object(stage.meshy_session, 'read_dotenv_key', side_effect=AssertionError('key read')):
            stage.run_source(args, out, 'Hair', production, st, item, images)
        report = json.loads((out / 'high/report.json').read_text())
        imported = report['high']
        self.assertEqual(report['status'], 'pass')
        self.assertTrue(imported['normalisation']['preserved_transform'])
        self.assertEqual(imported['normalisation']['uniform_scale'], 1.0)
        self.assertEqual(sorted(c['name'] for c in imported['components']), ['Clump_00', 'Clump_01'])
        self.assertAlmostEqual(imported['bbox_m']['min'][2], 0.98, places=4)
        self.assertAlmostEqual(imported['bbox_m']['max'][2], 1.14, places=4)
        self.assertEqual(len(report['boards']), 5)
        self.assertTrue(report['boards'][-1].endswith('source-board-details.png'))
        self.assertEqual([d['name'] for d in imported['detail_renders']], ['clump-side'])
        self.assertEqual(report['authored']['sha256'], sha(self.glb))
        self.assertEqual(sha(out / 'authored/source.glb'), sha(self.glb))
        self.assertFalse((out / 'meshy').exists())


if __name__ == '__main__':
    unittest.main()
