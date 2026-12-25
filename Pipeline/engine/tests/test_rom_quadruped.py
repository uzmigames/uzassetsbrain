"""The quadruped ROM pose set: the contract, the review board and one headless payload export of a synthetic rig
(voxel body of Pipeline/rig/tests/test_chain_quadruped_skeleton.py, rig of Pipeline/rig/chain_quadruped_rig_blender.py)."""
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from Pipeline.engine import engine_export_stage, rom_contract
from Pipeline.engine.engine_check import BLENDER
from Pipeline.engine.rom_contract import POSE_SETS, mapped, matrix, pose_names, quaternion, targets, view_distance

ROOT = Path(__file__).resolve().parents[3]
QUADRUPED = ('rest', 'chains_spread', 'fore_step', 'hind_step', 'crouch', 'bite', 'turn')
FRAMES = [15, 45, 75, 105, 135, 165, 195]
MAKE_LOW = '''import sys, bpy, numpy as np
src, dst = sys.argv[sys.argv.index('--') + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
d = np.load(src); me = bpy.data.meshes.new('Fixture_Low'); me.from_pydata(d['V'].tolist(), [], d['T'].tolist())
bpy.context.scene.collection.objects.link(bpy.data.objects.new('Fixture_Low', me))
bpy.ops.wm.save_as_mainfile(filepath=dst)'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def imported(payload, names):
    """The bones as the engine reads them back when the import keeps the mapped bind matrices."""
    result = {}
    for name in names:
        m = mapped(payload['bones'][name]['rest_world_m'])
        result[name] = {'parent': payload['bones'][name]['parent'], 'translation_cm': [m[i][3] for i in range(3)],
                        'rotation_xyzw': quaternion(m), 'scale': [1, 1, 1]}
    return result


class QuadrupedContract(unittest.TestCase):
    def payload(self, names, **extra):
        root, bone = matrix([0, 0, 0], [0, 0, 0, 1]), matrix([0, 0, 1], [0, 0, 0, 1])
        return {'schema': 'engine-rom-v1', **extra,
                'bones': {'root': {'parent': None, 'rest_world_m': root}, 'bone': {'parent': 'root', 'rest_world_m': bone}},
                'poses': {p: {'world_m': {'root': root, 'bone': matrix([i * .01, 0, 1], [0, 0, 0, 1])}}
                          for i, p in enumerate(names)}}

    def test_sets_and_default(self):
        self.assertEqual(POSE_SETS['quadruped'], QUADRUPED)
        self.assertIs(pose_names({}), rom_contract.POSES)
        with self.assertRaisesRegex(ValueError, 'unknown ROM pose set'):
            pose_names({'pose_set': 'centaur'})

    def test_exact_names_order_and_frames(self):
        good = self.payload(QUADRUPED, pose_set='quadruped')
        bones = imported(good, good['bones'])
        self.assertEqual([(k, v['frame']) for k, v in targets(good, bones).items()], list(zip(QUADRUPED, FRAMES)))
        swapped = ('rest', 'fore_step', 'chains_spread') + QUADRUPED[3:]
        for bad in (self.payload(QUADRUPED), self.payload(rom_contract.POSES, pose_set='quadruped'),
                    self.payload(swapped, pose_set='quadruped'), self.payload(QUADRUPED[:-1], pose_set='quadruped'),
                    self.payload(QUADRUPED + ('chains_back',), pose_set='quadruped')):
            with self.assertRaisesRegex(ValueError, 'exact rest plus six'):
                targets(bad, bones)

    def test_root_motion_and_inert_pose_refused(self):
        for pose, bone, m, words in (('turn', 'root', matrix([1, 0, 0], [0, 0, 0, 1]), 'root motion'),
                                     ('bite', 'bone', matrix([0, 0, 1], [0, 0, 0, 1]), 'inert')):
            bad = self.payload(QUADRUPED, pose_set='quadruped')
            bad['poses'][pose]['world_m'][bone] = m
            with self.assertRaisesRegex(ValueError, words):
                targets(bad, imported(bad, bad['bones']))

    def test_board_follows_the_receipt_pose_set(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as folder:
            out = Path(folder)
            (out / 'export').mkdir(), (out / 'review').mkdir()
            renders, samples = {}, {}
            for i, (pose, frame) in enumerate(zip(QUADRUPED, FRAMES)):
                path = out / f'review/unreal-{frame:04d}.png'
                Image.new('RGB', (40, 60), (20 + 30 * i, 90, 90)).save(path)
                renders[pose] = {'path': str(path), 'sha256': sha(path)}
                samples[pose] = {'frame': frame}
            rom = {'status': 'pass', 'pose_set': 'quadruped', 'renders': renders, 'actor_samples': samples}
            for record, passes in ((rom, True), ({k: v for k, v in rom.items() if k != 'pose_set'}, False),
                                   (dict(rom, pose_set='serpent'), False)):
                (out / 'export/engine-receipt.json').write_text(json.dumps({'status': 'pass', 'rom': record}))
                board, problems = engine_export_stage.rom_board(out, tile_height=60)
                self.assertEqual((board is not None, not problems), (passes, passes), problems)


@unittest.skipUnless(BLENDER.is_file(), 'Blender is not installed')
class QuadrupedExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / 'Pipeline/rig/tests'))
        from test_chain_quadruped_skeleton import voxel_mesh
        temp = tempfile.TemporaryDirectory(dir=ROOT / '_tmp')
        cls.addClassCleanup(temp.cleanup)
        cls.dir = Path(temp.name)
        V, T = voxel_mesh()
        np.savez(cls.dir / 'mesh.npz', V=V, T=T)
        (cls.dir / 'make_low.py').write_text(MAKE_LOW)
        cls.blender(cls.dir / 'make_low.py', cls.dir / 'mesh.npz', cls.dir / 'Fixture_Low.blend')
        cls.blender(ROOT / 'Pipeline/rig/chain_quadruped_rig_blender.py', '--low', cls.dir / 'Fixture_Low.blend', '--out', cls.dir / 'rig')
        cls.rig = cls.dir / 'rig/rig.blend'
        cls.before = sha(cls.rig)
        cls.blender(ROOT / 'Pipeline/engine/export_rom_blender.py', '--rig', cls.rig, '--out', cls.dir / 'rom.json',
                    '--pose-set', 'quadruped')
        cls.payload = json.loads((cls.dir / 'rom.json').read_text(encoding='utf8'))

    @staticmethod
    def blender(script, *args):
        run = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script),
                              '--', *map(str, args)], capture_output=True, text=True, encoding='utf8', errors='replace')
        if run.returncode:
            raise RuntimeError((run.stdout + run.stderr)[-2000:])

    def test_lineage_and_method(self):
        p = self.payload
        self.assertEqual((p['pose_set'], tuple(p['poses']), p['rest_restored']), ('quadruped', QUADRUPED, True))
        self.assertEqual((p['rig_sha256'], sha(self.rig)), (self.before, self.before))
        self.assertEqual(p['method_sha256'], sha(ROOT / 'Pipeline/rig/quadruped_rom_blender.py'))
        self.assertEqual(p['pose_source_sha256'], sha(ROOT / 'Pipeline/rig/chain_quadruped_rig_stage.py'))

    def test_engine_targets_accept_the_exported_bones(self):
        # the SKM exporter keeps the deform bones, root and their ancestors: the helpers stay behind
        names = [n for n in self.payload['bones'] if not n.endswith('_tip') and n not in ('position_marker', 'mouth_socket')]
        self.assertEqual((len(self.payload['bones']), len(names)), (86, 78))
        result = targets(self.payload, imported(self.payload, names))
        self.assertEqual([v['frame'] for v in result.values()], FRAMES)

    def test_turns_are_the_rig_stage_world_axis_turns(self):
        def turn(pose, bone):
            rest, world = (np.array(m)[:3, :3] for m in (self.payload['bones'][bone]['rest_world_m'],
                                                         self.payload['poses'][pose]['world_m'][bone]))
            return world @ rest.T
        def about(axis, degrees):
            a, (x, y, z) = math.radians(degrees), axis
            k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
            return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k
        turns = self.payload['turns']
        axes = {'X': (-1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}
        for pose, bones in (('bite', ('head', 'jaw')), ('turn', ('spine_02', 'chest', 'neck', 'head')),
                            ('chains_spread', [f'chain_01_l_{k:02d}' for k in range(1, 9)])):
            axis = axes[turns[pose][bones[0]][0]]
            np.testing.assert_allclose(turn(pose, bones[-1]), about(axis, sum(turns[pose][b][1] for b in bones)), atol=1e-4)

    def test_frontal_camera_holds_every_pose(self):
        boxes = [p['bbox_m'] for p in self.payload['poses'].values()]
        lo = np.array([min(b['min'][i] for b in boxes) for i in range(3)]) * 100
        hi = np.array([max(b['max'][i] for b in boxes) for i in range(3)]) * 100
        size = hi - lo
        near = view_distance(size.tolist()) - size[1] / 2            # the face of the bounds toward the camera
        self.assertLess(size[2] / 2 / near, 18 / 55)
        self.assertLess(size[0] / 2 / near, 12 / 55)


if __name__ == '__main__':
    unittest.main()
