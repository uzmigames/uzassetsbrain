"""The range of motion without Blender. Run: python -m unittest discover -s Pipeline/rig/tests -p test_body_rom.py"""
import json
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import body_rom  # noqa: E402
import mesh_crossings  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

ROOT = HERE.parents[3]
BOX = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
LIMITS = {'edges_over_25pct': 0., 'inverted_triangles': 0, 'new_intersections': 0}


def box(low, high):
    return np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) * np.subtract(high, low) + low


def rig(change=None):
    """A trunk and, beside it, an arm of two stiff boxes along +X. Bones root, trunk, upper, lower, tip; nothing hangs on root and tip."""
    parts = [box((-.2, -.2, 0), (.2, .2, 1)), box((.3, -.05, .7), (.6, .05, .8)), box((.62, -.05, .7), (.9, .05, .8))]
    scene = toolbox.triangles('Arm_Low', np.concatenate(parts), np.concatenate([BOX + 8 * k for k in range(3)]))
    own = np.repeat([1, 2, 3], 8)
    if change:
        change(own)
    scene['meshes'][0]['skin'] = {'offsets': np.arange(25, dtype=np.uint32), 'bones': own.astype(np.uint32), 'weights': np.ones(24)}
    scene['bones'] = [{'name': n, 'parent': p, 'deform': d, 'length': .2} for n, p, d in (('root', -1, False), ('trunk', 0, True), ('upper', 1, True), ('lower', 2, True), ('tip', 3, False))]
    scene['rest'] = np.tile(np.eye(4), (5, 1, 1))
    scene['rest'][:, :3, 3] = [[0, 0, 0], [0, 0, .1], [.3, 0, .75], [.61, 0, .75], [.9, 0, .75]]
    scene['name'] = 'Arm'
    return scene


