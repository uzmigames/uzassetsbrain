"""Rig stage wrapper of the recipe humanoid: contract/skeleton checks, the auto-rig command, and one headless run on the
synthetic dummy of auto_rig_humanoid_fixture_blender.py with the production skeleton at 8 influences (about 40 s)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from Pipeline.rig import humanoid_rig_stage as stage  # noqa: E402

BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = Path(__file__).resolve().parent / 'auto_rig_humanoid_fixture_blender.py'
SKELETON = ROOT / 'Pipeline/rig/skeletons/ue_main_skeleton.json'


class PureParts(unittest.TestCase):
    def test_fingers_from_the_contract(self):
        self.assertEqual(stage.fingers_per_hand({}), 5)
        self.assertEqual(stage.fingers_per_hand({'construction_counts': {'fingers_per_hand': 4}}), 4)
        for bad in (0, 6, 4.0, '5'):
            with self.assertRaises(ValueError):
                stage.fingers_per_hand({'construction_counts': {'fingers_per_hand': bad}})

    def test_production_skeleton_is_the_ue_main_chain(self):
        bones = stage.skeleton_bones(json.loads(SKELETON.read_text(encoding='utf-8')))
        names = {b['name'] for b in bones}
        for name in ('root', 'pelvis', 'spine_05', 'neck_01', 'head', 'upperarm_l', 'hand_r', 'thumb_03_l',
                     'pinky_03_r', 'thigh_l', 'foot_r', 'ball_l'):
            self.assertIn(name, names)
        self.assertFalse(next(b for b in bones if b['name'] == 'root')['deform'])

    def test_skeleton_order_and_root_checked(self):
        bone = {'head': [0, 0, 0], 'tail': [0, 0, 1], 'z_axis': [0, 1, 0], 'deform': True}
        with self.assertRaisesRegex(ValueError, 'not listed before'):
            stage.skeleton_bones({'bones': [dict(bone, name='a', parent='b'), dict(bone, name='b', parent=None)]})
        with self.assertRaisesRegex(ValueError, 'exactly one root'):
            stage.skeleton_bones({'bones': [dict(bone, name='a', parent=None), dict(bone, name='b', parent=None)]})

    def test_auto_rig_command_uses_the_owner_standard(self):
        argv = stage.auto_rig_command('low.blend', 'skel.blend', 'rig', 5, 8, 'ue')
        self.assertEqual(argv[argv.index('--influences') + 1], '8')
        self.assertEqual(argv[argv.index('--armature') + 1], 'Armature')
        self.assertEqual(argv[argv.index('--fingers') + 1], '5')
        self.assertIn('--ground', argv)
        self.assertEqual(Path(argv[4]), stage.AUTO_RIG)
        self.assertNotIn('--rigid-ids', argv)

    def test_rigid_materials_from_the_low_report(self):
        report = {'materials': {'Skin': 1405, 'Eyes': 189, 'Hair': 13132, 'RedCloth': 3977, 'Trousers': 2457,
                                'Steel': 7568, 'Gold': 6293, 'Leather': 7663, 'Gem': 28}}
        rigid = stage.rigid_material_ids(report)
        self.assertEqual(rigid, {5: 'Steel', 6: 'Gold', 8: 'Gem'})        # keys are the FACE id_layer values
        self.assertEqual(stage.rigid_material_ids({}), {})
        self.assertEqual(stage.rigid_material_ids({'materials': ['Steel']}), {})
        argv = stage.auto_rig_command('low.blend', 'skel.blend', 'rig', 5, 8, 'ue', rigid)
        self.assertEqual(argv[argv.index('--rigid-ids') + 1], '5,6,8')

    def test_stage_failures(self):
        with tempfile.TemporaryDirectory() as temp:
            boards = [Path(temp) / 'rom-front.png', Path(temp) / 'rom-side.png']
            for b in boards:
                b.write_bytes(b'x')
            self.assertEqual(stage.stage_failures({'notes': []}, boards), [])
            self.assertTrue(stage.stage_failures({'notes': ['joined 2 mesh objects']}, boards))
            self.assertTrue(stage.stage_failures({'notes': []}, []))


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class HeadlessRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / '_tmp').mkdir(exist_ok=True)
        cls.dir = Path(tempfile.mkdtemp(prefix='rig-stage-test-', dir=ROOT / '_tmp'))
        fx = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python', str(FIXTURE), '--', str(cls.dir)],
                            capture_output=True, text=True, timeout=600)
        assert fx.returncode == 0, fx.stdout[-2000:] + fx.stderr[-2000:]
        (cls.dir / 'contract.json').write_text(json.dumps({'height_m': 1.0, 'construction_counts': {'fingers_per_hand': 5}}))
        cls.code = stage.main(['--out', str(cls.dir / 'stage'), '--low', str(cls.dir / 'dummy.blend'),
                               '--skeleton', str(SKELETON), '--contract', str(cls.dir / 'contract.json')])
        cls.report = json.loads((cls.dir / 'stage/rig/rig-report.json').read_text(encoding='utf8'))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_passes_with_eight_influences(self):
        self.assertEqual(self.code, 0, json.dumps(self.report.get('checks'))[:2000])
        self.assertEqual(self.report['status'], 'pass')
        self.assertEqual(self.report['weights']['influence_limit'], 8)
        self.assertLessEqual(self.report['weights']['max_influences'], 8)
        self.assertEqual(self.report['weights']['unweighted_vertices'], 0)
        self.assertEqual(self.report['stage']['fingers_per_hand'], 5)
        self.assertEqual(self.report['stage']['failures'], [])

    def test_outputs_named_as_the_recipe(self):
        out = self.dir / 'stage'
        self.assertTrue((out / 'rig/rig.blend').is_file())
        self.assertEqual(sorted(p.name for p in (out / 'review').glob('rom-*.png')), ['rom-front.png', 'rom-side.png'])
        self.assertEqual(len(list((out / 'rig/rom').glob('*.png'))), 14)


if __name__ == '__main__':
    unittest.main()
