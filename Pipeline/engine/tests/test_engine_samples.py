"""What the engine check samples out of scene documents. Run: python -m unittest Pipeline.engine.tests.test_engine_samples"""
import json
import math
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'Pipeline/rig/tests')]
from Pipeline.engine import clip_contract, engine_check, engine_samples as samples, rom_contract  # noqa: E402
import body_clips  # noqa: E402
import fbx  # noqa: E402
import test_body_clips as made  # noqa: E402
import uzsource  # noqa: E402

needs_toolbox = unittest.skipUnless(any(p.is_file() for p in fbx.places()), 'UzToolbox is not built')


def imported(bones):
    out = {}
    for n, b in bones.items():
        m = rom_contract.mapped(b['rest_world_m'])
        out[n] = {'parent': b['parent'], 'translation_cm': [m[i][3] for i in range(3)], 'rotation_xyzw': rom_contract.quaternion(m), 'scale': [1, 1, 1]}
    return out


class Samples(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/blender-free-engine' / f'test-{self._testMethodName}'
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)
        held = mock.patch.object(samples, 'stable', lambda path: None)     # the tests lie in _tmp
        held.start()
        self.addCleanup(held.stop)
        self.scene = made.rig()
        self.scene.update(materials=[{'name': 'Body', 'two_sided': False}])
        self.scene['meshes'][0].update(materials=[0], face_materials=np.zeros(12, np.int32), uv=[{'name': 'UVMap', 'values': np.tile(np.array([[0, 0], [1, 0], [0, 1]], np.float32), (12, 1))}])
        self.rig = self.out / 'rig.uzsource'
        self.write()

    def write(self):
        uzsource.write(self.rig, self.scene)

    def report(self, **change):
        rest, bones = self.scene['rest'], self.scene['bones']
        turns = {p: {'chest': ['X', 5 * i], 'tail': [[0, 1, 1], 3 * i]} if i else {} for i, p in enumerate(rom_contract.POSE_SETS['heavy_biped'])}
        told = {'bones': {b['name']: {'head': m[:3, 3].tolist()} for b, m in zip(bones, rest)}, 'rom_turns': turns, **change}
        (self.out / 'rig-report.json').write_text(json.dumps(told))
        return told

    def rom(self, pose_set='heavy_biped'):
        out = self.out / 'rom.json'
        out.unlink(missing_ok=True)
        samples.rom(self.rig, out, pose_set)
        return json.loads(out.read_text(encoding='utf8'))

    def test_poses_reach_the_contract_with_the_turns_of_the_report(self):
        self.report()
        got = self.rom()
        self.assertEqual((got['pose_set'], got['rest_restored'], got['rig_sha256']), ('heavy_biped', True, samples.sha(self.rig)))
        self.assertEqual(len(rom_contract.targets(got, imported(got['bones']))), 11)
        rest, posed = (np.array(m)[:3, :3] for m in (got['bones']['chest']['rest_world_m'], got['poses']['strike']['world_m']['chest']))
        angle = math.radians(-10)                                             # X turns a hanging bone forward
        np.testing.assert_allclose(posed @ rest.T, [[1, 0, 0], [0, math.cos(angle), -math.sin(angle)], [0, math.sin(angle), math.cos(angle)]], atol=1e-9)
        np.testing.assert_allclose(got['poses']['rest']['bbox_m']['max'], made.CO.max(0), atol=1e-12)

    def test_a_report_of_another_skeleton_or_pose_set_is_refused(self):
        told = self.report()
        far = {**told['bones'], 'chest': {'head': [0, 0, .5]}}
        for change in ({'bones': far}, {'bones': {k: v for k, v in told['bones'].items() if k != 'chest'}}, {'rom_turns': {}}, {'rom_turns': {'rest': {}}}):
            self.report(**change)
            with self.subTest(list(change)), self.assertRaises(samples.Refused):
                self.rom()
        self.report(rom_turns={**told['rom_turns'], 'raise': {'nobody': ['X', 5]}})
        with self.assertRaises(samples.body_rom.Refused):
            self.rom()
        for other in ('humanoid', 'quadruped'):
            with self.subTest(other), self.assertRaises(samples.Refused):
                self.rom(other)

    def clips(self):
        records = [{'name': 'nod', 'fps': 30, 'frames': 8, 'loop': True, 'markers': []}, {'name': 'walk', 'fps': 30, 'frames': 9, 'loop': True, 'markers': []}]
        (self.out / 'made.json').write_text(json.dumps({'clips': records}))
        arrays = {}
        for r in records:
            turn = np.tile([1., 0, 0, 0], (r['frames'] + 1, 5, 1))
            for f in range(r['frames'] + 1):
                turn[f, 2], turn[f, 1] = made.spin((1, 0, 0), 9 * f), made.spin((0, 0, 1), 4 * f)
            arrays |= {f"{r['name']}__turn": turn, f"{r['name']}__move": np.linspace(0, .2, r['frames'] + 1)[:, None] * [0, 1, 0]}
        np.savez(self.out / 'made.npz', **arrays)
        body_clips.apply(self.rig, self.out / 'anim', self.out / 'made.json', self.out / 'made.npz', 'Body')
        document = self.out / 'anim/animations.uzsource'
        return {'clips': records, 'blend': 'x.blend', 'blend_sha256': 'b', 'rig_sha256': 'r', 'document': str(document), 'document_sha256': samples.sha(document)}

    def sampled(self, record):
        (self.out / 'set.json').write_text(json.dumps(record))
        (self.out / 'clips.json').unlink(missing_ok=True)
        samples.clips(self.out / 'set.json', self.out / 'clips.json')
        return json.loads((self.out / 'clips.json').read_text(encoding='utf8'))

    @needs_toolbox
    def test_clips_are_sampled_where_the_written_document_has_the_bones(self):
        record = self.clips()
        got, back = self.sampled(record), np.load(self.out / 'anim/readback.npz')
        self.assertEqual(list(got['clips']['nod']['frames']), ['0', '2', '4', '6', '8'])
        self.assertEqual(set(clip_contract.clip_targets(got, imported(got['bones']))), {'nod', 'walk'})
        order = [self.scene['bones'][i]['name'] for i in body_clips.levels(self.scene)]
        for clip in ('nod', 'walk'):
            for f, world in got['clips'][clip]['frames'].items():
                np.testing.assert_allclose([np.array(world[n])[:3, 3] for n in order], back[clip][int(f)], atol=1e-9)
        self.assertGreater(got['clips']['walk']['bbox_m']['max'][1], .2)          # the way of the pelvis is in it

    @needs_toolbox
    def test_a_weapon_in_the_hand_is_left_out_of_the_bounds(self):
        record = self.clips()
        document = Path(record['document'])
        scene = uzsource.read(document)
        far = {**scene['meshes'][0], 'name': 'Glaive', 'node': 'Glaive', 'positions': scene['meshes'][0]['positions'] + 5, 'properties': {'hand_item': 'yes'}}
        plain = self.sampled(record)['clips']
        uzsource.write(document, {**scene, 'meshes': [far, *scene['meshes']]})
        record['document_sha256'] = samples.sha(document)
        self.assertEqual(self.sampled(record)['clips'], plain)

    @needs_toolbox
    def test_clips_that_are_not_those_of_the_set_are_refused(self):
        good = self.clips()
        for change in ({'document_sha256': '0'}, {'clips': [{**good['clips'][0], 'frames': 9}]}, {'clips': [{**good['clips'][0], 'fps': 60}]}, {'clips': [{**good['clips'][0], 'name': 'hop'}]}):
            with self.subTest(change), self.assertRaises(samples.Refused):
                self.sampled({**good, **change})

    def source(self, **change):
        out = self.out / 'attempt'
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        self.write()
        (out / 'config.json').write_text(json.dumps({'character': 'Body', 'source_blend': str(self.rig), 'out': str(out), 'texture_sets': ['Body'], 'objects': None, **change}))
        samples.source(out / 'config.json')
        return out / 'export'

    @needs_toolbox
    def test_source_writes_the_rest_mesh_and_says_which_bones_it_holds(self):
        export = self.source()
        rest, receipt = (json.loads((export / f).read_text(encoding='utf8')) for f in ('skm_rest.json', 'source-receipt.json'))
        self.assertEqual((receipt['status'], receipt['source_unchanged'], rest['fbx_sha256']), ('pass', True, samples.sha(export / 'SKM_Body.fbx')))
        self.assertEqual((rest['tris_total'], rest['bone_export_policy']['excluded'], rest['meshes']['SKM_Body_Body_Low']['slots']), (12, [], ['Body']))
        self.assertEqual(rest['bones']['chest']['parent'], 'pelvis')

    def test_a_source_that_cannot_be_right_is_refused_before_a_file_is_written(self):
        mesh, root, bones = self.scene['meshes'][0], self.scene['rest'].copy(), self.scene['bones']
        whole = dict(mesh)

        def on_root():
            mesh['skin'] = {**mesh['skin'], 'bones': np.tile([0, 2], 8).astype(np.uint32)}

        def moved():
            self.scene['rest'] = root + 0
            self.scene['rest'][0, 2, 3] = .1
        for title, change, more in (('no uv', lambda: mesh.update(uv=[]), {}), ('weight on root', on_root, {}), ('root elsewhere', moved, {}), ('a set too many', lambda: None, {'texture_sets': ['Body', 'Hat']}),
                                    ('an object that is not there', lambda: None, {'objects': ['Hat']}), ('nonfinite', lambda: mesh.update(positions=np.full((8, 3), np.nan)), {})):
            change()
            with self.subTest(title), self.assertRaises(samples.Refused):
                self.source(**more)
            self.assertFalse((self.out / 'attempt/export').exists())
            mesh.clear()
            mesh.update(whole)
            self.scene['rest'] = root
        self.assertEqual(len(bones), 5)

    def test_a_blend_is_written_down_as_a_document(self):
        folder = self.out / 'old'
        folder.mkdir()
        (folder / 'rig.blend').write_bytes(b'x')
        (folder / 'rig-report.json').write_text('{}')
        read = {**samples.uzsource.read(self.rig), 'not_carried': []}
        with mock.patch.object(samples.fbx, 'load', return_value=dict(read)):
            made = engine_check.as_document(folder / 'rig.blend', self.out)
        self.assertEqual((made.parent.name, sorted(p.name for p in made.parent.iterdir())), ('rig', ['rig-report.json', 'rig.uzsource']))
        samples.opened(made)
        self.assertEqual(engine_check.as_document(self.rig, self.out), self.rig)
        with mock.patch.object(samples.fbx, 'load', return_value={**read, 'not_carried': [f"object {read['meshes'][0].get('node', read['meshes'][0]['name'])}: modifier SUBSURF"]}), self.assertRaises(ValueError):
            engine_check.as_document(folder / 'rig.blend', self.out / 'second')

    @needs_toolbox
    def test_the_whole_check_up_to_unreal_without_blender(self):
        self.report()
        export = self.source()
        record = self.clips()
        rig_hash = samples.sha(self.rig)
        (self.out / 'anim/clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': 'Body', 'rig_sha256': rig_hash, 'clips': record['clips']}))
        (self.out / 'anim/anim-report.json').write_text(json.dumps({'status': 'pass', 'rig_sha256': rig_hash}))
        rest = {**json.loads((export / 'skm_rest.json').read_text(encoding='utf8')), 'source_rig_sha256': rig_hash, 'source_rig_sha256_after': rig_hash, 'source_rig_unchanged': True}
        (self.out / 'rest.json').write_text(json.dumps(rest))
        from PIL import Image
        for channel in engine_check.CHANNELS:
            Image.new('RGB', (4, 4)).save(self.out / f'Body_{channel}.png')

        class Reached(Exception):
            pass
        out = self.out / 'check'
        with mock.patch.object(engine_check, 'ROOT', self.out), mock.patch.object(engine_check, 'collab_lock', side_effect=Reached('unreal')):
            code = engine_check.main(['--delivered-fbx', str(export / 'SKM_Body.fbx'), '--rest', str(self.out / 'rest.json'), '--name', 'Body', '--out', str(out), '--sets', 'Body', '--maps', str(self.out),
                                      '--rom-rig', str(self.rig), '--rom-pose-set', 'heavy_biped', '--require-rom', '--clips', str(self.out / 'anim')])
        receipt = json.loads((out / 'export/engine-receipt.json').read_text(encoding='utf8'))
        self.assertEqual((code, receipt['error']), (1, 'Reached: unreal'))                      # everything before the lock of Unreal was done
        config = json.loads((out / 'engine-config.json').read_text(encoding='utf8'))
        self.assertEqual(json.loads(Path(config['clips_payload']).read_text(encoding='utf8'))['document_sha256'], record['document_sha256'])
        self.assertLess(config['clips_bounds_cm']['min'][1], -20)                                # Unreal mirrors Y


if __name__ == '__main__':
    unittest.main()
