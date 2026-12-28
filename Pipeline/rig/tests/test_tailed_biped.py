"""tailed_biped_* and mesh_crossings: a biped without arms, its jaw and its clips, on the mesh of a finished creature of this body
plan. The mesh is not in the repository: put one of yours, cut down to about 8,000 triangles, into fixtures/tailed_biped_mesh.npz
(V in metres, T). Without it these tests are skipped. The skeleton is measured on it here, nothing is stored."""
import os
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / 'engine'), str(HERE.parents[2])]
import mesh_crossings as mc  # noqa: E402
import tailed_biped_clips as tc  # noqa: E402
import tailed_biped_pose as tp  # noqa: E402
import tailed_biped_rig_stage as stage  # noqa: E402
import tailed_biped_skeleton as body  # noqa: E402
from Pipeline.engine import engine_check  # noqa: E402

BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
# the clips ue_animbp.py wires for every creature of the MMO standard, and what the bite of this one asks for
SET = {'idle', 'stretch', 'idle_look', 'idle_sniff', 'idle_roar', 'idle_shake', 'walk', 'walk_backward', 'walk_turn_left', 'walk_turn_right',
       'run', 'run_turn_left', 'run_turn_right', 'turn_left', 'turn_right', 'jump_start', 'jump_loop', 'jump_land', 'swim_idle', 'swim_forward',
       'swim_turn_left', 'swim_turn_right', 'sleep_enter', 'sleep_loop', 'sleep_exit', 'flinch_front', 'flinch_back', 'flinch_left', 'flinch_right',
       'hit_reaction', 'hit_reaction_stun', 'knockdown_forward', 'knockdown_back', 'death', 'death_right', 'death_forward', 'death_back',
       'death_collapse', 'death_start', 'death_start_right', 'death_start_forward', 'death_start_back', 'attack_bite', 'attack_snap',
       'attack_shake', 'attack_lunge', 'attack_tail', 'attack_slam', 'walk_start', 'run_start',
       *(f'{way}{k}' for way in ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk') for k in ('', '_2', '_3', '_4')), 'run_to_walk_5', 'run_to_walk_6'}
MAKE_LOW = '''import sys, bpy, numpy as np
src, dst = sys.argv[sys.argv.index('--') + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
d = np.load(src); me = bpy.data.meshes.new('Fixture_Low'); me.from_pydata(d['V'].tolist(), [], d['T'].tolist())
bpy.context.scene.collection.objects.link(bpy.data.objects.new('Fixture_Low', me))
bpy.ops.wm.save_as_mainfile(filepath=dst)'''
_made = {}
MESH = HERE / 'fixtures/tailed_biped_mesh.npz'
needs_mesh = unittest.skipUnless(MESH.exists(), 'no mesh of a tailed biped in tests/fixtures')


def mesh():
    with np.load(MESH) as z:
        return z['V'].astype(float), z['T'].astype(np.int64)


def solved():
    if 'rig' not in _made:
        V, T = mesh()
        skeleton, weights = body.solve(V, T)
        rig = tp.Rig(skeleton)
        _made['rig'] = V, T, skeleton, weights, rig, body.Skin(V, T, *weights, skeleton['deform_bones'], rig)
    return _made['rig']


def creature():
    if 'creature' not in _made:
        V, T, skeleton, weights, _, _ = solved()
        bones = {b['name']: {k: b[k] for k in ('head', 'tail', 'parent', 'deform')} for b in skeleton['bones']}
        _made['creature'] = tc.Skeleton(bones, skeleton['measurement'], (V, T, *weights, skeleton['deform_bones']))
    return _made['creature']


def box(at, size):
    c = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) * size + at
    t = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return c, np.array(t)


def finer(P, T, rounds):
    """Every triangle cut in four, rounds times: depth reads the nearest triangles, so they must be small."""
    for _ in range(rounds):
        M = np.stack([P[T[:, [0, 1]]].mean(1), P[T[:, [1, 2]]].mean(1), P[T[:, [2, 0]]].mean(1)], 1).reshape(-1, 3)
        m = len(P) + np.arange(3 * len(T)).reshape(-1, 3)
        T = np.concatenate([np.stack([T[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], T[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], T[:, 2]], 1), m])
        P = np.vstack([P, M])
    return P, T


class Crossings(unittest.TestCase):
    def two(self, shift):
        (a, ta), (b, tb) = box((0, 0, 0), 0.10), box(shift, 0.04)
        return np.vstack([a, b]), tb + 8, ta

    def test_parts_apart_do_not_cross_and_their_gap_is_measured(self):
        P, small, big = self.two((0.03, 0.03, 0.107))
        self.assertEqual(len(mc.pairs(P, small, big)), 0)
        self.assertAlmostEqual(mc.gap(P, small, big), 0.007, places=6)

    def test_a_corner_pushed_in_is_found_with_its_depth(self):
        (a, big), (b, small) = finer(*box((0, 0, 0), 0.10), 4), box((0.03, 0.03, 0.088), 0.04)
        P, small = np.vstack([a, b]), small + len(a)
        hit = mc.pairs(P, small, big)
        self.assertGreater(len(hit), 0)
        self.assertAlmostEqual(mc.depth(P, small, big, hit), 0.012, places=6)

    def test_neighbours_that_share_a_corner_are_no_crossing(self):
        P, T = box((0, 0, 0), 0.1)
        self.assertEqual(len(mc.pairs(P, T[:6], T[6:])), 0)


@needs_mesh
class Measured(unittest.TestCase):
    def test_every_bone_of_the_plan_and_none_below_the_ground(self):
        _, _, skeleton, _, rig, _ = solved()
        self.assertTrue({'root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'jaw', 'tail_01'} <= set(rig.order))
        for q in 'lr':
            self.assertTrue({f'{b}_{q}' for b in ('thigh', 'shin', 'hock', 'foot', 'masseter_01', 'masseter_02')} <= set(rig.order))
            self.assertEqual(sorted(rig.front(t) for t in rig.toes[q] if '_01_' in t), [False, True, True, True])
            # digitigrade: the knee in front of the hock, the ball of the foot in front of it again
            self.assertLess(rig.head['shin_' + q][1], rig.head['hock_' + q][1])
            self.assertLess(rig.ball[q][1], rig.head['foot_' + q][1])
        self.assertGreater(rig.heads[1:, 2].min(), -0.005)
        self.assertGreater(rig.ball['l'][0], 0)

    def test_the_jaw_closes_until_the_first_touch_and_not_further(self):
        *_, rig, skin = solved()
        for extra, clean in ((0.0, True), (3.0, False)):
            G, H = rig.pose({'jaw': tp.X(rig.shut + extra)})
            self.assertEqual(not skin.crossings(skin.pose(G[0], H[0]), body.Skin.MOUTH), clean, extra)
        self.assertGreater(rig.head['jaw'][1], rig.notes['mouth_corner_y'])      # the hinge is behind the corner of the mouth

    def test_the_weights_add_up_and_every_tooth_is_rigid(self):
        V, _, _, (rows, cols, vals), _, skin = solved()
        np.testing.assert_allclose(np.bincount(rows, vals, len(V)), 1, atol=1e-9)
        self.assertLessEqual(np.bincount(rows).max(), 8)
        self.assertEqual((skin.bent, skin.stray), ([], 0))
        self.assertEqual({t['jaw'] for t in skin.teeth}, {'head', 'jaw'})

    def test_every_bone_carries_a_part_of_the_mesh_and_the_claws_match(self):
        *_, rig, skin = solved()
        self.assertEqual(skin.numb, [])
        for n in (n for n in rig.order if n.startswith('toe') and n.endswith('_l')):       # one joint, measured on two feet
            there = rig.head[n[:-1] + 'r'] * [-1, 1, 1]
            self.assertLess(np.linalg.norm(rig.head[n] - there), 0.02 * rig.notes['height_m'], n)

    def test_a_body_without_a_mouth_or_in_two_pieces_is_refused(self):
        a, b = box((0, 0, 0), 0.5), box((2, 0, 0), 0.5)
        with self.assertRaises(body.Unfit):
            body.solve(np.vstack([a[0], b[0]]), np.vstack([a[1], b[1] + 8]))
        with self.assertRaises(body.Unfit):
            body.solve(*a)


@needs_mesh
class Rom(unittest.TestCase):
    def test_no_pose_pushes_one_part_through_another(self):
        *_, rig, skin = solved()
        found = {pose: skin.crossings(skin.pose(G[0], H[0])) for pose, (G, H) in tp.rom(rig).items()}
        self.assertEqual(tuple(found), stage.ORDER)
        self.assertEqual(stage.through(found, rig.notes['height_m']), [])

    def test_the_jaw_muscles_stretch_and_bulge(self):
        *_, rig, skin = solved()
        mouth = {pose: skin.mouth(G[0], H[0]) for pose, (G, H) in tp.rom(rig).items()}
        self.assertEqual(stage.mouth_faults(skin, mouth), [])
        swapped = {**mouth, 'gape': mouth['bite'], 'bite': mouth['gape']}
        self.assertTrue(any('does not stretch' in b for b in stage.mouth_faults(skin, swapped)))
        torn = {**mouth, 'gape': {**mouth['gape'], 'skin_stretch_max': stage.TEAR + 1}}
        self.assertTrue(any('torn' in b for b in stage.mouth_faults(skin, torn)))

    def test_a_tooth_in_the_other_jaw_always_fails_and_skin_only_when_deep(self):
        self.assertTrue(stage.through({'bite': {'teeth_low>teeth_up': [1, 0.0]}}, 0.72))
        self.assertEqual(stage.through({'step': {'leg_l>face': [9, 2.0]}}, 0.72), [])
        self.assertTrue(stage.through({'step': {'leg_l>face': [9, 4.0]}}, 0.72))

    def test_the_turns_rebuild_the_pose(self):
        *_, rig, _ = solved()
        for pose, (G, H) in tp.rom(rig).items():
            turns, G2, H2 = rig.turns(G, H), {}, {}
            for i, (n, p) in enumerate(zip(rig.order, rig.parent)):
                C = np.eye(3) if p < 0 else G2[p]
                at = rig.heads[i] if p < 0 else H2[p] + C @ (rig.heads[i] - rig.heads[p])
                axis, deg = turns.get(n, ([1, 0, 0], 0.0))
                G2[i] = tp.wp.exp_map(np.array(axis, float)[None] * np.radians(deg))[0] @ C
                H2[i] = at + turns.get(n + 'x', ['MOVE', [0, 0, 0]])[1]
            np.testing.assert_allclose([H2[i] for i in range(len(rig.order))], H[0], atol=2e-3, err_msg=pose)

    def test_the_engine_knows_the_same_poses_in_the_same_order(self):
        from rom_contract import POSE_SETS
        self.assertEqual(POSE_SETS['tailed_biped'], stage.ORDER)


@needs_mesh
class Clips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.arrays, cls.posed = tc.author(creature())

    def test_the_set_is_complete(self):
        self.assertEqual(SET - {c['name'] for c in self.records}, set())

    def test_every_clip_passes_the_judge(self):
        self.assertEqual({c['name']: c['failures'] for c in self.records if c['failures']}, {})

    def test_the_turns_are_rigid_and_finite(self):
        for n, (G, H) in self.posed.items():
            self.assertTrue(np.isfinite(H).all(), n)
            self.assertLess(np.abs(np.linalg.det(G) - 1).max(), 1e-6, n)

    def test_no_clip_stretches_a_bone(self):
        s = creature()
        for n, (G, H) in self.posed.items():
            for i, p in enumerate(s.parent):
                if p >= 1:                                           # the length from joint to joint is that of the rest
                    want = np.linalg.norm(s.heads[i] - s.heads[p])
                    if not s.order[i].startswith('masseter'):
                        np.testing.assert_allclose(np.linalg.norm(H[:, i] - H[:, p], axis=1), want, atol=1e-6, err_msg=f'{n} {s.order[i]}')

    def test_a_passage_begins_and_ends_inside_its_loops(self):
        made = {c['name']: c for c in self.records}
        for n, c in made.items():
            if c['passage']:
                first, last = (made[c['joins'][end][0]]['speed_cm_s'] for end in ('start', 'end'))
                self.assertLess(max(c['measured']['joins'].values()), 1e-4, n)
                self.assertLess(max(v for v, _ in c['measured']['join_speed'].values()), 0.25, n)
                way = np.array(c['travel_cm'])                       # the actor: one constant push, then the speed of the next loop
                gain = np.diff(way) * tc.FPS
                self.assertAlmostEqual(gain[-1], last, delta=1, msg=n)
                self.assertLessEqual(np.abs(np.diff(gain)).max(), c['passage']['acceleration_cm_s2'] / tc.FPS + 0.1, n)
                self.assertLess(abs(gain[0] - first), c['passage']['acceleration_cm_s2'] / tc.FPS, n)

    def test_no_passage_reaches_for_the_ground_with_a_straight_leg(self):
        s = creature()
        for n, (_, H) in self.posed.items():
            if '_to_' in n or n.endswith('_start') and not n.startswith('jump'):
                for q in 'lr':
                    chain = [s.at[f'{b}_{q}'] for b in tc.LEG]
                    full = np.linalg.norm(np.diff(s.heads[chain], axis=0), axis=1).sum()
                    self.assertLess(np.linalg.norm(H[:, chain[-1]] - H[:, chain[0]], axis=1).max() / full, 0.975, n)

    def test_a_head_that_is_sent_to_the_ground_gets_there(self):
        s = creature()
        head = s.verts('head', 'jaw', 'masseter')
        for n, at in (('attack_slam', range(27, 37)), ('idle_sniff', range(26, 78))):
            G, H = self.posed[n]
            lowest = [float(s.skin.pose(G[f], H[f])[head, 2].min()) for f in at]
            self.assertLess(np.median(lowest), 0.05 * s.height, n)

    def test_struck_in_the_flank_it_falls_on_the_far_side_and_stays_down(self):
        s = creature()
        for n, side in (('death', 1), ('death_right', -1)):
            G, H = self.posed[n]
            up = G[-1, s.at['pelvis'], :, 2]
            self.assertLess(up[2], 0.5, n)                           # it lies on its side
            self.assertGreater(side * up[0], 0.7, n)
            self.assertLess(np.linalg.norm(np.diff(H[-4:], axis=0), axis=2).max(), 0.01, n)


@needs_mesh
class Judged(unittest.TestCase):
    """What the judge refuses: a good clip, spoiled."""
    def judged(self, spoil):
        c = tc.idle(creature())
        spoil(c)
        return ' / '.join(tc.judge(c, tc.measure(c, *tc.evaluate(c))))

    def test_the_idle_as_it_is_passes(self):
        self.assertEqual(self.judged(lambda c: None), '')

    def test_a_foot_that_slides(self):
        def slide(c):
            c.ball['l'][:, 1] += 0.05 * np.sin(2 * np.pi * c.t)
        self.assertIn('slips', self.judged(slide))

    def test_a_head_pushed_through_a_leg(self):
        def turn(c):
            c.neck[:, 2] += 60 * np.sin(np.pi * c.t) ** 2
        self.assertIn('passes through', self.judged(turn))

    def test_a_loop_that_does_not_close(self):
        def drift(c):
            c.whip = 0.0
            c.pitch += 4 * c.t
        self.assertIn('does not close', self.judged(drift))

    def test_a_seam_that_changes_speed(self):
        c = tc.idle(creature())
        c.joins = {'start': ('idle', 0)}
        m = tc.measure(c, *tc.evaluate(c))
        for over, refused in ((0.99, False), (1.01, True)):
            self.assertEqual(any('breaks the movement' in b for b in tc.judge(c, {**m, 'join_speed': {'start': [over, 'head']}})), refused, over)

    def test_a_dead_body_that_a_leg_props_up(self):
        c = tc.death(creature())
        m, high = tc.measure(c, *tc.evaluate(c)), 0.5 * c.skeleton.height
        self.assertLess(m['ends_up'][0], tc.LAID * c.skeleton.height)
        self.assertEqual(tc.judge(c, m), [])
        self.assertIn('does not lie down', ' / '.join(tc.judge(c, {**m, 'ends_up': [high, 'tail_04']})))

    def test_weight_beside_the_feet(self):
        def lean(c):
            c.move[:, 1] -= 0.16 * c.skeleton.height
        self.assertIn('outside the feet', self.judged(lean))


@unittest.skipUnless(BLENDER.is_file(), 'Blender is not installed')
@needs_mesh
class InBlender(unittest.TestCase):
    """The rig as a file, the pose set as the engine exporter applies it, and one clip through keys and FBX."""
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(dir=ROOT / '_tmp')
        cls.addClassCleanup(temp.cleanup)
        cls.dir = Path(temp.name)
        (cls.dir / 'make_low.py').write_text(MAKE_LOW)
        cls.blender(cls.dir / 'make_low.py', MESH, cls.dir / 'Fixture_Low.blend')
        cls.blender(HERE.parent / 'tailed_biped_rig_blender.py', '--low', cls.dir / 'Fixture_Low.blend', '--out', cls.dir / 'rig')
        cls.rig = cls.dir / 'rig/rig.blend'

    @staticmethod
    def blender(script, *args):
        run = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, args)],
                             capture_output=True, text=True, encoding='utf8', errors='replace')
        if run.returncode:
            raise RuntimeError((run.stdout + run.stderr)[-2000:])

    def test_the_engine_export_repeats_the_rom_of_the_rig_stage(self):
        rig = engine_check.as_document(self.rig, self.dir)
        subprocess.run([sys.executable, str(ROOT / 'Pipeline/engine/engine_samples.py'), 'rom', '--rig', str(rig), '--out', str(self.dir / 'rom.json'), '--pose-set', 'tailed_biped'], check=True)
        payload = json.loads((self.dir / 'rom.json').read_text(encoding='utf8'))
        self.assertEqual((payload['pose_set'], tuple(payload['poses']), payload['rest_restored']), ('tailed_biped', stage.ORDER, True))
        report = json.loads((self.dir / 'rig/rig-report.json').read_text(encoding='utf8'))
        rig = tp.Rig(stage.skeleton(report))
        for pose, (_, H) in tp.rom(rig).items():
            told = np.array([np.array(payload['poses'][pose]['world_m'][n])[:3, 3] for n in rig.order])
            np.testing.assert_allclose(told, H[0], atol=2e-3, err_msg=pose)

    def test_a_clip_comes_back_from_the_keys_as_it_was_authored(self):
        out = self.dir / 'anim'
        run = subprocess.run([sys.executable, str(HERE.parent / 'tailed_biped_anim_stage.py'), '--out', str(out), '--rig', str(self.rig),
                              '--name', 'Fixture', '--only', 'attack_snap', '--no-review'], capture_output=True, text=True)
        report = json.loads((out / 'anim-report.json').read_text(encoding='utf8'))
        self.assertEqual((run.returncode, report['failures']), (0, []), run.stdout[-1500:])
        self.assertLess(report['clips']['attack_snap']['readback_error_mm'], 0.5)
        self.assertTrue((out / 'fbx/A_Fixture_attack_snap.fbx').is_file())
        self.assertEqual(json.loads((out / 'clips.json').read_text(encoding='utf8'))['schema'], 'creature-clips-v1')


if __name__ == '__main__':
    unittest.main()
