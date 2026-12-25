"""The light copy of a delivered prop in the map scenes of UzCatalog: the shape is kept, the hard edges stay hard, the relief follows the normals of the copy."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import props_scene  # noqa: E402


def board(steps, bend=0.):
    """A board 2 m long, 20 cm wide and 5 cm thick, `steps` pieces long, its middle lifted by `bend`."""
    x = np.linspace(0, 2, steps + 1)
    ring = np.array([(-.1, 0), (.1, 0), (.1, .05), (-.1, .05)])
    v = np.array([(a, y, z + bend * np.sin(np.pi * a / 2)) for a in x for y, z in ring])
    f = []
    for i in range(steps):
        for k in range(4):
            a, b, c, d = 4 * i + k, 4 * i + (k + 1) % 4, 4 * i + 4 + (k + 1) % 4, 4 * i + 4 + k
            f += [(a, b, c), (a, c, d)]
    return v, np.array([(a, c, b) for a, b, c in f])


class Levels(dict):
    files = property(lambda self: list(self))


class LightCopyCase(unittest.TestCase):
    def test_the_lightest_level_that_keeps_the_shape_is_taken(self):
        levels = Levels()
        for n, (steps, bend) in enumerate(((40, 0), (10, 0), (4, .08))):   # the last one lies up to 8 cm off
            levels[f'co{n}'], levels[f'tri{n}'] = board(steps, bend)
        self.assertEqual(props_scene.lightest(levels), '1')
        levels['co1'], levels['tri1'] = board(10, .08)
        self.assertEqual(props_scene.lightest(levels), '0')

    def test_a_hard_edge_stays_hard_and_a_soft_one_soft(self):
        v, f = board(4)
        at, n, uv, faces = props_scene.creased(v, np.zeros((len(v), 2)), f)
        a, b, c = (at[faces[:, k]] for k in range(3))
        flat = np.cross(b - a, c - a)
        flat /= np.linalg.norm(flat, axis=1, keepdims=True)
        np.testing.assert_allclose(at[faces], v[f])                                             # the same triangles in the same order
        np.testing.assert_allclose(n[faces], np.repeat(flat[:, None], 3, axis=1), atol=1e-4)    # no normal leans over the edge of the board
        self.assertEqual(len(uv), len(at))
        lean = np.radians(20)
        v = np.array([(0, 0, 0), (0, 1, 0), (-1, 0, 0), (np.cos(lean), 0, np.sin(lean))])       # two faces 20 degrees apart meet in the first two points
        at, n, _uv, faces = props_scene.creased(v, np.zeros((4, 2)), np.array([(0, 1, 2), (0, 3, 1)]))
        self.assertEqual(len(at), 4)                                                            # shared, not split
        np.testing.assert_allclose(n[faces[0, 0]], n[faces[1, 0]])


if __name__ == '__main__':
    unittest.main()
