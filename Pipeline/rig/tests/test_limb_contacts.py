"""limb_contacts.py: how deep a limb sits in the body, on closed boxes whose answer is known."""
import json
import pickle
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limb_contacts as lc


def box(low, high, step=0.05):
    """A closed box with a grid of vertices on every face: (V, T), facing out."""
    low, high = np.asarray(low, float), np.asarray(high, float)
    n = np.maximum(np.round((high - low) / step).astype(int), 1)
    index, V, T = {}, [], []

    def at(*ijk):
        if ijk not in index:
            index[ijk] = len(V)
            V.append(low + (high - low) * np.array(ijk) / n)
        return index[ijk]
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for end in (0, n[axis]):
            for i in range(n[u]):
                for j in range(n[v]):
                    quad = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        c = [0, 0, 0]
                        c[axis], c[u], c[v] = int(end), a, b
                        quad.append(at(*c))
                    quad = quad if end else quad[::-1]
                    T += [quad[:3], [quad[0], quad[2], quad[3]]]
    return np.array(V), np.array(T)


def creature(*parts):
    """Boxes (name, low, high) as one mesh: V, T, owner, {name: vertices}."""
    V, T, owner, of = [], [], [], {}
    for name, low, high in parts:
        v, t = box(low, high)
        first = sum(map(len, V))
        V.append(v), T.append(t + first), owner.extend([name] * len(v))
        of[name] = np.arange(first, first + len(v))
    return np.concatenate(V), np.concatenate(T), np.array(owner), of


