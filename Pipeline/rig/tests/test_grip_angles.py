import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grip_angles as g  # noqa: E402


class GripAngles(unittest.TestCase):
    def test_table_and_between(self):
        self.assertEqual(g.angles_at(60), g.CT[60])
        self.assertAlmostEqual(g.angles_at(35)['index'][0], (65.6 + 39.7) / 2)
        self.assertEqual(g.angles_at(500), g.angles_at(120))
        self.assertAlmostEqual(g.angles_for(.046)[1], 30)
        self.assertAlmostEqual(g.angles_for(.046, bare_bone=False)[1], 46)

    def test_turns_bring_the_finger_to_the_angles(self):
        """A finger that is bent at rest: after the turns the angle between its bones is the one of the table."""
        rest, at = {}, g.turn_x(20)
        for name, bend in (('index_metacarpal_l', 0), ('index_01_l', 12), ('index_02_l', 25), ('index_03_l', -5)):
            step = np.eye(4)
            step[1, 3] = .03
            at = at @ step @ g.turn_x(bend)
            rest[name] = at
        self.assertAlmostEqual(g.rest_flexion(rest['index_02_l'], rest['index_01_l']), 25)
        wanted = {'index': (40., 50., 30.)}
        turns = g.local_turns(rest, 'l', wanted)
        posed = {'index_metacarpal_l': rest['index_metacarpal_l']}
        names = list(rest)
        for parent, child in zip(names, names[1:]):
            posed[child] = posed[parent] @ np.linalg.inv(rest[parent]) @ rest[child] @ turns[child]
        for parent, child, angle in zip(names, names[1:], wanted['index']):
            self.assertAlmostEqual(g.rest_flexion(posed[child], posed[parent]), angle)

    def test_axis_of_a_known_cylinder(self):
        turn = np.linspace(0, 1.5 * np.pi, 60)
        centre, r = np.array([.1, .2, 1.]), .02
        ring = centre + np.stack([r * np.cos(turn), np.zeros(60), r * np.sin(turn)], 1)
        found, miss = g.fit_axis(np.split(ring, 4), (0, 1, 0), r - .0003, centre + (.004, 0, -.006), span=.01)
        self.assertLess(np.linalg.norm((found - centre)[[0, 2]]), .001)
        self.assertLess(miss, .001)
        with self.assertRaises(ValueError):
            g.fit_axis([ring], (0, 1, 0), .2, centre, span=.004)


if __name__ == '__main__':
    unittest.main()
