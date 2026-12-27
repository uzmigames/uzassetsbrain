"""finalize.py: the files at the end of the low stage. Run: python -m unittest discover -s Pipeline/creature/tests"""
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import finalize  # noqa: E402
import low_from_packed  # noqa: E402
import toolbox  # noqa: E402


def has(*operations):
    try:
        return all(toolbox.program(o) for o in operations)
    except FileNotFoundError:
        return False


# a block of 0.1 x 0.1 x 0.2 m, and two of them 0.3 m apart
CO = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float) / 10
TRI = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
TWO, TWICE = np.r_[CO, CO + [.3, 0, 0]], np.r_[TRI, TRI + 8]
LEGEND = {'layers': [{'rgb': [255, 0, 40], 'material': 'SKIN'}, {'rgb': [0, 200, 90], 'material': 'HORN'}]}


def sheet():
    """UV of the two blocks: every side a square of its own, in a grid of four."""
    out = np.empty((24, 3, 2))
    for k in range(12):
        corner = np.array([k % 4, k // 4]) / 4 + .02
        out[2 * k], out[2 * k + 1] = corner + np.array([[0, 0], [1, 0], [1, 1]]) * .2, corner + np.array([[0, 0], [1, 1], [0, 1]]) * .2
    return out


class Finalize(unittest.TestCase):
    def setUp(self):
        self.at = HERE.parent / 'finalize.scratch'      # inside the project
        self.at.mkdir()
        self.addCleanup(shutil.rmtree, self.at)

    def test_islands(self):
        self.assertEqual(np.bincount(finalize.islands(TWICE, sheet())).tolist(), [2] * 12)
        self.assertEqual(finalize.islands(TRI, np.zeros((12, 3, 2))).tolist(), [0] * 12)      # one place in the UV: all hang together

    def test_the_later_face_wins_a_pixel(self):
        uv = np.array([[[0, 0], [1, 0], [0, 1]], [[0, 0], [1, 0], [0, 1]], [[.5, .5], [.5, .5], [.5, .5]]], float)
        face = finalize.covering(uv, 8)
        self.assertEqual((face[7, 0], face[0, 7]), (1, -1))      # the first row is the top of the UV
        self.assertEqual(set(face.ravel().tolist()), {1, -1})

    def test_layout(self):
        colour = np.repeat(np.uint8([[10, 20, 30], [40, 50, 60]]), 12, 0)
        plain, lined = finalize.layout(sheet(), colour, finalize.islands(TWICE, sheet()), 200)
        self.assertEqual(plain[199 - 20, 20].tolist(), [10, 20, 30])
        self.assertEqual(plain[199 - 120, 20].tolist(), [40, 50, 60])
        self.assertEqual(plain[0, 0].tolist(), [0, 0, 0])
        self.assertTrue((lined != plain).any())
        self.assertEqual(np.unique(lined[(lined != plain).any(2)]).tolist(), [255])

    def test_a_trim_of_another_high_is_refused(self):
        source = np.r_[np.arange(1, 12), -1]
        np.savez(self.at / 'trim.npz', co=CO, tri=np.r_[TRI[1:], TRI[:1]], src=source)
        (co, tri), said = finalize.trimmed_high(self.at / 'trim.npz', (CO, TRI))
        self.assertEqual((len(tri), said), (12, {'file': 'trim.npz', 'faces_off': 1, 'area_off_cm2': 100., 'area_off_share': .1, 'closing_faces': 1, 'closing_area_cm2': 100.}))
        np.savez(self.at / 'trim.npz', co=CO + .01, tri=np.r_[TRI[1:], TRI[:1]], src=source)
        with self.assertRaisesRegex(SystemExit, 'TRIM'):
            finalize.trimmed_high(self.at / 'trim.npz', (CO, TRI))

    def test_views(self):
        views = finalize.view_table(CO, {'whole': [0, 4, None, None], 'close': [90, 0, [0, 0, .1], .3]})
        self.assertEqual(set(views), {'front', 'back', 'three_quarter', 'left', 'top', 'bottom', 'close'})
        np.testing.assert_allclose(views['close'][0], [1, 0, 0], atol=1e-12)
        self.assertAlmostEqual(views['front'][2], .22)

    def test_a_picture(self):
        low = CO, finalize.eyes.smooth(CO, TRI), TRI
        view = (0, -1, 0), np.array([.05, .05, .1]), .4
        made = dict(finalize.pictures(low, np.zeros((12, 3, 2), 'f'), np.full((12, 3), .5, 'f'), np.full((12, 3), [1, 0, .5], 'f'), view, finalize.checker()))
        self.assertEqual(set(made), {'id-lit', 'regions', 'checker'})
        flat = made['regions']
        self.assertEqual(flat.shape, (1024, 1024, 3))
        self.assertEqual(flat[512, 512].tolist(), [255, 0, 188])
        inside = (flat != flat[0, 0]).any(2)
        self.assertAlmostEqual(inside.sum() / 1024 ** 2, .1 * .2 / .4 ** 2, delta=.002)

    @unittest.skipUnless(has('export.blend', 'geometry.distance', 'uv.audit'), 'no UzAsset3D.exe with export.blend, geometry.distance and uv.audit on this machine')
    def test_the_whole_step(self):
        np.savez(self.at / 'packed.npz', co=TWO, tri=TWICE, part=np.repeat([0, 1], 12), names=np.array(['Skin', 'Horn']), mat=np.array([0, 1]), uv=sheet(),
                 report=json.dumps({'tool': 'test', 'parts': [{'name': 'Skin', 'density': 1.5}]}))
        np.savez(self.at / 'high.npz', V=TWO * [1, 1, 1.05], T=TWICE)
        (self.at / 'legend.json').write_text(json.dumps(LEGEND))
        (self.at / 'views.json').write_text(json.dumps({'close-top': [0, 80, [.05, .05, .2], .2]}))
        arguments = ['finalize.py', *(str(self.at / n) for n in ('packed.npz', 'high.npz')), 'High', str(self.at / 'legend.json'), str(self.at / 'stage'), 'Blocks_Low', 'Body', str(self.at / 'views.json')]
        with mock.patch.object(sys, 'argv', arguments), mock.patch('builtins.print'):
            finalize.main()
        low, review = self.at / 'stage/low', self.at / 'stage/review'
        self.assertEqual(sorted(p.name for p in low.iterdir()), ['id-map.png', 'low.blend', 'low.uzsource', 'report.json'])
        low_from_packed.write(toolbox.uzsource.read(low / 'low.uzsource'), self.at / 'again.blend')
        self.assertEqual((self.at / 'again.blend').read_bytes(), (low / 'low.blend').read_bytes())       # what the rig stage asks of a document
        self.assertEqual(len(list(review.iterdir())), 1 + 3 * 7)
        self.assertEqual(cv2.imread(str(low / 'id-map.png')).shape, (2048, 2048, 3))
        r = json.loads((low / 'report.json').read_text())
        self.assertEqual((r['triangles'], r['vertices'], r['materials'], r['texture_sets']), (24, 16, {'SKIN': 12, 'HORN': 12}, ['Body']))
        self.assertEqual((r['region_uv']['islands'], r['region_uv']['islands_mixing_ids'], r['region_uv']['micro_islands_1_3_tris'], r['region_uv']['density']), (12, 0, 12, {'Skin': 1.5}))
        self.assertAlmostEqual(r['distance_low_to_high']['max_mm'], 0, places=2)      # the top of the low lies in the side of the taller high
        self.assertAlmostEqual(r['distance_high_to_low']['max_mm'], 10, places=2)
        self.assertEqual(r['construction_counts']['slices_dropped'], [])
        v = r['uv_validation']
        self.assertEqual((v['object'], v['material'], v['texture_px'], v['density_floor_px_cm']), ('Blocks_Low', None, 4096, 20))
        self.assertEqual((v['triangles'], v['uv_islands'], v['exact_overlap_pairs'], v['uv_flipped_triangles'], v['numerical_gate_pass']), (24, 12, 0, 0, False))
        self.assertEqual(v['anisotropy_area_weighted_p50_p90_p95_p99'], [2, 2, 2, 2])      # the long sides lie in squares: the gate fails, the step goes on

    @unittest.skipUnless(has('uv.audit'), 'no UzAsset3D.exe with uv.audit on this machine')
    def test_the_audit_names_its_faults(self):
        uv = sheet()
        uv[:2] += [.1, 0]                                  # the first island partly over the second
        uv[4] = uv[4, ::-1]                                # one face turned over
        with mock.patch('builtins.print'):
            some, v = finalize.audit(self.at, 'Two_Low', TWO, TWICE, uv)
        self.assertEqual((v['uv_flipped_triangles'], v['exact_overlap_pairs'], v['numerical_gate_pass']), (1, len(some), False))
        self.assertAlmostEqual(v['exact_overlap_area'], .05 * .2, places=6)


if __name__ == '__main__':
    unittest.main()
