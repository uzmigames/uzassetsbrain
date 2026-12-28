"""mesh_check over a sound ball and over every fault planted in it."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mesh_check  # noqa: E402


def ball(rings=12, sides=16, radius=0.1, at=(0.3, 0.2, 1.0)):
    turn, down = np.arange(sides) * 2 * np.pi / sides, np.arange(1, rings) * np.pi / rings
    points = [(0, 0, 1)] + [(np.sin(d) * np.cos(a), np.sin(d) * np.sin(a), np.cos(d)) for d in down for a in turn] + [(0, 0, -1)]
    last, triangles = len(points) - 1, []
    for i in range(sides):
        j = (i + 1) % sides
        triangles += [(0, 1 + i, 1 + j), (last, last - sides + j, last - sides + i)]
        for r in range(rings - 2):
            a, b, c, d = 1 + r * sides + i, 1 + r * sides + j, 1 + (r + 1) * sides + i, 1 + (r + 1) * sides + j
            triangles += [(a, c, d), (a, d, b)]
    return np.array(points) * radius + at, np.array(triangles)


class MeshCheck(unittest.TestCase):
    def setUp(self):
        self.points, self.triangles = ball()
        self.high = ball(40, 60)

    def found(self, points=None, triangles=None):
        """What is not zero, without the one piece of a sound ball."""
        got = mesh_check.checked(self.points if points is None else points, self.triangles if triangles is None else triangles, self.high)
        return {k: v for k, v in got.items() if v and (k, v) != ('pieces', 1)}

    def test_a_sound_ball_has_no_fault(self):
        self.assertEqual(self.found(), {})

    def test_one_turned_face_is_wound_against_its_three_neighbours(self):
        self.triangles[40] = self.triangles[40][::-1]
        got = self.found()
        self.assertGreater(got.pop('turned_share'), 0)
        self.assertEqual(got, {'inconsistent_winding_edges': 3, 'faults': 3})

    def test_a_ball_inside_out_is_told_by_its_volume_and_by_the_high(self):
        self.assertEqual(self.found(triangles=self.triangles[:, ::-1]), {'pieces_inside_out': 1, 'turned_share': 1.0})

    def test_an_open_piece_inside_out_is_told_by_the_high(self):
        self.assertEqual(self.found(triangles=self.triangles[1:, ::-1]), {'border_edges': 3, 'turned_share': 1.0})

    def test_a_doubled_face_lies_on_edges_of_three(self):
        self.assertEqual(self.found(triangles=np.r_[self.triangles, self.triangles[40:41]]), {'doubled_faces': 1, 'non_manifold_edges': 3, 'faults': 4})

    def test_a_fin_on_an_edge_is_non_manifold(self):
        got = self.found(np.r_[self.points, [self.points[1] * 1.1]], np.r_[self.triangles, [(1, 2, len(self.points))]])
        self.assertEqual((got['non_manifold_edges'], got['border_edges']), (1, 2))

    def test_a_face_drawn_to_a_line_has_no_area(self):
        a, b, c = self.triangles[40]
        self.points[c] = (self.points[a] + self.points[b]) / 2
        self.assertGreaterEqual(self.found()['zero_area_faces'], 1)

    def test_two_balls_on_one_point_are_counted_and_no_fault(self):
        other = self.triangles + len(self.points)
        other[other == len(self.points)] = 0
        got = self.found(np.r_[self.points, 2 * self.points[0] - self.points], np.r_[self.triangles, other])
        self.assertEqual((got['points_of_several_fans'], 'faults' in got), (1, False))


if __name__ == '__main__':
    unittest.main()
