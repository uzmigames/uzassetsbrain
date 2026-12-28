"""levels.py: the levels of detail of a piece right after its low. Run: python -m unittest discover -s Pipeline/creature/tests"""
import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'Tools/uv-relax-lib'))  # numba with the NumPy it wants, before NumPy itself
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import levels  # noqa: E402

WORK = HERE.parents[3] / '_tmp/test-levels'


def ball(rows=16, around=32):
    """Points, triangles and UV corners of a ball of .1 m, open along one seam."""
    v, u = np.meshgrid(np.linspace(.02, .98, rows), np.linspace(0, 1, around + 1), indexing='ij')
    co = .1 * np.stack([np.sin(np.pi * v) * np.cos(2 * np.pi * u), np.sin(np.pi * v) * np.sin(2 * np.pi * u), np.cos(np.pi * v)], -1)
    co[:, -1] = co[:, 0]
    a = (np.arange(rows - 1)[:, None] * (around + 1) + np.arange(around)).ravel()
    tri = np.concatenate([np.c_[a, a + around + 1, a + around + 2], np.c_[a, a + around + 2, a + 1]])
    return co.reshape(-1, 3), tri, np.stack([u, v], -1).reshape(-1, 2)[tri]


def low(folder):
    """Two balls, .5 m apart, in the format of the packed low, and weights with helper bones."""
    co, tri, uv = ball()
    two, twice = np.r_[co, co + [.5, 0, 0]], np.r_[tri, tri + len(co)]
    np.savez(folder / 'packed.npz', co=two, tri=twice, uv=np.r_[uv * .45, uv * .45 + .5], part=np.repeat([0, 1], len(tri)), names=np.array(['Strap', 'Buckle']))
    n = len(two)
    joints, helpers = np.zeros((n, 4), 'u2'), np.zeros((n, 4), 'u2')
    joints[:, 0], helpers[:, 0] = 1, 4                         # helper bones count on after the three bones of the skeleton
    np.savez(folder / 'weights.npz', points=two, joints=joints, weights=np.tile([.25, 0, 0, 0], (n, 1)), bones=np.array(['a', 'b', 'c']),
             helper_joints=helpers, helper_weights=np.tile([.75, 0, 0, 0], (n, 1)), helper_names=np.array(['h', 'i']))
    return twice


