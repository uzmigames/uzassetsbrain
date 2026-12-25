"""uv_region_unwrap.py --tip-cut-region on a curved cone lock: the slit is a real UV cut, the lock stays one island,
its stretch drops, and the other region's UV corners are left exactly as they were."""
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = Path(__file__).resolve().parent / 'blender_tip_cut_fixture.py'
UNWRAP = ROOT / 'Pipeline/uv/uv_region_unwrap.py'


def blender(*args, timeout=300):
    return subprocess.run([str(BLENDER), '-b', '--factory-startup', *map(str, args)], capture_output=True, text=True,
                          timeout=timeout)


def line(run, tag):
    return json.loads(next(x for x in run.stdout.splitlines() if x.startswith(tag + ' '))[len(tag) + 1:])


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class TipCutCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        src, out = t / 'src.blend', t / 'out.blend'
        cls.before_p90 = line(blender('--python', FIXTURE, '--', 'build', src), 'BUILD')['p90']
        cls.before = line(blender(src, '--python', FIXTURE, '--', 'check'), 'CHECK')
        cls.proc = blender(src, '--python-exit-code', '1', '--python', UNWRAP, '--', '--object', 'Lock', '--output',
                          out, '--out-dir', t / 'uv', '--tip-cut-region', '0')
        cls.report = json.loads((t / 'uv' / 'report.json').read_text())
        cls.after = line(blender(out, '--python', FIXTURE, '--', 'check'), 'CHECK')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_slit_is_a_real_uv_cut_and_the_lock_stays_one_island(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-1500:])
        self.assertGreater(len(self.report['slit_edges']), 0)
        self.assertEqual(self.report['islands'], 1)              # joined across shared UV edges only
        self.assertTrue(self.report['uv_cuts_equal_slit'])     # every slit edge is cut, and nothing else
        self.assertEqual(self.report['passed'], [0])
        # some vertex now has two different UVs inside the lock (the two lips of the slit)
        uv, region = self.after['uv'], self.after['region']
        per_vertex = {}
        for face, li, vi in self.after['corners']:
            if region[face] == 0:
                per_vertex.setdefault(vi, set()).add((round(uv[li][0], 6), round(uv[li][1], 6)))
        self.assertTrue(any(len(s) > 1 for s in per_vertex.values()))

    def test_stretch_drops_without_flips_overlaps_or_zero_area(self):
        self.assertLess(self.report['anisotropy_p90'], self.before_p90)
        self.assertEqual(self.report['flipped_triangles'], 0)
        self.assertEqual(self.report['overlapping_pairs'], 0)
        self.assertEqual(self.report['zero_area_triangles'], 0)

    def test_the_other_region_keeps_every_uv_corner(self):
        for face, li, _ in self.before['corners']:
            if self.before['region'][face] == 1:
                self.assertEqual(self.before['uv'][li], self.after['uv'][li])


if __name__ == '__main__':
    unittest.main()
