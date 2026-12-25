"""hooked_serpent_skeleton / hooked_serpent_rig_stage on a synthetic body: the pose set the engine imports, the turns inside the
limits measured on the mesh, the words of the part names, and the room between two hooks in a bend."""
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/rig'))
import hooked_serpent_skeleton as sk  # noqa: E402
from hooked_serpent_rig_stage import SWING, poses  # noqa: E402

NAMES = ('rest', 'gape', 'bite', 'coil_left', 'coil_right', 'raised', 'arch_up', 'hooks_forward', 'hooks_back')


def body(count=20, hub=10, step=0.12):
    """Bones of a straight body, one hook a side on every body bone, and the limits the skeleton tool would measure."""
    bones = {'root': {'head': [0, 0, 0], 'tail': [0, 0.1, 0], 'parent': None}}
    y = lambda k: (k - hub) * step
    name = lambda k: f'body_{k:02d}'
    for k in range(1, count + 1):
        front = k < hub
        bones[name(k)] = {'head': [0, y(k + front), 0.2], 'tail': [0, y(k + (not front)), 0.2],
                          'parent': 'root' if k == hub else name(k + 1 if front else k - 1)}
        for s, sign in (('l', 1), ('r', -1)):
            bones[f'hook_{k:02d}_{s}'] = {'head': [0.15 * sign, y(k) + step / 2, 0.15], 'tail': [0.16 * sign, y(k) + step / 2, 0], 'parent': name(k)}
    bones['head'] = {'head': [0, y(1), 0.2], 'tail': [0, y(1) - 0.4, 0.25], 'parent': name(1)}
    bones['tail'] = {'head': [0, y(count + 1), 0.2], 'tail': [0, y(count + 1) + 0.3, 0.2], 'parent': name(count)}
    room = {n: 14.0 for n in bones if n.startswith('body_') or n in ('head', 'tail')}
    room[name(15)] = 5.0
    swing = {n: SWING for n in bones if n.startswith('hook_')}
    swing['hook_15_r'] = 14.0
    return bones, {'bend_limit_deg': room, 'hook_swing_limit_deg': swing}


class HookedSerpent(unittest.TestCase):
    def setUp(self):
        self.bones, self.info = body()
        self.poses = poses(self.bones, self.info)

    def test_the_pose_set_and_its_import_without_scipy(self):
        self.assertEqual(tuple(self.poses), NAMES)
        self.assertEqual(self.poses['rest'], {})
        code = 'import sys; from Pipeline.rig.hooked_serpent_rig_stage import poses; print(any(m.split(".")[0] == "scipy" for m in sys.modules))'
        done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), 'False', done.stderr)      # Blender has none

    def test_a_coil_keeps_the_limits_and_its_total(self):
        turn = lambda pose: {n: t[1] for n, t in self.poses[pose].items() if t[0] == 'Z'}
        left, right = turn('coil_left'), turn('coil_right')
        self.assertTrue(all(abs(v) <= self.info['bend_limit_deg'][n] + 1e-6 for n, v in left.items()))
        self.assertAlmostEqual(abs(left['body_15']), 5.0)
        free = turn_total(poses(self.bones, {**self.info, 'bend_limit_deg': dict.fromkeys(self.info['bend_limit_deg'], 14.0)})['coil_left'])
        self.assertAlmostEqual(turn_total(self.poses['coil_left']), free, places=3)
        self.assertEqual({n: -v for n, v in left.items()}, right)

    def test_hooks_swing_no_further_than_measured(self):
        for pose, way in (('hooks_forward', 1), ('hooks_back', -1)):
            self.assertEqual({n: t[1] for n, t in self.poses[pose].items()}, {n: way * v for n, v in self.info['hook_swing_limit_deg'].items()})

    def test_the_raised_head_is_level(self):
        order = [b for b in self.poses['raised'] if b.startswith('body_') or b == 'head']
        self.assertAlmostEqual(sum(self.poses['raised'][b][1] for b in order), 0.0, places=6)
        depth = lambda n: 0 if self.bones[n]['parent'] is None else 1 + depth(self.bones[n]['parent'])
        M = sk.pose_matrices([{'name': n, **self.bones[n]} for n in sorted(self.bones, key=depth)], self.poses['raised'])
        lift = (M['head'] @ np.r_[self.bones['head']['head'], 1])[2] - self.bones['head']['head'][2]
        self.assertGreater(lift, 0.3)

    def test_part_names_say_what_they_are(self):
        for name, role in {'slab_top_1': 'plate', 'hook_left_21': 'hook', 'tooth_up_3': 'tooth', 'palate': 'lining', 'flap': 'flesh',
                           'mandible_left': 'skin', 'body': 'skin', 'spike': 'hook'}.items():
            self.assertEqual(sk.role_of(name), role, name)
        self.assertIsNone(sk.role_of('wheel'))

    def test_two_hooks_close_together_leave_less_room_for_a_bend(self):
        def hook(y):
            v = np.array([[0.15, y - 0.01, 0.15], [0.15, y + 0.01, 0.15], [0.17, y, 0.15], [0.16, y, 0.0]])
            return v
        room = []
        for gap in (0.03, 0.12):
            V = np.vstack([hook(0), hook(gap)])
            hooks = [{'v': np.arange(4) + 4 * k, 'faces': np.array([[0, 1, 3], [1, 2, 3], [2, 0, 3]]), 'root': V[4 * k:4 * k + 3].mean(0), 'short': False} for k in (0, 1)]
            room.append(sk.bend_room(V, *hooks, gap / 2, 1))
        self.assertLess(room[0], room[1])
        self.assertEqual(room[1], sk.BEND_MOST)


def turn_total(pose):
    return sum(abs(t[1]) for t in pose.values() if t[0] == 'Z')


if __name__ == '__main__':
    unittest.main()
