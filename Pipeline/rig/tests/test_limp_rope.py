"""limp_rope: a chain that is let go falls, keeps its bones, bends within its joints and lies on what is under it."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limp_rope  # noqa: E402

BONES, L = 8, 0.15


def rope(samples, lean=0.0, high=0.6):
    """One chain standing on a root high above the ground, leaning a little to +X."""
    way = np.array([np.sin(np.radians(lean)), 0.0, np.cos(np.radians(lean))])
    return np.tile(np.array([0.0, 0.0, high]) + np.outer(np.arange(BONES + 1) * L, way), (samples, 1, 1, 1))


def let_fall(samples=90, limp=1.0, body=None, **more):
    P = rope(samples, **more)
    length, radius = np.full((1, BONES), L), np.full((1, BONES + 1), 0.03)
    stiff = np.full((samples, 1, BONES), 3.0 if limp < 1 else 0.3)
    way = limp_rope.simulate(P, length, radius, stiff, np.full((samples, 1), limp), body, root=60.0)
    points = np.concatenate([P[:, :, :1], P[:, :, :1] + np.cumsum(way * L, 2)], 2)
    return way[:, 0], points[:, 0]


class LimpRope(unittest.TestCase):
    def test_a_limp_chain_comes_to_lie_on_the_ground(self):
        way, x = let_fall(lean=30.0)
        self.assertLess(x[-1, -3:, 2].max(), 0.10)                      # its end lies down
        self.assertGreater(x[:, 2:, 2].min(), 0.0)                      # and nothing goes through the ground
        self.assertLess(np.linalg.norm(x[-1] - x[-4], axis=1).max(), 0.02)     # it has come to rest
        bend = np.degrees(np.arccos(np.clip((way[:, 1:] * way[:, :-1]).sum(-1), -1, 1)))
        self.assertLess(bend.max(), 55.0)                               # no joint folds much past its limit (42)

    def test_a_chain_with_its_muscles_stands(self):
        _, x = let_fall(limp=0.0, lean=30.0)
        self.assertLess(np.linalg.norm(x[-1] - x[0], axis=1).max(), 0.02)

    def test_a_limp_chain_rests_on_the_body_under_it(self):
        g = np.arange(-0.6, 0.6, 0.03)
        slab = np.array([(a, b, 0.5) for a in g for b in g])            # a back, 10 cm under the root
        body = (np.tile(slab, (90, 1, 1)), np.tile([0.0, 0.0, 1.0], (90, len(slab), 1)))
        _, x = let_fall(lean=30.0, body=body)
        over = (np.abs(x[-1, 2:, 0]) < 0.55) & (np.abs(x[-1, 2:, 1]) < 0.55)
        self.assertTrue(over.any())
        self.assertGreater(x[-1, 2:, 2][over].min(), 0.5)


if __name__ == '__main__':
    unittest.main()