class BodyRom(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/blender-free-clips' / f'test-rom-{self._testMethodName}'
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)

    def body(self, change=None):
        scene = rig(change)
        return body_rom.Body(scene, scene['meshes'][0])

    def check(self, poses, change=None, **more):
        uzsource.write(self.out / 'rig.uzsource', rig(change))
        return body_rom.run(self.out / 'rig.uzsource', self.out / 'rom', {'poses': poses, 'limits': LIMITS, 'skinned': True, **more}, height=1., with_patches=False, with_pictures=False)

    def test_a_pose_turns_what_hangs_on_the_bone_about_its_head_from_the_root_outwards(self):
        body = self.body()
        moves = body.moved({'lower': ('Z', 90), 'upper': ('Z', 90), 'upperx': ('MOVE', (0, 0, .5))})
        stand = moves @ body.rest
        np.testing.assert_allclose(stand[2, :3, 3], [.3, 0, 1.25], atol=1e-12)
        np.testing.assert_allclose(stand[3, :3, 3], [.3, .31, 1.25], atol=1e-12)
        np.testing.assert_allclose(stand[4, :3, 3], [.3 - .29, .31, 1.25], atol=1e-12)
        np.testing.assert_allclose(moves[:2], np.tile(np.eye(4), (2, 1, 1)))
        np.testing.assert_allclose(self.body().moved({'upper': ('X', 90)})[2, :3, 2], [0, 1, 0], atol=1e-12)      # X turns about -X

    def test_crossings_are_those_of_asking_every_pair(self):
        rng = np.random.default_rng(3)
        co = np.concatenate([(rng.uniform(0, 1, (150, 1, 3)) + rng.normal(0, .06, (150, 3, 3))).reshape(-1, 3), rng.uniform(0, 1, (12, 3))])
        tri = np.concatenate([np.arange(450).reshape(-1, 3), np.arange(450, 462).reshape(-1, 3), [[0, 1, 5]]])       # small ones, four large ones, one that shares a side
        def every(A, B, same):
            i, j = (v.ravel() for v in np.meshgrid(np.arange(len(A)), np.arange(len(B)), indexing='ij'))
            keep = (i < j) if same else np.ones(len(i), bool)
            i, j = i[keep], j[keep]
            hit = np.zeros(len(i), bool)
            for k in ((0, 1), (1, 2), (2, 0)):
                hit |= mesh_crossings._pierce(co, A[i][:, k], B[j]) | mesh_crossings._pierce(co, B[j][:, k], A[i])
            hit &= ~(A[i][:, :, None] == B[j][:, None]).any((1, 2))
            return set(zip(i[hit].tolist(), j[hit].tolist()))
        want = every(tri, tri, True)
        self.assertGreater(len(want), 20)
        got = body_rom.crossings(co, tri)
        self.assertEqual((set(map(tuple, got.tolist())), len(got)), (want, len(want)))
        got = body_rom.crossings(co, tri[:60], tri[60:])
        self.assertEqual((set(map(tuple, got.tolist())), len(got)), (every(tri[:60], tri[60:], False),) + (len(every(tri[:60], tri[60:], False)),))

    def test_distance_to_a_triangle(self):
        a, b, c = (np.array([p], float) for p in ((0, 0, 0), (1, 0, 0), (0, 1, 0)))
        for point, far in (((.2, .2, .3), .3), ((-1, 0, 0), 1), ((2, 0, 0), 1), ((.5, -1, 0), 1), ((1, 1, 0), np.sqrt(.5)), ((0, 0, 0), 0)):
            self.assertAlmostEqual(float(body_rom.to_triangle(np.array([point], float), a, b, c)[0]), far)

    def test_a_picture_shows_the_nearest_triangle_and_a_camera_sees_only_what_is_open(self):
        eye = body_rom.EYES[0]                                              # in front, 10 degrees up
        co = np.array([[-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1], [-.5, 1, -.5], [.5, 1, -.5], [.5, 1, .5], [-.5, 1, .5], [3, 0, 0], [3.2, 0, 0], [3.2, 0, .2]], float)
        tri = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7], [8, 9, 10]])
        colours = np.array([[255, 0, 0], [255, 0, 0], [0, 255, 0], [0, 255, 0], [0, 0, 255]], np.uint8)
        picture = body_rom.raster(co, tri, colours, eye, 100, size=(600, 400))
        self.assertFalse((picture == (0, 255, 0)).all(-1).any())
        self.assertLess(abs((picture == (255, 0, 0)).all(-1).sum() - 200 * 200 * np.cos(np.radians(10))), 210)
        self.assertLess(abs((picture == (0, 0, 255)).all(-1).sum() - 200 * np.cos(np.radians(10))), 25)
        seen = body_rom.seen_of(co, tri, np.array([0, 2, 4]), 100)
        self.assertAlmostEqual(seen[0, 0], 20000 * np.cos(np.radians(10)))
        self.assertEqual(seen[1, 0], 0)
        self.assertGreater(seen[1, 4], 4000)                                # from behind the small square is open
        self.assertGreater(seen[2, 0], 190)

    def test_the_verdict(self):
        through = {'upper': ('Z', 170)}                                     # the arm turns back into the trunk
        def three_links(own):
            own[16:] = 4
        report = self.check({'rest': {}, 'bend': {'lower': ('Z', 60)}, 'through': through, 'lift': {'upper': ('Y', -40)}}, three_links)
        self.assertEqual({k: v['technical_status'] for k, v in report.items() if k != 'technical_status'}, {'rest': 'pass', 'bend': 'pass', 'through': 'fail', 'lift': 'pass'})
        self.assertEqual(report['technical_status'], 'fail')
        self.assertIn('tip/trunk', report['through']['intersecting_bones'][0][0])
        self.assertGreater(report['through']['joint_contacts'], 0)          # the upper arm hangs on the trunk: a joint
        self.assertEqual(json.loads((self.out / 'rom/rom-report.json').read_text()), json.loads(json.dumps(report)))
        z = np.load(self.out / 'rom/where-through.npz')
        self.assertEqual((len(z['far']), z['seen'].shape), (report['through']['new_intersections'], (0, 16)))

    def test_pose_limits_go_over_the_common_ones(self):
        report = self.check({'rest': {}, 'through': {'upper': ('Z', 170)}}, lambda own: own.__setitem__(slice(16, None), 4), pose_limits={'through': {'new_intersections': 999}})
        self.assertEqual(report['technical_status'], 'pass')

    def test_a_weight_on_the_wrong_bone_is_refused(self):
        def wrong(own):
            own[20:24] = 1
        report = self.check({'rest': {}, 'bend': {'upper': ('Z', 120)}}, wrong)
        self.assertGreater(report['bend']['raw_all_bone_edges_over_25pct'], 0)
        self.assertEqual(report['bend']['technical_status'], 'fail')

    def test_rigid_pieces_may_only_touch_at_their_cut(self):
        body = self.body()
        cut = {(2, 3): np.array([[.61, 0, .75]])}
        near, far, bones = np.array([[.6, 0, .75]]), np.array([[.9, 0, .75]]), (np.array([2]), np.array([3]))
        self.assertTrue(body_rom.in_joint(body, *bones, near, near, False, cut)[0])
        self.assertFalse(body_rom.in_joint(body, *bones, near, far, False, cut)[0])
        self.assertFalse(body_rom.in_joint(body, *bones, near, near, False, {})[0])
        self.assertTrue(body_rom.in_joint(body, *bones, near, far, True, {})[0])
        self.assertFalse(body_rom.in_joint(body, np.array([1]), np.array([4]), near, near, True, {})[0])

    def test_what_cannot_be_judged_is_refused(self):
        for poses in ({'rest': {}, 'nod': {'head': ('X', 5)}}, {'nod': {'upper': ('X', 5)}}, {}):
            with self.subTest(list(poses)), self.assertRaises(body_rom.Refused):
                self.check(poses)
        self.assertFalse((self.out / 'rom/rom-report.json').exists())
        scene = rig()
        scene['meshes'][0]['skin']['weights'][3] = 0
        with self.assertRaises(body_rom.Refused):
            body_rom.Body(scene, scene['meshes'][0])

    def test_bones_lie_in_the_picture_where_the_camera_puts_them(self):
        view = [90, 0, np.array([0., 0, 1]), 2.]
        points = body_rom.in_picture(np.array([[0, 0, 1], [0, 1, 1], [0, 0, 1.75], [.5, 0, 1.75]]), view)
        np.testing.assert_allclose(points, [[.5, .5], [1, .5], [.5, 0], [.5, 0]], atol=1e-9)      # no perspective: how near a point lies does not count

    def test_the_stage_gives_only_this_check_to_the_new_tool(self):
        sys.path.insert(0, str(ROOT))
        from Pipeline.rig import body_rom_stage
        seen, held = [], body_rom_stage.in_blender
        body_rom_stage.in_blender = lambda *a: seen.append(a)
        self.addCleanup(setattr, body_rom_stage, 'in_blender', held)
        body_rom_stage.checked(None, ROOT / 'Pipeline/rig/other_blender.py', [], self.out / 'log', 1)
        self.assertEqual(len(seen), 1)
        uzsource.write(self.out / 'rig.uzsource', rig())
        (self.out / 'poses.json').write_text(json.dumps({'poses': {'rest': {}, 'nod': {'head': ['X', 5]}}, 'limits': LIMITS, 'skinned': True}))
        with self.assertRaisesRegex(body_rom_stage.common.Failed, 'head'):   # rig.blend is not there: the document beside it is read
            body_rom_stage.checked(None, body_rom_stage.OLD, ['--rig', self.out / 'rig.blend', '--out', self.out / 'rom', '--poses', self.out / 'poses.json'], self.out / 'log', 1)
        self.assertEqual(len(seen), 1)


if __name__ == '__main__':
    unittest.main()
