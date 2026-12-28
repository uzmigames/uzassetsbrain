"""The knuckle-walking quadruped (giant quadruped) in the engine tools: a pose set whose turns the rig stage solved on the rig, and its Control Rig
plan. What Unreal makes of the plan is only proven in the editor."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'Pipeline/engine'), str(ROOT / 'Pipeline/engine/tests'), str(ROOT)]
import rig_document  # noqa: E402
from Pipeline.engine.clip_contract import contact_clips  # noqa: E402
from Pipeline.engine.rom_contract import POSE_SETS, rom_eye  # noqa: E402
from test_hooked_serpent import in_editor  # noqa: E402

POSES = POSE_SETS['knuckle_walker']
BONES = {'root': {'head': [0, 0, 0], 'tail': [0, -.5, 0], 'parent': None},
         'pelvis': {'head': [0, 1, 2], 'tail': [0, 0, 2.2], 'parent': 'root'},
         'chest': {'head': [0, 0, 2.2], 'tail': [0, -1, 2.6], 'parent': 'pelvis'}}
TURNS = {**{p: {} for p in POSES}, 'crouch': {'pelvis': ['MOVE', [0, 0, -.5]]}, 'roar': {'chest': [[1, 0, 0], -20.0]}, 'not_in_the_set': {'chest': [[0, 0, 1], 5]}}


class Rom(unittest.TestCase):
    def test_the_payload_takes_the_turns_of_the_report_beside_the_rig(self):
        self.assertTrue(all(a > 0 for a in rom_eye('knuckle_walker', [600, 800, 900])))      # from the front, its left and above
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as temp:
            out = Path(temp)
            report = {'bones': json.loads(json.dumps(BONES)), 'rom_turns': TURNS, 'V': [b['tail'] for b in BONES.values()], 'owner': list(BONES)}
            (out / 'rig-report.json').write_text(json.dumps(report))
            rig_document.write(out / 'rig.uzsource', BONES, report['V'], report['owner'])
            export = lambda name, pose_set='knuckle_walker': subprocess.run([sys.executable, str(ROOT / 'Pipeline/engine/engine_samples.py'), 'rom', '--rig', str(out / 'rig.uzsource'), '--out', str(out / name),
                                                                             '--pose-set', pose_set], capture_output=True, text=True, encoding='utf8', errors='replace')
            done = export('rom.json')
            self.assertEqual(done.returncode, 0, done.stdout[-1500:] + done.stderr[-1500:])
            payload = json.loads((out / 'rom.json').read_text())
            self.assertEqual((payload['pose_set'], payload['pose_source'], tuple(payload['poses'])), ('knuckle_walker', 'rig-report.json:rom_turns', POSES))
            place = lambda pose, bone: [payload['poses'][pose]['world_m'][bone][i][3] for i in range(3)]
            self.assertAlmostEqual(place('crouch', 'pelvis')[2], place('rest', 'pelvis')[2] - .5, places=5)
            self.assertEqual(place('roar', 'chest'), place('rest', 'chest'))                  # it turns in its own place
            self.assertNotEqual(payload['poses']['roar']['world_m']['chest'], payload['poses']['rest']['world_m']['chest'])
            for name in ('heavy_biped', 'hoofed_quadruped'):                                  # the other sets read from the report
                report['rom_turns'] = {p: {} if p == 'rest' else {'chest': [[0, 0, 1], 15]} for p in POSE_SETS[name]}
                (out / 'rig-report.json').write_text(json.dumps(report))
                other = export(f'{name}.json', name)
                self.assertEqual(other.returncode, 0, other.stdout[-1500:] + other.stderr[-1500:])
                self.assertEqual(tuple(json.loads((out / f'{name}.json').read_text())['poses']), POSE_SETS[name])
            rig_document.write(out / 'rig.uzsource', {**BONES, 'grip_socket': {'head': [0, 0, 1], 'tail': [0, 0, 1.2], 'parent': 'chest'}}, report['V'], report['owner'], ('grip_socket',))
            report['rom_turns'] = TURNS
            for place_in_report, turns, fine in ((.3, {}, True), (.3, {'grip_socket': [[1, 0, 0], 5]}, False)):      # a socket put elsewhere after the measurement changes no pose, unless a pose turns it
                report['bones']['grip_socket'] = {'head': [0, 0, place_in_report], 'tail': [0, 0, 1], 'parent': 'chest'}
                report['rom_turns'] = {**TURNS, 'not_in_the_set': turns}
                (out / 'rig-report.json').write_text(json.dumps(report))
                got = export(f'socket-{fine}.json')
                self.assertEqual(got.returncode == 0, fine, got.stdout[-1500:] + got.stderr[-1500:])
            report['bones']['chest']['head'][2] += .01                                       # the report of another rig
            (out / 'rig-report.json').write_text(json.dumps(report))
            refused = export('other.json')
            self.assertIn('describes another skeleton', refused.stdout + refused.stderr)


class Contact(unittest.TestCase):
    def test_six_clips_get_a_contact_picture_two_of_them_attacks(self):
        names = ['idle', 'run', 'walk', 'attack_maw', 'attack_slam_left', 'attack_slam_right', 'attack_double_slam', 'attack_charge', 'death_back', 'death']
        self.assertEqual([c['name'] for c in contact_clips([{'name': n, 'frames': 60} for n in names])], ['idle', 'walk', 'run', 'attack_slam_right', 'attack_charge', 'death'])


class ControlRig(unittest.TestCase):
    def test_every_bone_has_one_module_and_every_parent_control_exists(self):
        parent = {'root': 'None', 'pelvis': 'root', 'spine_01': 'pelvis', 'chest': 'spine_01', 'head': 'chest', 'bowl': 'spine_01', 'belly': 'spine_01'}
        for s in 'lr':
            parent |= {f'{b}_{s}': p if p in parent else f'{p}_{s}' for b, p in (
                ('lip', 'chest'), ('rib_01', 'bowl'), ('clavicle', 'chest'), ('pauldron', 'clavicle'), ('upperarm', 'clavicle'), ('upperarm_twist', 'upperarm'), ('forearm', 'upperarm'),
                ('forearm_twist', 'forearm'), ('hand', 'forearm'), ('hipguard', 'pelvis'), ('thigh', 'pelvis'), ('shin', 'thigh'), ('foot', 'shin'), ('toe_rear_1', 'foot'))}
            parent |= {f'chain_01_{s}_01': f'forearm_{s}', f'chain_01_{s}_02': f'chain_01_{s}_01'}
        check(self, in_editor('ue_creature_control_rig', mock.MagicMock()).KNUCKLE_WALKER(parent), parent)


def check(case, plan, parent):
    modules, reached = [m for m, _, _ in plan], []
    case.assertEqual(len(modules), len(set(modules)))
    for module, source, links in plan:
        bones = [b for k, b in links.items() if k != 'Parent Control' and 'Primary' not in k] or list(links.values())[:1]
        reached += bones
        case.assertTrue(set(bones) <= set(parent), bones)
        up = links.get('Parent Control')
        if up:
            carrier, control = up.split('/')
            case.assertIn(carrier, modules)
            case.assertLess(modules.index(carrier), modules.index(module), f'{module} is connected to {carrier}, which comes after it')      # Unreal refuses it
            if control != 'body_offset_ctrl':                                                # the control stands on the bone, or on the parent, of what it carries
                case.assertEqual(control, f'{parent[bones[0]]}_ctrl')
        elif module != 'Root':                                                               # only what a limb carries follows its bone by itself
            case.assertRegex(parent[bones[0]], r'^(upperarm|forearm|hand|thigh|shin|foot)_[lr]$')
    case.assertEqual(sorted(reached), sorted(parent))


if __name__ == '__main__':
    unittest.main()
