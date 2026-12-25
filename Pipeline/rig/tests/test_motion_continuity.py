"""motion_continuity: a jerk, a freeze and a slide are found where they are, and a clean movement passes."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion_continuity as m  # noqa: E402

N = 60


def swing(phase=0.0, size=0.3, frames=N, height=1.0):
    """One joint that swings along x once per loop, the first frame repeated at the end; and one that swings behind it."""
    w = 2 * np.pi * np.arange(frames + 1) / frames + phase
    return np.stack([np.stack([size * np.sin(w - late), 0 * w, height + 0 * w], -1) for late in (0.0, 0.6)], 1)


class MotionContinuity(unittest.TestCase):
    def test_a_smooth_swing_has_no_jolt(self):
        self.assertEqual(m.jolts(swing(), ['a', 'b']), [])

    def test_a_pose_that_jumps_is_found_at_its_frame(self):
        H = swing()
        H[30:, 1, 0] += 0.08                                        # a glued clip: the joint is elsewhere from one frame to the next
        frame, joint, change, times = m.jolts(H, ['a', 'b'])[0]
        self.assertEqual(joint, 'b')
        self.assertLessEqual(abs(frame - 30), 1)
        self.assertGreater(change, 2.0)

    def test_a_held_pose_is_a_freeze(self):
        H = swing()
        H[20:40] = H[20]
        self.assertEqual(m.freeze(H)[0], 19)
        self.assertEqual(m.freeze(swing())[0], 0)

    def test_slip_counts_planted_frames_only(self):
        P = np.zeros((10, 3))
        P[5:, 0] = 0.02
        on = np.ones(10, bool)
        self.assertAlmostEqual(m.slip(P, on), 2.0)
        on[5] = False
        self.assertAlmostEqual(m.slip(P, on), 0.0)

    def test_the_quintic_leaves_with_the_speed_it_has_and_ends_at_rest(self):
        t = np.linspace(0, 0.3, 601)
        x = m.quintic(np.array(0.2), np.array(-0.5), t, 0.3)
        self.assertAlmostEqual(float(x[0]), 0.2)
        self.assertAlmostEqual(float((x[1] - x[0]) / t[1]), -0.5, places=1)
        self.assertAlmostEqual(float(x[-1]), 0.0, places=6)
        self.assertLess(abs(float(x[-1] - x[-2]) / t[1]), 1e-3)

    def test_inertia_hands_over_without_the_jump_of_a_cut(self):
        A, B = swing(), swing(phase=2.4)
        cut = m.handover(A, 10, B, 0, 0.034, 'fade')['jump']
        soft = m.handover(A, 10, B, 0, 0.3, 'inertial')
        self.assertLess(soft['jump'], 0.5 * cut)
        self.assertLess(m.handover(A, 10, B, 0, 0.6, 'inertial')['jump'], soft['jump'])   # more time, softer

    def test_a_paw_carried_over_the_ground_is_seen(self):
        A, B = np.zeros((N + 1, 1, 3)), np.zeros((N + 1, 1, 3))
        B[:, 0, 1] = 0.20                                           # both stand, 20 cm apart: a blend drags the paw there
        self.assertAlmostEqual(m.handover(A, 0, B, 0, 0.2, 'inertial', feet=[0])['slide_cm'], 20.0, delta=0.5)

    def test_a_join_is_measured_in_pose_and_in_speed(self):
        loop = swing()
        tail = np.concatenate([loop[20:], loop[1:11]])              # a clip that leaves the loop at 20 and meets it at 10
        gap, over, _ = m.join(tail, 'start', loop, 20)
        self.assertLess(max(gap, over), 1e-9)
        self.assertLess(max(m.join(tail, 'end', loop, 10)[:2]), 1e-9)
        late = tail.copy()
        late[1:, 1, 0] += 0.05                                      # the same pose, but the movement does not go on
        gap, over, joint = m.join(late, 'start', loop, 20)
        self.assertLess(gap, 1e-9)
        self.assertEqual(joint, 1)
        self.assertGreater(over, 1.0)


def walker(speed=1.2, reach=0.2, frames=30):
    """A pelvis with one leg that swings under it: (Body, track of a loop), and a track of the same standing."""
    body = m.Body(['root', 'pelvis', 'paw'], [-1, 0, 1], [[0, 0, 0], [0, 0, 1.0], [0, 0, 0.05]])
    w = 2 * np.pi * np.arange(frames + 1) / frames
    turn = np.zeros((frames + 1, 3, 3))
    turn[:, 1, 0] = reach * np.sin(w)
    still = np.zeros_like(turn)
    return body, (m.qexp(turn), np.zeros((frames + 1, 3))), (m.qexp(still), np.zeros((frames + 1, 3)))


class Passage(unittest.TestCase):
    def setUp(self):
        self.body, self.going, self.still = walker()
        self.at = lambda track: lambda t: m.sample(track, t)
        self.here = lambda t: np.zeros((len(t), 3))

    def run_it(self, a, b, mode, seconds=0.3, place=None):
        return m.passage(self.body, self.at(a), self.at(b), place or self.here, [2], 0.05, seconds, mode)

    def test_the_same_movement_goes_through_untouched(self):
        for mode in ('fade', 'none'):
            r = self.run_it(self.going, self.going, mode)
            self.assertLessEqual(r['jump'], r['usual'] + 1e-3, mode)
        fastest = 0.95 * 0.2 * 2 * np.pi                            # m/s of the paw; the engine's inertia holds it back for a frame
        self.assertLess(self.run_it(self.going, self.going, 'inertial')['jump'], 0.6 * fastest)

    def test_a_blend_is_softer_than_a_cut(self):
        ahead = lambda t: m.sample(self.going, t + 0.3)
        cut = m.passage(self.body, ahead, self.at(self.still), self.here, [2], 0.05, 0.0, 'none')['jump']
        for mode in ('inertial', 'dead'):
            soft = m.passage(self.body, ahead, self.at(self.still), self.here, [2], 0.05, 0.3, mode)
            self.assertLess(soft['jump'], 0.5 * cut, mode)
            np.testing.assert_allclose(soft['H'][-1], self.body.joints(*m.sample(self.still, np.zeros(1)))[0], atol=1e-6)

    def test_every_bone_may_carry_its_own_move(self):
        turn, move = self.going
        each = np.zeros((len(turn), 3, 3))
        np.testing.assert_allclose(self.body.joints(turn, each), self.body.joints(turn, move), atol=1e-12)
        each[:, 2, 2] = 0.1                                         # only the paw is drawn out, along its own leg
        apart = self.body.joints(turn, each) - self.body.joints(turn, move)
        self.assertLess(np.abs(apart[:, :2]).max(), 1e-12)
        np.testing.assert_allclose(np.linalg.norm(apart[:, 2], axis=1), 0.1, atol=1e-9)
        half = m.mix([(turn, each), (turn, 0 * each)], [0.5, 0.5])[1]
        np.testing.assert_allclose(half, each / 2)

    def test_a_paw_that_stands_while_the_actor_goes_slides(self):
        go = lambda t: np.stack([0 * t, -1.0 * t, 0 * t], -1)
        self.assertGreater(self.run_it(self.still, self.still, 'fade', place=go)['slide_cm'], 70)
        self.assertEqual(self.run_it(self.still, self.still, 'fade')['slide_cm'], 0.0)


if __name__ == '__main__':
    unittest.main()
