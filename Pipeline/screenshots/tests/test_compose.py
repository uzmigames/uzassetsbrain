"""Tests of compose.py: Tools/mesh-venv/Scripts/python.exe -m unittest discover -s Pipeline/screenshots/tests
What needs the stones and props of a biome runs on the first creature here that has a Screenshots/scene.json and whose biome has its kit; without one it is left out."""
import copy
import json
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/screenshots'))
import compose   # noqa: E402

OUT = ROOT / '_tmp/test-compose.uzset'


def ready():
    """The first scene file that can be laid out on this machine, and its plan."""
    for file in sorted((ROOT / 'Creatures').glob('*/*/Screenshots/scene.json')):
        plan = json.loads(file.read_text(encoding='utf8'))
        if (ROOT / 'Environments' / plan['environment'] / 'Project/kit').is_dir():
            return file, plan
    return None, None


FILE, PLAN = ready()


class Packed(unittest.TestCase):
    def test_a_smooth_mesh_shares_its_corners_and_a_flat_one_does_not(self):
        v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], 'f4')
        for flat, count in (False, 4), (True, 6):
            m = compose.Mesh('floor', v, [[0, 1, 2, 3]])
            m.flat = flat
            m.values['heat'] = np.array([0, 1, 1, 0], 'f4')
            out, f = compose.packed(m, 'ember')
            self.assertEqual((len(out), f.shape), (count, (2, 3)))
            self.assertTrue((out['normal'][:, :3] == [0, 0, 32767]).all())
            self.assertEqual(out['a'][:, 0].tolist(), (out['at'][:, 0] * 255).tolist())      # the value goes with its corner


class Perch(unittest.TestCase):
    """A creature on a piece: a tick of three claws, 1 m up, on a floor that lies there."""

    def sketch(self):
        st = compose.Sketch.__new__(compose.Sketch)
        st.standing, st.wearer, st.stand = [], lambda who: None, lambda clip, frame: (clip, frame)
        return st

    def test_a_place_that_is_known_is_not_looked_for(self):
        st, known = self.sketch(), [[1, 0, 0, 2], [0, 1, 0, 3], [0, 0, 1, 4]]
        self.assertEqual(st.perch([], 'idle', 3, (0, 0, 0), (0, -1, 0), stands=known), ('idle', 3))
        self.assertEqual(st.standing, [known])

    def test_the_claws_find_the_piece(self):
        class Floor:
            matrix_world = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1], [0, 0, 0, 1]], float)

            class data:
                v = np.array([[-3, -3, 0], [3, -3, 0], [3, 3, 0], [-3, 3, 0]], 'f4')
                triangles = staticmethod(lambda: np.array([[0, 1, 2], [0, 2, 3]]))
        claws = np.array([[-.3, -.3, 0], [.3, -.3, 0], [0, .4, 0]])
        whole, st = np.concatenate([claws, claws + (0, 0, .5)]), self.sketch()
        was, compose.body_of = compose.body_of, lambda file, clip, frame: whole
        try:
            try:
                st.perch([Floor], 'idle', 0, (.2, 0, 1.2), (0, -1, 0), reach=.1, tries=20, sink=.004)
            except SystemExit as e:
                self.skipTest(f'the UzToolbox of this machine has no geometry.footing: {e}')
        finally:
            compose.body_of = was
        m = np.array(st.standing[0])
        stood = claws @ m[:, :3].T + m[:, 3]
        self.assertLess(abs(stood[:, 2] - .996).max(), 1e-4)
        self.assertLess(abs(m[:2, 3] - (.2, 0)).max(), .11)



class Example(unittest.TestCase):
    def test_the_example_is_a_plan(self):
        plan = compose.photograph.read_plan(ROOT / 'Pipeline/screenshots/examples/scene.json')
        named = {n for g in plan['pieces'].values() for n in g}
        for shot in plan['shots']:
            self.assertLessEqual(set(shot.get('moved', {})) | set(shot.get('without', [])), named | set(plan['pieces']))
            self.assertLessEqual({'camera', 'lights', 'creatures', 'name', 'title'}, set(shot))


@unittest.skipUnless(PLAN, 'no creature here has a set and a biome with its kit')
class Lava(unittest.TestCase):
    def test_the_sheet_of_melt_is_a_mesh_of_the_set(self):
        st = compose.Sketch(PLAN['environment'])
        sheet = st.lava(level=-.05, half=4., strength=1.5).data
        self.assertEqual((compose.set_parts.kind_of(sheet), len(sheet.v), st.melt), ('melt', 4, (1.5, -.05)))
        self.assertEqual(set(sheet.v[:, 2].tolist()), {np.float32(-.05).item()})


@unittest.skipUnless(PLAN, 'no creature here has a set and a biome with its kit')
class Set(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = compose.photograph.read_plan(FILE)
        cls.shot = copy.deepcopy(plan['shots'][0])
        OUT.parent.mkdir(exist_ok=True)
        try:
            compose.compose(plan, copy.deepcopy(cls.shot), OUT)
            cls.raw = OUT.read_bytes()
        finally:
            OUT.unlink(missing_ok=True)
        size = struct.unpack_from('<I', cls.raw, 8)[0]
        cls.head, cls.data = json.loads(cls.raw[12:12 + size]), cls.raw[12 + size:]

    def block(self, name, kind, width):
        at, size = self.head['blocks'][name]
        return np.frombuffer(self.data, kind, size // 4, at).reshape(-1, width)

    def test_the_file_is_whole(self):
        self.assertEqual(self.raw[:8], b'UZSET003')
        self.assertEqual((len(self.raw) - len(self.data)) % 16, 0)
        for at, size in self.head['blocks'].values():
            self.assertTrue(at % 16 == 0 and size and at + size <= len(self.data))
        for t in self.head['textures']:
            self.assertTrue((ROOT / t['file']).is_file(), t['file'])
        for m in self.head['meshes']:
            self.assertTrue('file' not in m or (ROOT / m['file']).is_file())
        self.assertTrue(np.isfinite(self.block('parts', '<f4', 16)).all())

    def test_no_piece_is_empty(self):
        pieces, of = self.head['pieces'], self.block('of', '<i4', 2)
        self.assertEqual(len(of), len(self.block('parts', '<f4', 16)))
        self.assertEqual(set(range(len(pieces))) - set(of[:, 1].tolist()), set())
        self.assertEqual(of[:, 0].max(), len(self.head['meshes']) - 1)

    def test_the_lamps_are_those_of_the_file(self):
        self.assertLessEqual(set(PLAN.get('lamps', {})), {lamp['name'] for lamp in self.head['lamps']})
        self.assertEqual(set(self.head['lights']), {k for k, v in {**PLAN.get('lights', {}), **self.shot['lights']}.items() if v})


if __name__ == '__main__':
    unittest.main()
