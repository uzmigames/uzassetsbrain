"""construction_counts.py: fingers, horns and straps counted by levels. Run: python -m unittest discover -s Pipeline/qa/tests"""
import contextlib
import io
import json
import re
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene'), str(HERE.parents[3])]
import construction_counts as cc  # noqa: E402
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

# a block of 0.1 x 0.1 x 0.2 m, and two of them 0.3 m apart
CO = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float) / 10
TRI = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
SQUARES = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
TWO, TWICE = np.r_[CO, CO + [.3, 0, 0]], np.r_[TRI, TRI + 8]


def blocks(*boxes):
    """Boxes (low corner, high corner) as one mesh."""
    return np.concatenate([np.array(lo) + CO * [10, 10, 5] * (np.array(hi) - lo) for lo, hi in boxes]), np.concatenate([TRI + 8 * i for i in range(len(boxes))])


FINGERS = [((.02 * i, 0, 0), (.02 * i + .015, .015, .1)) for i in range(5)]
PALM = ((0, 0, .1), (.1, .02, .2))


def sections_of(counted):
    return [s['sections'] for s in counted['slices']]


class Counting(unittest.TestCase):
    def test_the_heights_are_those_of_the_old_script(self):
        """check_low.py still reads them there."""
        old = (HERE.parents[2] / 'archive/blender/qa/construction_counts_blender.py').read_text(encoding='utf-8')
        self.assertEqual(cc.FRACTIONS, tuple(map(float, re.search(r'^COUNT_FRACTIONS = \((.*)\)', old, re.M).group(1).split(','))))

    def test_two_blocks_are_two_parts_and_two_sections(self):
        c = cc.counts(TWO, TWICE)
        self.assertEqual(c['connected_parts'], 2)
        for s in c['slices']:
            self.assertEqual((s['sections'], s['perimeters_mm'], s['z_m']), (2, [400., 400.], round(.2 * s['fraction'], 4)))
            self.assertTrue(-1e-9 <= s['centres_x_m'][0] <= .1 and .3 <= s['centres_x_m'][1] <= .4)

    def test_a_level_through_points_and_a_crumb(self):
        height = TWO[:, 2][TWICE]
        self.assertEqual(len(cc.sections(TWO, TWICE, height.min(1), height.max(1), 0.)), 2)      # the level of the lowest points
        small = CO * .001
        height = small[:, 2][TRI]
        self.assertEqual(cc.sections(small, TRI, height.min(1), height.max(1), 1e-4), [])
        self.assertEqual(cc.sections(CO, TRI, CO[:, 2][TRI].min(1), CO[:, 2][TRI].max(1), 5.), [])

    def test_a_level_is_as_exact_as_the_points(self):
        """A step whose top lies on the level 0.4 in single precision, a hair above it in double: it belongs to what is below."""
        bottom, top = float(np.float32(-1.8447357e-08)), 3.
        step = float(np.float32(bottom + .4 * (top - bottom)))
        self.assertGreater(step, bottom + .4 * (top - bottom))
        def block(x, high):
            return np.array([[x + i, j, k] for i in (0, .1) for j in (0, .1) for k in (bottom, high)])
        self.assertEqual(sections_of(cc.counts(np.r_[block(0, top), block(1, step)], TWICE)), [2] * 9 + [1] * 5)

    def test_a_lost_finger_is_seen(self):
        whole = cc.counts(*blocks(PALM, *FINGERS))
        self.assertEqual(sections_of(whole), [5] * 10 + [1] * 4)                  # the level 0.5 lies where the fingers end: it is the palm
        for hand in (blocks(PALM, *FINGERS[:3], FINGERS[4]), blocks(PALM, *FINGERS[:3], (FINGERS[3][0], FINGERS[4][1]))):      # one is missing; two are one
            self.assertEqual(cc.count_drops(whole, cc.counts(*hand)), list(cc.FRACTIONS[:10]))
        co, tri = blocks(PALM, *FINGERS)
        self.assertEqual(cc.count_drops(whole, cc.counts(co + [1, 2, 3], tri)), [])                # moved: nothing is lost

    def test_squares_count_like_triangles(self):
        a, b = cc.counts(CO, cc.triangles(SQUARES.ravel(), [4] * 6)), cc.counts(CO, TRI)
        self.assertEqual([(s['sections'], s['perimeters_mm']) for s in a['slices']], [(s['sections'], s['perimeters_mm']) for s in b['slices']])
        self.assertEqual(cc.triangles([5, 6, 7, 1, 2, 3, 4, 8], [3, 5]).tolist(), [[5, 6, 7], [1, 2, 3], [1, 3, 4], [1, 4, 8]])


class Files(unittest.TestCase):
    def setUp(self):
        self.at = HERE.parent / 'counts.scratch'        # inside the project
        self.at.mkdir()
        self.addCleanup(shutil.rmtree, self.at)

    def count(self, source):
        out = self.at / 'counts.json'
        with mock.patch.object(sys, 'argv', ['construction_counts.py', str(source), str(out)]), contextlib.redirect_stdout(io.StringIO()):
            cc.main()
        self.assertEqual(list(self.at.glob('*.work')), [])
        return json.loads(out.read_text(encoding='utf-8'))

    def document(self):
        scene = toolbox.triangles('Left', CO, TRI)
        scene['meshes'].append({'name': 'mesh', 'node': 'Right', 'positions': CO + [.3, 0, 0], 'corners': SQUARES.ravel().astype(np.uint32), 'face_sizes': np.full(6, 4, np.int32)})
        return scene

    def test_all_objects_of_a_file_together(self):
        source = self.at / 'two.uzsource'
        uzsource.write(source, self.document())
        found = self.count(source)
        self.assertEqual((found['connected_parts'], found['objects'], sections_of(found)), (2, {'Left': 12, 'Right': 6}, [2] * 14))

    def test_arrays_by_both_names(self):
        for names in (('V', 'T'), ('co', 'tri')):
            np.savez(self.at / 'low.npz', **dict(zip(names, (TWO, TWICE))))
            found = self.count(self.at / 'low.npz')
            self.assertEqual((found['connected_parts'], found['objects']), (2, {'low': 24}))

    def test_what_cannot_be_counted_leaves_no_result(self):
        (self.at / 'broken.uzsource').write_bytes(b'nothing of ours')
        with self.assertRaises(ValueError):
            self.count(self.at / 'broken.uzsource')
        self.assertEqual([p.name for p in self.at.iterdir()], ['broken.uzsource'])

    def test_a_blend_is_opened_once_and_counted(self):
        try:
            program = toolbox.program('export.blend')
        except FileNotFoundError as missing:
            self.skipTest(str(missing))
        self.assertTrue(program.is_file())
        document = self.document()
        document['meshes'] = document['meshes'][:1]
        with toolbox.working(self.at / 'made') as work:
            made, _ = toolbox.call('export.blend', work, 'Mesh.blend', input={**document, 'name': 'Mesh'})
            shutil.copy(made, self.at / 'low.blend')
        found = self.count(self.at / 'low.blend')
        self.assertEqual((found['connected_parts'], list(found['objects'].values()), sections_of(found)), (1, [12], [1] * 14))


if __name__ == '__main__':
    unittest.main()
