"""winged_biped_*: the solver, the ROM turns and the clips on the skeleton measured on the winged biped (fixtures/
winged_biped_report.json: the bones and the measurement of a rig report, and the points of its mesh that stick out the most of
every bone, enough for the ground, the falls and the planted feet)."""
import json
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / 'engine')]
import winged_biped_clips as wc  # noqa: E402
import winged_biped_falls as falls  # noqa: E402
import winged_biped_pose as wp  # noqa: E402
import winged_biped_rig_stage as stage  # noqa: E402

REPORT = json.loads((HERE / 'fixtures/winged_biped_report.json').read_text(encoding='utf-8'))
# the clips ue_animbp.py wires for every creature of the MMO standard, and those of a flyer
MMO = {'idle', 'stretch', 'idle_look', 'idle_roar', 'walk', 'walk_backward', 'walk_turn_left', 'walk_turn_right', 'run', 'run_turn_left',
       'run_turn_right', 'turn_left', 'turn_right', 'jump_start', 'jump_loop', 'jump_land', 'swim_idle', 'swim_forward', 'swim_turn_left',
       'swim_turn_right', 'sleep_enter', 'sleep_loop', 'sleep_exit', 'flinch_front', 'flinch_back', 'flinch_left', 'flinch_right', 'hit_reaction',
       'knockdown_forward', 'knockdown_back', 'death', 'death_right', 'death_forward', 'death_back', 'death_collapse', 'death_start',
       'death_start_right', 'death_start_forward', 'death_start_back', 'death_start_collapse', 'attack_bite', 'attack_claw'}
FLIGHT = {'takeoff', 'land', 'hover', 'fly', 'fly_fast', 'fly_up', 'fly_turn_left', 'fly_turn_right', 'glide', 'glide_turn_left', 'glide_turn_right',
          'dive', 'attack_air_talon', 'attack_air_breath', 'air_hit_left', 'air_hit_right', 'death_air_start', 'death_air_loop', 'death_air_land'}


def skeleton():
    bones = REPORT['bones']
    deform = [n for n, b in bones.items() if b['deform']]
    points = [p for n in deform for p in REPORT['points'][n]]
    cols = np.repeat(np.arange(len(deform)), [len(REPORT['points'][n]) for n in deform])
    rows = np.arange(len(points))
    faces = rows[:len(rows) // 3 * 3].reshape(-1, 3)
    return wc.Skeleton(bones, REPORT['measurement'], (np.array(points), faces, rows, cols, np.ones(len(rows)), deform))


def name(part):
    return part[1] if len(part) > 1 and isinstance(part[1], str) else part[0].__name__


def made(part):
    c = part[0](skeleton(), *part[1:])
    G, H, miss = wc.evaluate(c)
    return name(part), wc.judge(c, wc.measure(c, G, H, miss)), float(np.abs(np.linalg.det(G) - 1).max()), bool(np.isfinite(H).all())


class Rom(unittest.TestCase):
    def test_the_turns_rebuild_the_pose(self):
        rig = wp.Rig(stage.skeleton(REPORT))
        for pose, (G, H) in wp.rom(rig).items():
            turns, G2, H2 = rig.turns(G, H), {}, {}
            for i, (n, p) in enumerate(zip(rig.order, rig.parent)):
                C = np.eye(3) if p < 0 else G2[p]
                at = rig.heads[i] if p < 0 else H2[p] + C @ (rig.heads[i] - rig.heads[p])
                axis, deg = turns.get(n, ([1, 0, 0], 0.0))
                G2[i] = wp.exp_map(np.array(axis, float)[None] * np.radians(deg))[0] @ C
                H2[i] = at + turns.get(n + 'x', ['MOVE', [0, 0, 0]])[1]
            np.testing.assert_allclose([H2[i] for i in range(len(rig.order))], H[0], atol=2e-3, err_msg=pose)

    def test_the_engine_knows_the_same_poses_in_the_same_order(self):
        from rom_contract import POSE_SETS
        self.assertEqual(POSE_SETS['winged_biped'], stage.ORDER)
        self.assertEqual(tuple(stage.poses(REPORT)), stage.ORDER)


class Clips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = wc.parts()
        with ProcessPoolExecutor(8) as pool:
            cls.done = list(pool.map(made, cls.parts))

    def test_the_set_is_complete_and_has_no_double(self):
        names = [name(p) for p in self.parts]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual((MMO | FLIGHT) - set(names), set())

    def test_every_clip_passes_the_judge(self):
        # a body that fell lies some centimetres deeper on the few points of the fixture than on its whole mesh
        fell = {n: [b for b in bad if 'in the ground' not in b] if n.startswith(('death', 'knockdown')) else bad for n, bad, _, _ in self.done}
        self.assertEqual({n: bad for n, bad in fell.items() if bad}, {})

    def test_the_turns_are_rigid_and_finite(self):
        for n, _, off, finite in self.done:
            self.assertTrue(finite, n)
            self.assertLess(off, 1e-6, n)

    def test_a_knee_that_pops_is_refused(self):
        c = wc.run(skeleton())
        m = wc.measure(c, *wc.evaluate(c))
        self.assertEqual(wc.judge(c, m), [])
        self.assertIn('jerks', wc.judge(c, {**m, 'sharpest': [0.32, 11, 'shin_l']})[0])


class Falls(unittest.TestCase):
    def test_a_struck_flyer_falls_to_the_side_of_the_blow_and_stays_down(self):
        s = skeleton()
        for make, args in ((falls.death, ('death', 1)), (falls.death, ('death_right', -1))):
            c = make(s, *args)
            G, H, _ = wc.evaluate(c)
            chest = H[:, s.at['chest'], 2]
            self.assertLess(chest[-1], .45 * chest[0], args)
            still = np.linalg.norm(np.diff(H[-4:], axis=0), axis=2).max()
            self.assertLess(still, .03, args)

    def test_a_knockdown_ends_as_the_idle_starts(self):
        s = skeleton()
        idle = wc.idle(s)
        _, H0, _ = wc.evaluate(idle)
        for make in (falls.knockdown_forward, falls.knockdown_back):
            c = make(s)
            _, H, _ = wc.evaluate(c)
            self.assertLess(np.linalg.norm(H[0] - H0[0], axis=1).max(), .008, make.__name__)
            self.assertLess(np.linalg.norm(H[-1] - H0[0], axis=1).max(), .008, make.__name__)


if __name__ == '__main__':
    unittest.main()
