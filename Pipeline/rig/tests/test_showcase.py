"""The two scripts of the skill pbr-painting that choose the pose and the angle of a showcase. Run: python -m unittest discover -s Pipeline/rig/tests -p test_showcase.py"""
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / '.claude/skills/pbr-painting/showcase'), str(HERE.parent), str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import angle_sheet  # noqa: E402
import pose_export  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402
from test_body_clips import CO, TRI, rig, spin  # noqa: E402


def drawn():
    try:
        return bool(toolbox.program('geometry.picture'))
    except FileNotFoundError:
        return False


@unittest.skipUnless(drawn(), 'UzToolbox with geometry.picture is not built')
class Showcase(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/showcase-test' / self._testMethodName
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)
        scene = rig()
        # Rest against the parent, for three frames; in the last one the chest leans over.
        parent = [b['parent'] for b in scene['bones']]
        local = np.array([scene['rest'][i] if p < 0 else np.linalg.inv(scene['rest'][p]) @ scene['rest'][i] for i, p in enumerate(parent)])
        turn = [quaternion(m[:3, :3]) for m in local]
        rotation, place = np.tile(turn, (3, 1, 1)), np.tile(local[:, :3, 3], (3, 1, 1))
        rotation[2, 2] = quaternion(local[2, :3, :3] @ pose_export.body_clips.matrices(spin((1, 0, .4), 50)))
        scene['clips'] = [{'name': 'lean', 'fps': 30, 'frames': 2, 'translation': place.astype(np.float32), 'rotation': rotation.astype(np.float32)}]
        uzsource.write(self.out / 'rig.uzsource', scene)

    def test_points_and_pictures_show_the_same_pose(self):
        pose_export.run(self.out / 'rig.uzsource', self.out / 'p', 'lean:0', 'lean:2')
        rest, still, leant = (np.load(self.out / 'p' / f'{n}.npy') for n in ('rest', 'lean_0', 'lean_2'))
        np.testing.assert_allclose(rest, CO, atol=1e-6)
        np.testing.assert_allclose(still, rest, atol=1e-6)
        self.assertGreater(np.abs(leant - rest).max(), .02)
        # The same points as a still mesh, drawn by the same camera, have to give the picture of the clip.
        low, high = leant.min(0), leant.max(0)
        middle = (low + high) / 2
        camera = {'eye': (middle + pose_export.FROM * (high - low).max() * 2.4).tolist(), 'target': middle.tolist(), 'lens': 50, 'size': [420, 420]}
        with toolbox.working(self.out / 'again') as work:
            folder, _ = toolbox.call('geometry.picture', work, '', input=toolbox.triangles('Body', leant, TRI), cameras={'cameras': {'a': camera}})
            again = np.asarray(Image.open(folder / 'a.png').convert('L'), int)
        shown = np.asarray(Image.open(self.out / 'p' / 'thumb_lean_2.png').convert('L'), int)
        self.assertLess((np.abs(again - shown) > 40).mean(), .002)
        self.assertGreater((np.abs(shown - shown[0, 0]) > 20).mean(), .02)

    def test_the_sheet_has_twelve_angles_and_refuses_another_low(self):
        pose_export.run(self.out / 'rig.uzsource', self.out / 'p', 'lean:2')
        angle_sheet.run(self.out / 'rig.uzsource', self.out / 'p/lean_2.npy', self.out / 's')
        sheets = sorted((self.out / 's').glob('az*_el*.png'))
        self.assertEqual(len(sheets), 12)
        with Image.open(sheets[0]) as picture:
            self.assertEqual(picture.size, (640, 360))
        np.save(self.out / 'p/other.npy', CO[:5])
        with self.assertRaisesRegex(SystemExit, '5 vertices, the low 8'):
            angle_sheet.run(self.out / 'rig.uzsource', self.out / 'p/other.npy', self.out / 's')

    def test_a_pose_that_is_not_there_is_refused(self):
        for spec in ('walk:0', 'lean:3'):
            with self.assertRaisesRegex(SystemExit, 'lean:2'):
                pose_export.run(self.out / 'rig.uzsource', self.out / 'p', spec)


def quaternion(m):
    """x, y, z, w of a turn."""
    values, vectors = np.linalg.eigh(np.array([
        [m[0, 0] - m[1, 1] - m[2, 2], m[0, 1] + m[1, 0], m[0, 2] + m[2, 0], m[2, 1] - m[1, 2]],
        [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], m[1, 2] + m[2, 1], m[0, 2] - m[2, 0]],
        [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], m[1, 0] - m[0, 1]],
        [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]))
    return vectors[:, values.argmax()]


if __name__ == '__main__':
    unittest.main()
