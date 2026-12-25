import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quadruped_hair  # noqa: E402


def horse(rng=np.random.default_rng(1)):
    """A point-cloud stand-in: head at -Y, a dorsal line with poll and withers peaks, four legs to the ground."""
    pts = []
    for y in np.linspace(-1.7, 1.0, 400):
        top = np.interp(y, [-1.7, -1.45, -1.0, -0.65, 0.2, 0.9, 1.0], [1.4, 1.8, 1.55, 1.6, 1.45, 1.3, 1.2])
        for z in np.linspace(top - 0.3, top, 8):
            pts.append((rng.uniform(-0.02, 0.02), y, z))
    for x in (-0.15, 0.15):
        for y in (-0.75, 0.75):
            for z in np.linspace(0, 1.1, 60):
                pts.append((x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.04, 0.04), z))
    for t in np.linspace(0, 1, 120):                                       # the tail chain, falling behind the croup
        pts.append((rng.uniform(-0.01, 0.01), 1.0 + 0.15 * t, 1.22 - 0.5 * t ** 1.5))
    pts.append((0, -1.45, 1.88))
    return np.array(pts)


class HairCase(unittest.TestCase):
    def test_landmarks_follow_the_dorsal_line_and_the_hooves(self):
        lm = quadruped_hair.landmarks(horse())
        self.assertAlmostEqual(lm['poll'][1], -1.45, delta=0.05)
        self.assertAlmostEqual(lm['withers'][1], -0.65, delta=0.06)
        self.assertTrue(0.2 < lm['dock'][1] <= 1.05 and lm['dock'][2] > 1.15)
        chain = np.array(lm['tail_chain'])
        self.assertTrue(len(chain) and np.all(chain[:, 1] > 0.2) and chain[:, 2].min() < lm['dock'][2] - 0.1)
        self.assertEqual(len(lm['fetlocks']), 4)
        self.assertEqual(len(lm['fetlock_backs']), 4)
        self.assertEqual(len(lm['fetlock_surfaces']), 4)
        self.assertTrue(all(w > 0 for _, w in lm['neck_width']))
        self.assertEqual({(np.sign(f[0]), np.sign(f[1])) for f in lm['fetlocks']}, {(-1, -1), (-1, 1), (1, -1), (1, 1)})

    def test_strands_hang_down_and_the_mane_falls_to_the_chosen_side(self):
        lm = quadruped_hair.landmarks(horse())
        for side in (1, -1):
            groups = quadruped_hair.strands(lm, side=side)
            self.assertEqual({k: len(v) for k, v in groups.items()}, {'mane': 1200, 'forelock': 60, 'tail': 840, 'feathering': 280})
            mane = np.array(groups['mane'])
            self.assertTrue(np.all(mane[:, -1, 0] * side > 0) and np.all(mane[:, 0, 0] * side > 0))   # roots and tips on that side
            for lines in groups.values():
                lines = np.array(lines)
                self.assertEqual(lines.shape[1:], (quadruped_hair.POINTS, 3))
                self.assertTrue(np.all(lines[:, -1, 2] < lines[:, 0, 2]))
                self.assertTrue(np.all(lines[:, :, 2] > -0.01))
        again = quadruped_hair.strands(lm, side=1)
        self.assertTrue(np.array_equal(np.array(again['tail']), np.array(quadruped_hair.strands(lm, side=1)['tail'])))

    def test_cards_are_tapered_ribbons_on_atlas_columns(self):
        lm = quadruped_hair.landmarks(horse())
        cards = quadruped_hair.cards(lm, side=1)
        self.assertGreater(len(cards), 100)
        for verts, quads, uvs, group in cards:
            n = quadruped_hair.POINTS
            self.assertEqual((verts.shape, len(quads), uvs.shape), ((2 * n, 3), n - 1, (2 * n, 2)))
            width = np.linalg.norm(verts[:n] - verts[n:], axis=1)
            self.assertLess(width[0], width.max())          # a narrow root, no square card start
            self.assertLess(width[-1], width.max())
            self.assertTrue(np.all((uvs >= 0) & (uvs <= 1)))
            self.assertEqual(int(uvs[0, 0] * 8), int(uvs[n, 0] * 8))
            self.assertEqual((uvs[0, 1], uvs[n - 1, 1]), (1.0, 0.0))

    def test_mane_clears_the_neck_bone_and_the_tail_tapers(self):
        lm = quadruped_hair.landmarks(horse())
        groups = quadruped_hair.strands(lm, side=1)
        neck = np.array(lm['neck_width'])
        for line in groups['mane']:
            clear = np.interp(line[0, 1], neck[:, 0], neck[:, 1])
            self.assertGreater(line[-1, 0], clear)          # the falling part hangs outside the bone
        tail = np.array(groups['tail'])
        spread = lambda k: np.ptp(tail[:, k, 0])
        self.assertLess(spread(-1), spread(quadruped_hair.POINTS // 3))   # wide a third down, narrow at the tip

    def test_fetlock_tufts_root_on_measured_surface_points(self):
        v = horse()
        lm = quadruped_hair.landmarks(v)
        roots = np.array([line[0] for line in quadruped_hair.strands(lm, side=1)['feathering']])
        nearest = np.min(np.linalg.norm(roots[:, None, :] - v[None, :, :], axis=2), axis=1)
        self.assertLess(float(nearest.max()), 0.025)        # within the 8 mm offset plus the strand jitter of a point

    def test_a_cut_card_keeps_its_atlas_tip(self):
        n = 11
        v = np.linspace(1, 0, n)
        cu = np.concatenate([np.stack([np.full(n, 0.2), v], 1), np.stack([np.full(n, 0.3), v], 1)])
        idx = list(range(6)) + list(range(n, n + 6))                     # cut to 6 points: old tip V 0.5
        out = quadruped_hair.tip_uv(cu[idx])
        for edge in (out[:6], out[6:]):
            self.assertEqual((edge[0, 1], edge[-1, 1]), (1.0, 0.0))
            self.assertTrue(np.all(np.diff(edge[:, 1]) < 0))
        self.assertTrue(np.array_equal(out[:, 0], cu[idx][:, 0]))      # U unchanged
        self.assertTrue(np.array_equal(quadruped_hair.tip_uv(cu), cu))  # an uncut card is untouched
        self.assertTrue(np.allclose(quadruped_hair.tip_uv(out), out))   # cutting again keeps root 1 .. tip 0

    def test_missing_hoof_cluster_is_refused(self):
        v = horse()
        with self.assertRaises(ValueError):
            quadruped_hair.landmarks(v[~((v[:, 0] > 0) & (v[:, 1] > 0) & (v[:, 2] < 0.2))])


if __name__ == '__main__':
    unittest.main()