class Levels(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(WORK, ignore_errors=True)
        WORK.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(WORK, ignore_errors=True)

    def test_helper_bones_count_on_after_the_skeleton(self):
        low(WORK)
        points, dense = levels.read_weights(WORK / 'weights.npz', levels.read_low(WORK / 'packed.npz'))
        self.assertEqual(dense.shape[1], 5)
        np.testing.assert_allclose(dense[0], [0, .25, 0, 0, .75])

    @unittest.skipUnless(levels.TOOLBOX.is_file(), 'UzAsset3D is not built')
    def test_every_corner_is_one_of_the_low_and_no_part_is_lost(self):
        total = len(low(WORK))
        report = levels.make(WORK / 'packed.npz', WORK / 'out', WORK / 'weights.npz')
        fine = levels.read_low(WORK / 'packed.npz')
        have = {tuple(q) for q in np.c_[fine['at'].reshape(-1, 3), fine['uv'].reshape(-1, 2)].tolist()}
        for row, ratio in zip(report['levels'], (.5, .25, .125)):
            with np.load(WORK / f'out/lod{row["level"]}.npz') as z:
                self.assertLessEqual({tuple(q) for q in np.c_[z['at'].reshape(-1, 3), z['uv'].reshape(-1, 2)].tolist()}, have)
                self.assertEqual(set(z['part'].tolist()), {0, 1})
                self.assertLessEqual(len(z['at']), 1.1 * levels.MORE[-1] * total * ratio)
        self.assertEqual(json.loads((WORK / 'out/levels.json').read_text(encoding='utf-8'))['lod0']['parts'], 2)
        self.assertEqual([], list((WORK / 'out').glob('work*')))

    def test_a_kept_part_stays_whole(self):
        if not levels.TOOLBOX.is_file():
            self.skipTest('UzAsset3D is not built')
        total = len(low(WORK))
        levels.make(WORK / 'packed.npz', WORK / 'out', ratios=(.75,), keep=('Buckle',))
        with np.load(WORK / 'out/lod1.npz') as z:
            self.assertEqual(int((z['part'] == 1).sum()), total // 2)
            self.assertLess(int((z['part'] == 0).sum()), total // 2)

    def test_hair_keeps_a_share_of_each_kind_and_its_sides(self):
        rows = 9
        one = np.stack([np.repeat(np.linspace(0, 1, rows), 2), np.tile([0, .01], rows), np.zeros(2 * rows)], 1)
        a = 2 * np.arange(rows - 1)[:, None]
        tri = np.concatenate([a + [0, 1, 3], a + [0, 3, 2]])
        co = np.concatenate([one + [0, k, 0] for k in range(40)])
        kind = np.repeat([0, 1], [30, 10])
        index, moved, faces = levels.thinned(co, np.concatenate([tri + 2 * rows * k for k in range(40)]), .5, .5, 2., kind)
        cards = np.unique(index // (2 * rows))
        self.assertEqual([int((kind[cards] == k).sum()) for k in (0, 1)], [15, 5])
        turn = lambda p, t: np.sign(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])[:, 2])
        self.assertEqual(set(turn(moved, faces)), set(turn(co, tri)))
        self.assertAlmostEqual(float(np.ptp(moved[:2, 1])), .02)

    def test_a_root_made_wider_takes_the_weights_of_the_skin_it_stands_on(self):
        one = np.stack([np.repeat([0., 1, 2], 2), np.tile([0, .01], 3), np.zeros(6)], 1)
        tri = np.concatenate([np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4]]) + 6 * k for k in range(6)])
        co = np.concatenate([one + [0, .012 * k, 0] for k in range(6)])
        own, first = levels.strips(tri, len(co))
        where = np.repeat([0, 1], 3)
        index, moved, _ = levels.thinned(co, tri, 1., 1., 4.)
        like = levels.rooted(co, own, first, where, index, moved)
        root = index % 6 < 2
        np.testing.assert_array_equal(like[~root], index[~root])
        self.assertEqual(set((like[root] % 6).tolist()), {0, 1})
        np.testing.assert_array_equal(where[own[like]], where[own[index]])
        self.assertLess(np.abs(co[like[root]] - moved[root]).max(), np.abs(co[index[root]] - moved[root]).max() + 1e-9)
        self.assertGreater(int((like[root] != index[root]).sum()), 6)

    def worn(self, uvs, off=0., looks=1.):
        """One mesh of a square per UV set, .5 m apart, each a primitive; the level is one triangle of each with the UVs of the low."""
        sys.path.insert(0, str(levels.ROOT / 'Pipeline/panel'))
        import hair_mesh
        doc = {'accessors': [], 'bufferViews': [], 'buffers': [{'byteLength': 0}]}
        put, square, tri, made = hair_mesh.Adder(doc, bytearray()), np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0.]]) * .1, np.array([[0, 1, 2], [0, 2, 3]]), []
        for k, uv in enumerate(uvs):
            at = {'POSITION': (square + [.5 * k, 0, 0], 'VEC3'), 'NORMAL': (np.tile([0, 0, looks], (4, 1)), 'VEC3'), 'TEXCOORD_0': (np.asarray(uv, float), 'VEC2')}
            made.append({'material': k, 'attributes': {n: put.accessor(v.astype('<f4'), t, 5126) for n, (v, t) in at.items()}, 'indices': put.accessor(tri.astype('<u4').ravel(), 'SCALAR', 5125, index=True)})
        low = square[:, :2] * 4
        of = np.stack([(square + [.5 * k, 0, off])[tri[0]] for k in range(len(uvs))])
        np.savez(WORK / 'lod1.npz', at=of, of=of, uv=np.stack([low[tri[0]]] * len(uvs)), up='y')
        mesh = levels.levelled(doc, put.blob, put, {'primitives': made}, WORK / 'lod1.npz')
        self.normals = np.concatenate([hair_mesh.values(doc, put.blob, p['attributes']['NORMAL']) for p in mesh['primitives']])
        return low, [(p['material'], hair_mesh.values(doc, put.blob, p['attributes']['TEXCOORD_0'])) for p in mesh['primitives']]

    def test_a_piece_worn_with_other_uvs_than_its_low_gets_its_level(self):
        low = np.array([[0, 0], [.4, 0], [.4, .4], [0, .4]])
        own, out = self.worn([low, low + [0, .5], low * 3 + 7])
        self.assertEqual([m for m, _ in out], [0, 1, 2])
        for (_, got), want in zip(out, (low, low + [0, .5], low * 3 + 7)):       # what is drawn keeps the UV it is worn with
            np.testing.assert_allclose(got, want[:3], atol=1e-6)

    def test_a_level_of_another_low_is_refused(self):
        with self.assertRaises(SystemExit):
            self.worn([np.zeros((4, 2))], off=.003)

    def test_cards_whose_normals_look_against_their_winding_keep_them(self):
        for looks in (1., -1.):
            self.worn([np.zeros((4, 2))], looks=looks)
            np.testing.assert_allclose(self.normals, np.tile([0, 0, looks], (3, 1)), atol=1e-6)

    def test_hair_with_a_closed_tip_drawn_from_both_sides(self):
        one = [[0, 1, 2], [2, 1, 3], [2, 3, 4]]                # the last point is of no triangle
        tri = np.concatenate([np.array(one) + 6 * k for k in range(4)])
        co = np.concatenate([np.stack([np.repeat([0, 1., 2], 2), np.tile([0, .01], 3) + k, np.zeros(6)], 1) for k in range(4)])
        tri = np.concatenate([tri, tri[:, ::-1]])
        self.assertEqual(len(levels.strips(tri, len(co))[1]), 4)
        index, moved, faces = levels.thinned(co, tri, .5, 1., 1.)
        turn = np.cross(moved[faces[:, 1]] - moved[faces[:, 0]], moved[faces[:, 2]] - moved[faces[:, 0]])[:, 2]
        self.assertEqual((len(index), int((turn > 0).sum()), int((turn < 0).sum())), (12, 8, 8))


if __name__ == '__main__':
    unittest.main()
