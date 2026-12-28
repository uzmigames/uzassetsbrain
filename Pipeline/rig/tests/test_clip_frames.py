"""The review frames of clips without Blender. Run: python -m unittest discover -s Pipeline/rig/tests -p test_clip_frames.py
What the card would draw is worked out here from the GLB; no picture of UzCatalog is needed."""
import json
import math
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import body_anim_stage  # noqa: E402
import body_clips  # noqa: E402
import clip_frames as frames  # noqa: E402
import test_body_clips as made  # noqa: E402
import uzsource  # noqa: E402

ROOT = HERE.parents[3]


class Drawn:
    """In place of the card: paints the points of every sheet as small dots, body white, the rest by its spot of the texture."""
    seen = []

    def __call__(self, shots):
        for model, frame, out, width, height in shots:
            doc, blob = frames.cv.eyes.load(model)
            part = doc['meshes'][0]['primitives'][0]
            p, uv = (frames.cv.eyes.values(doc, blob, part['attributes'][k]) for k in ('POSITION', 'TEXCOORD_0'))
            up = float(frame.split(',')[5]) * frames.cv.HALF * 2                       # metres that the height of the picture shows
            Drawn.seen.append((p[:-2], uv[:-2], up, width, height))
            picture = np.zeros((height, width, 3), np.uint8)
            body = uv[:-2, 1] < frames.MAP / (frames.MAP + frames.STRIP)
            for x, y in np.round(np.stack([width / 2 + p[:-2][body, 0] * height / up, height / 2 - p[:-2][body, 1] * height / up], 1)).astype(int):
                cv2.circle(picture, (int(x), int(y)), 2, (255, 255, 255), -1)
            cv2.imwrite(str(out), picture)