@unittest.skipUnless(lc.LIBRARY.is_file(), 'uzasset_rig of UzToolbox is not built')
class LimbContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.V, cls.T, cls.owner, cls.of = creature(('body', (-0.3, -0.6, 0.5), (0.3, 0.6, 1.0)), ('skull', (-0.2, -1.1, 0.9), (0.2, -0.7, 1.2)),
                                                   ('arm_l', (0.4, -0.5, 0.0), (0.5, -0.4, 0.9)), ('arm_r', (-0.5, -0.5, 0.0), (-0.4, -0.4, 0.9)))
        cls.contacts = lc.Contacts(cls.V, cls.T, cls.owner, {'left': ['arm_l'], 'right': ['arm_r']}, {'trunk': ['body'], 'head': ['skull']})

    def moved(self, name, by):
        P = self.V.copy()
        P[self.of[name]] += by
        return P

    def test_the_rest_pose_has_nothing(self):
        self.assertEqual(self.contacts.enter(self.V), {})

    def test_a_limb_in_the_trunk_is_measured(self):
        found = self.contacts.enter(self.moved('arm_l', (-0.15, 0, 0)))      # 5 cm of the 10 cm thick arm are in
        self.assertEqual(set(found), {('left', 'trunk')})
        self.assertAlmostEqual(found['left', 'trunk'][0], 0.05, places=3)

    def test_a_limb_wholly_inside_is_found_where_nothing_crosses(self):
        V, T, owner, of = creature(('body', (-0.5, -0.5, 0), (0.5, 0.5, 1)), ('arm', (0.7, -0.1, 0.4), (0.9, 0.1, 0.6)))
        P = V.copy()
        P[of['arm']] -= (0.8, 0, 0)
        depth, _ = lc.Contacts(V, T, owner, {'limb': ['arm']}, {'trunk': ['body']}).enter(P)['limb', 'trunk']
        self.assertGreater(depth, 0.35)

    def test_the_head_and_the_other_limb_count_too(self):
        self.assertEqual(set(self.contacts.enter(self.moved('arm_l', (-0.3, -0.45, 0.25)))), {('left', 'head')})
        self.assertEqual(set(self.contacts.enter(self.moved('arm_l', (-0.85, 0, -0.45)))), {('left', 'right')})

    def test_what_the_rest_pose_has_is_no_fault(self):
        P = self.moved('arm_l', (-0.15, 0, 0))
        built_in = lc.Contacts(P, self.T, self.owner, {'left': ['arm_l'], 'right': ['arm_r']}, {'trunk': ['body'], 'head': ['skull']})
        self.assertEqual(built_in.enter(P), {})
        deeper = P.copy()
        deeper[self.of['arm_l']] -= (0.03, 0, 0)
        self.assertAlmostEqual(built_in.enter(deeper)['left', 'trunk'][0], 0.03, places=3)

    def test_a_corner_of_few_vertices_is_a_fold(self):
        P = self.V.copy()
        P[self.of['arm_l'][:lc.FEW - 1]] = (0.0, 0.0, 0.75)
        self.assertNotIn(('left', 'trunk'), self.contacts.enter(P))

    def test_a_paw_between_the_ribs_is_in_the_body(self):
        ribs = [(f'rib_{i}', (-0.3, y, 0.5), (0.3, y + 0.05, 1.0)) for i, y in enumerate((-0.5, 0.0, 0.5))]
        V, T, owner, of = creature(*ribs, ('arm', (0.5, 0.15, 0.6), (0.6, 0.3, 0.9)))
        cage = np.char.startswith(owner.astype(str), 'rib')
        P = V.copy()
        P[of['arm']] -= (0.4, 0, 0)                                          # it touches no rib
        args = V, T, owner, {'limb': ['arm']}, {'trunk': [r[0] for r in ribs]}
        self.assertEqual(lc.Contacts(*args).enter(P), {})
        found = lc.Contacts(*args, cage).enter(P)
        self.assertEqual(set(found), {('limb', 'cage')})
        self.assertGreater(found['limb', 'cage'][0], 0.09)

    def test_a_pose_and_its_mirror_image_read_the_same(self):
        P = self.moved('arm_l', (-0.15, 0.02, 0.01))
        mirror = np.array([-1, 1, 1])
        flipped = lc.Contacts(self.V * mirror, self.T[:, ::-1], self.owner, {'left': ['arm_l'], 'right': ['arm_r']}, {'trunk': ['body'], 'head': ['skull']})
        self.assertAlmostEqual(self.contacts.enter(P)['left', 'trunk'][0], flipped.enter(P * mirror)['left', 'trunk'][0], places=6)

    def test_a_skin_with_faces_turned_in_or_open_is_refused(self):
        args = self.owner, {'left': ['arm_l']}, {'trunk': ['body']}
        some = self.T.copy()
        some[::2] = some[::2, ::-1]
        for T in (some, self.T[:, ::-1], self.T[: len(self.T) // 2]):
            with self.assertRaises(ValueError):
                lc.Contacts(self.V, T, *args)

    def test_the_numbers_are_the_recorded_ones(self):
        """fixtures/limb_contacts.json: 16 poses answered by the Python version this library replaced."""
        cage = lc.Contacts(self.V, self.T, self.owner, {'left': ['arm_l'], 'right': ['arm_r']}, {'trunk': ['body'], 'head': ['skull']}, self.owner == 'body')
        rough = self.V + (np.arange(self.V.size) * 0.6180339887498949 % 1 - 0.5).reshape(self.V.shape) * 0.008       # no face stays flat
        for i, pose in enumerate(json.loads((Path(__file__).parent / 'fixtures/limb_contacts.json').read_text(encoding='utf8'))):
            P = rough.copy()
            for arm, place in pose['arms'].items():
                own = self.of[arm]
                P[own] = (P[own] - P[own].mean(0)) @ np.array(place['turn']) + place['to']
            found = (cage if pose['cage'] else self.contacts).depths(P)
            self.assertEqual(list(found), [(limb, part) for limb, part, _, _ in pose['inside']], i)
            for limb, part, verts, way in pose['inside']:
                np.testing.assert_array_equal(found[limb, part][0], verts)
                np.testing.assert_allclose(found[limb, part][1], way, rtol=0, atol=1e-9)

    def test_a_missing_library_says_how_to_build_it(self):
        lc.library.cache_clear()
        self.addCleanup(lc.library.cache_clear)
        with patch.object(lc, 'LIBRARY', Path(__file__).with_name('no_such.dll')), self.assertRaisesRegex(RuntimeError, '--target uzasset_rig'):
            lc.Contacts(self.V, self.T, self.owner, {'left': ['arm_l']}, {'trunk': ['body']})

    def test_it_can_be_sent_to_another_process(self):
        P = self.moved('arm_l', (-0.15, 0, 0))
        self.contacts.enter(P)
        self.assertEqual(set(pickle.loads(pickle.dumps(self.contacts)).enter(P)), {('left', 'trunk')})

    def test_a_pose_that_is_no_pose_is_refused(self):
        lost = self.V.copy()
        lost[3, 1] = np.nan
        for P in (lost, self.V[:-1]):
            with self.assertRaises(ValueError):
                self.contacts.depths(P)

    def test_bend_sees_a_change_of_shape_and_no_movement(self):
        V, _ = box((0, 0, 0), (0.1, 0.1, 1.0))
        c, s = np.cos(0.7), np.sin(0.7)
        moved = V @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + (1, 2, 3)
        bent = V + np.where(V[:, 2:] > 0.8, 0.05, 0) * (1, 0, 0)
        self.assertLess(lc.bend(moved, V, [np.arange(len(V))])[0], 1e-9)
        self.assertGreater(lc.bend(bent, V, [np.arange(len(V))])[0], 0.02)


if __name__ == '__main__':
    unittest.main()
