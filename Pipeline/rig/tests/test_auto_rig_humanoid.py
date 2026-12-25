"""Headless Blender test of auto_rig_humanoid_blender.py on a synthetic dummy (big head, A-pose, 5-finger hands) rigged
to the MetaHuman main chain (tests/ue_main_skeleton_fixture.json). About 30 s."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
TOOL = ROOT / 'Pipeline/rig/auto_rig_humanoid_blender.py'
FIXTURE = Path(__file__).resolve().parent / 'auto_rig_humanoid_fixture_blender.py'
SKELETON = Path(__file__).resolve().parent / 'ue_main_skeleton_fixture.json'
FINGER_BONES = [f'{f}_0{i}_{s}' for f in ('thumb', 'index', 'middle', 'ring', 'pinky') for i in (1, 2, 3) for s in 'lr']
PROBE = """
import bpy, json, sys
out = sys.argv[sys.argv.index('--') + 1]
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
res = {'armature': arm.name, 'mesh_parent': mesh.parent.name if mesh.parent else None,
       'modifiers': [[m.type, m.object.name if m.type == 'ARMATURE' and m.object else None] for m in mesh.modifiers],
       'groups': [g.name for g in mesh.vertex_groups],
       'bones': {b.name: {'head': list(b.head_local), 'parent': b.parent.name if b.parent else None,
                          'matrix': [list(r) for r in b.matrix_local.to_3x3()]} for b in arm.data.bones}}
open(out, 'w').write(json.dumps(res))
"""


def blender(*args, script):
    proc = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python', str(script), '--', *map(str, args)],
                          capture_output=True, text=True, timeout=600)
    return proc


class AutoRigHumanoidTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / '_tmp').mkdir(exist_ok=True)
        cls.dir = Path(tempfile.mkdtemp(prefix='auto-rig-test-', dir=ROOT / '_tmp'))
        fx = blender(cls.dir, script=FIXTURE)
        assert fx.returncode == 0, fx.stdout[-2000:] + fx.stderr[-2000:]
        cls.proc = blender('--mesh', cls.dir / 'dummy.blend', '--skeleton', cls.dir / 'skeleton.blend',
                          '--armature', 'MH_Base', '--out', cls.dir / 'out', script=TOOL)
        cls.report = json.loads((cls.dir / 'out/rig-report.json').read_text())
        probe = cls.dir / 'probe.py'
        probe.write_text(PROBE)
        res = subprocess.run([str(BLENDER), '-b', str(cls.dir / 'out/rig.blend'), '--factory-startup', '--python',
                              str(probe), '--', str(cls.dir / 'probe.json')], capture_output=True, text=True, timeout=300)
        assert res.returncode == 0, res.stderr[-2000:]
        cls.probe = json.loads((cls.dir / 'probe.json').read_text())
        cls.truth = json.loads((cls.dir / 'fixture.json').read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_report_passes(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout[-3000:])
        self.assertEqual(self.report['status'], 'pass')
        for name, check in self.report['checks'].items():
            self.assertEqual(check['status'], 'pass', name)

    def test_every_vertex_weighted_within_influence_limit(self):
        w = self.report['weights']
        self.assertEqual(w['unweighted_vertices'], 0)
        self.assertLessEqual(w['max_influences'], 4)

    def test_five_fingers_found_and_weighted(self):
        self.assertEqual(self.report['checks']['finger_tips']['measured'], {'l': 5, 'r': 5})
        per_bone = self.report['weights']['per_bone']
        for bone in FINGER_BONES:
            self.assertIn(bone, self.probe['bones'])
            self.assertIn(bone, self.probe['groups'])
            self.assertGreater(per_bone[bone]['max'], 0.3, bone)
        for side in 'lr':
            self.assertEqual(sorted(self.report['landmarks'][side]['fingers_matched']),
                             ['index', 'middle', 'pinky', 'ring', 'thumb'])
        thumb = self.report['landmarks']['l']['finger_tips']['thumb']
        index = self.report['landmarks']['l']['finger_tips']['index']
        self.assertLess(thumb[1], index[1])            # the thumb is the frontmost (-Y) digit, as on the fixture

    def test_landmarks_close_to_the_fixture_joints(self):
        lm = self.report['landmarks']['l']
        for key, tol in (('shoulder', 0.025), ('elbow', 0.025), ('wrist', 0.02), ('hip', 0.03), ('ankle', 0.02)):
            self.assertLess(np.linalg.norm(np.array(lm[key]) - self.truth[key + '_l']), tol, key)
        bones = self.probe['bones']
        self.assertLess(np.linalg.norm(np.array(bones['hand_l']['head']) - self.truth['wrist_l']), 0.02)
        self.assertLess(np.linalg.norm(np.array(bones['hand_r']['head']) - self.truth['wrist_l'] * np.array([-1, 1, 1])),
                        0.02)

    def test_ue_names_hierarchy_and_roll_convention_kept(self):
        src = {b['name']: b for b in json.loads(SKELETON.read_text())['bones']}
        bones = self.probe['bones']
        self.assertEqual(set(bones), set(src))       # mode ue: the whole main chain incl. twist and toe bones
        for name, b in src.items():
            self.assertEqual(bones[name]['parent'], b['parent'], name)

        def frame(b):
            y = np.subtract(b['tail'], b['head'])
            y /= np.linalg.norm(y)
            z = np.array(b['z_axis']) - (np.array(b['z_axis']) @ y) * y
            z /= np.linalg.norm(z)
            return np.column_stack([np.cross(y, z), y, z])
        for a, child in (('upperarm_l', 'lowerarm_l'), ('upperarm_r', 'lowerarm_r'), ('lowerarm_r', 'hand_r'),
                         ('thigh_l', 'calf_l'), ('calf_r', 'foot_r'), ('spine_03', 'spine_04')):
            seg_s = np.subtract(src[child]['head'], src[a]['head'])
            seg_t = np.subtract(bones[child]['head'], bones[a]['head'])
            local_s = frame(src[a]).T @ (seg_s / np.linalg.norm(seg_s))
            local_t = np.array(bones[a]['matrix']).T @ (seg_t / np.linalg.norm(seg_t))
            self.assertGreater(local_s @ local_t, np.cos(np.radians(2)), a)

    def test_mesh_bound_and_rom_rendered(self):
        self.assertEqual(self.probe['mesh_parent'], self.probe['armature'])
        self.assertIn(['ARMATURE', self.probe['armature']], self.probe['modifiers'])
        rom = self.report['rom']
        self.assertEqual(sorted(rom), sorted(['rest', 'arms_up', 'arms_forward', 'squat', 'twist', 'head_turn', 'fist']))
        for pose, entry in rom.items():
            for view in ('front', 'side'):
                self.assertGreater(Path(entry[view]).stat().st_size, 1000, f'{pose} {view}')
            if pose != 'rest':
                self.assertGreater(entry['max_displacement_m'], 0.01, pose)


if __name__ == '__main__':
    unittest.main()