@unittest.skipUnless(any(p.is_file() for p in made.fbx.places()), 'UzToolbox is not built')
class ClipFrames(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/blender-free-engine' / f'test-{self._testMethodName}'
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)
        Drawn.seen = []
        held = mock.patch.object(frames, 'drawn', Drawn())
        held.start()
        self.addCleanup(held.stop)
        uzsource.write(self.out / 'rig.uzsource', made.rig())
        self.records = [{'name': 'nod', 'fps': 30, 'frames': 4, 'loop': True, 'markers': [], 'turn_rate_deg_s': 0, 'speed_cm_s': 30, 'travel_cm': None},
                        {'name': 'fall', 'fps': 30, 'frames': 4, 'loop': False, 'markers': [], 'turn_rate_deg_s': 0, 'speed_cm_s': 0, 'travel_cm': None}]
        still = np.tile([1., 0, 0, 0], (5, 5, 1))
        self.arrays = {'nod__turn': still, 'nod__move': np.zeros((5, 3)), 'fall__turn': still, 'fall__move': np.linspace(0, 1, 5)[:, None] * [0, 0, -.5]}
        (self.out / 'clips.json').write_text(json.dumps({'clips': self.records}))
        np.savez(self.out / 'clips.npz', **self.arrays)
        body_clips.apply(self.out / 'rig.uzsource', self.out, self.out / 'clips.json', self.out / 'clips.npz', 'Body')

    def clips(self, folder, *more):
        frames.main(['clips', '--blend', str(self.out / 'animations.uzsource'), '--out', str(self.out / folder), '--size', '64x48', *more])
        return sorted(p.name for p in (self.out / folder).iterdir())

    def middle(self, folder, name):
        y, x = np.nonzero(cv2.imread(str(self.out / folder / name))[..., 0] > 128)
        return x.mean(), y.mean()

    def test_names_are_those_of_the_old_script(self):
        self.assertEqual(self.clips('a', '--clips', 'nod,fall', '--tiles', '2'), sorted(f'{c}-{v}-{f:03d}.png' for c, last in (('nod', 3), ('fall', 4)) for v in ('side', 'three_quarter') for f in (0, last)))
        self.assertEqual(self.clips('b', '--clips', 'nod', '--every', '1', '--views', 'front'), [f'nod-front-{f:03d}.png' for f in range(4)])
        self.assertEqual(cv2.imread(str(self.out / 'b/nod-front-000.png')).shape, (48, 64, 3))

    def test_the_body_stands_where_its_camera_puts_it(self):
        self.clips('a', '--clips', 'nod', '--tiles', '1', '--views', 'side')
        # .2 m high, size .2: the picture is .35 m wide, its middle at .076 m; the side looks along -X, 8 degrees down
        x, y = self.middle('a', 'nod-side-000.png')
        self.assertAlmostEqual(x, 32, delta=1.5)
        self.assertAlmostEqual(y, 24 - (.1 - .076) * math.cos(math.radians(8)) * 64 / .35, delta=2)

    def test_the_ground_goes_down_under_a_body_that_hangs_and_the_actor_travels(self):
        with mock.patch.object(frames.Frames, 'add', autospec=True) as add:
            for more in (('--clips', 'fall', '--tiles', '2', '--views', 'side'), ('--clips', 'nod', '--every', '1', '--views', 'side', '--travel')):
                frames.main(['clips', '--blend', str(self.out / 'animations.uzsource'), '--out', str(self.out / 'c'), *more])
        calls = [c.args for c in add.call_args_list]
        self.assertAlmostEqual(calls[0][6]['level'], -.5 + .05 - .15 * .2, places=6)          # the lowest bone that carries skin: the pelvis, .05 above the root
        self.assertGreater(calls[0][5], .5)                                                    # the whole fall is in the picture
        np.testing.assert_allclose(calls[-1][2][0].mean(0) - calls[2][2][0].mean(0), [0, -.03, 0], atol=1e-9)      # three frames at 30 cm/s

    def test_jobs_pose_the_arrays_as_the_clips_do(self):
        turn, shift = np.tile([1., 0, 0, 0], (3, 5, 1)), np.zeros((3, 5, 3))
        turn[1, 2], turn[1, 1], shift[2, 3] = made.spin((1, 0, 0), 50), made.spin((0, 0, 1), 30), (0, 0, .03)
        place = np.array([[0, 0, 0, 0], [.1, .2, 0, .3], [0, 0, .5, 0]], float)
        np.savez(self.out / 'jobs.npz', x__turn=turn, x__shift=shift, x__place=place)
        (self.out / 'jobs.json').write_text(json.dumps([{'clip': 'x', 'view': 'front', 'frames': [0, 1, 2]}, {'clip': 'x', 'view': 'top', 'frames': [1], 'span': 2, 'middle': [0, 0, .1]}]))
        (self.out / 'two.json').write_text(json.dumps({'clips': [{'name': 'x', 'fps': 30, 'frames': 2, 'markers': []}]}))
        np.savez(self.out / 'two.npz', x__turn=turn, x__shift=shift)
        body_clips.apply(self.out / 'rig.uzsource', self.out / 'two', self.out / 'two.json', self.out / 'two.npz', 'Body')
        with mock.patch.object(frames.Frames, 'add', autospec=True) as add:
            frames.main(['jobs', '--rig', str(self.out / 'rig.uzsource'), '--arrays', str(self.out / 'jobs.npz'), '--jobs', str(self.out / 'jobs.json'), '--out', str(self.out / 'd')])
        calls = [c.args for c in add.call_args_list]
        self.assertEqual([c[1].name for c in calls], ['x-front-000.png', 'x-front-001.png', 'x-front-002.png', 'x-top-001.png'])
        scene, mesh = body_clips.open_rig(self.out / 'two/animations.uzsource', self.out)
        body = frames.body_rom.Body(scene, mesh)
        for f, world in enumerate(frames.standing(body, scene['clips'][0], [0, 1, 2])):
            np.testing.assert_allclose(calls[f][2][0], body.skin(world @ np.linalg.inv(body.rest)), atol=1e-6)
        self.assertEqual((calls[3][5], calls[2][6]['level'], calls[1][6]['yaw']), (2, -.5, .3))

    def test_chequers_fill_the_frame_and_stay_in_it(self):
        axes = frames.basis(40, 14)
        for reach, share in ((None, 1.), (.4, None)):
            dark, light = frames.chequers(axes, np.array([.1, .2, .3]), 2., 1.5, {'step': .25, 'level': 0., 'yaw': .4, 'at': np.array([3., 1.]), 'reach': reach})
            area = 0
            for squares in (dark, light):
                self.assertTrue((np.abs(squares[..., :2]) <= np.array([1, .75]) + 1e-9).all())
                np.testing.assert_allclose((squares @ axes + (.1, .2, .3))[..., 2], 0, atol=1e-9)            # they lie on the ground
                x, y = squares[..., 0], squares[..., 1]
                area += np.abs((x * np.roll(y, -1, 1) - y * np.roll(x, -1, 1)).sum(1) / 2).sum()
            if share:
                self.assertAlmostEqual(area, 3., places=6)
            else:
                self.assertEqual(area, 0)                                                      # the frame looks past the end of the pattern

    def test_the_stage_gives_both_reviews_to_the_new_script(self):
        log = self.out / 'log'
        here = body_anim_stage.HERE
        with mock.patch.object(body_anim_stage, 'in_blender', side_effect=AssertionError('Blender')), mock.patch.object(body_anim_stage.common.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            body_anim_stage.written(None, here / 'hexapod_anim_review_blender.py', ['--blend', self.out / 'animations.blend', '--out', 'x', '--clips', 'nod'], log, 1)
            body_anim_stage.written(None, here / 'winged_biped_review_blender.py', ['--rig', self.out / 'rig.blend', '--arrays', 'y', '--out', 'x', '--jobs', 'z'], log, 1)
        given = [c.args[0][1:5] for c in run.call_args_list]
        self.assertEqual(given, [[str(here / 'clip_frames.py'), 'clips', '--blend', str(self.out / 'animations.uzsource')], [str(here / 'clip_frames.py'), 'jobs', '--rig', str(self.out / 'rig.uzsource')]])


    def test_a_stage_that_writes_and_draws_in_one_call_is_taken_apart(self):
        clips, out, here = self.out / 'two.json', self.out / 'made', body_anim_stage.HERE
        clips.write_text(json.dumps({'name': 'Body', 'clips': [{'name': 'nod'}, {'name': 'hop'}]}), encoding='utf8')
        out.mkdir()
        for name in ('readback.npz', 'readback.json'):
            (out / name).write_text('x')
        common = ['--rig', self.out / 'rig.blend', '--out', out, '--clips', clips]
        with mock.patch.object(body_anim_stage, 'in_blender', side_effect=AssertionError('Blender')), mock.patch.object(body_anim_stage.common.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            body_anim_stage.written(None, body_anim_stage.OLD, ['apply', *common, '--name', 'Body', '--review', 'seen'], self.out / 'log', 1)
            for mode in ('keys', 'fbx', 'shots'):
                body_anim_stage.written(None, body_anim_stage.BIPED, [mode, *common], self.out / 'log', 1)
        given = [c.args[0][1:] for c in run.call_args_list]
        self.assertEqual([(Path(g[0]).name, g[1]) for g in given], [('body_clips.py', 'apply'), ('clip_frames.py', 'clips'), ('body_clips.py', 'apply'), ('clip_frames.py', 'shots')])
        self.assertNotIn('--review', given[0])
        self.assertEqual(given[1][2:], ['--blend', str(out / 'animations.uzsource'), '--out', 'seen', '--clips', 'nod,hop'])
        self.assertEqual(given[2][-2:], ['--name', 'Body'])
        self.assertEqual(sorted(p.name for p in out.iterdir()), ['readback-all.npz'])

    def test_a_colour_of_the_vertices_lands_in_the_palette(self):
        colours = np.array([[1, 0, 0]] * 3 + [[0, .2140411, 1]] * 3, float)                   # linear; .214 is the middle grey of sRGB
        mesh = frames.coloured({'corners': np.arange(6, dtype=np.uint32)}, colours, self.out / 'palette.png')
        picture = cv2.imdecode(np.fromfile(self.out / 'palette.png', np.uint8), cv2.IMREAD_COLOR)[..., ::-1]
        uv = np.asarray(mesh['uv'][0]['values']).reshape(-1, 2)
        seen = picture[((1 - uv[:, 1]) * picture.shape[0]).astype(int), (uv[:, 0] * picture.shape[1]).astype(int)]
        np.testing.assert_allclose(seen, [[255, 0, 0]] * 3 + [[0, 128, 255]] * 3, atol=5)


if __name__ == '__main__':
    unittest.main()
