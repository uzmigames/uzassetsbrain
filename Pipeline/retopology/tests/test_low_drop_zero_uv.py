"""low_drop_zero_uv.py on a Blender fixture: a sub-0.1 mm2 sliver with collapsed UV and a 0.5 mm2 loose fleck are removed and every other face keeps
its UV exactly; a visible (1 cm2) zero-UV triangle makes the tool fail without writing an output."""
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = Path(__file__).resolve().parent / 'blender_zero_uv_fixture.py'
TOOL = ROOT / 'Pipeline/retopology/low_drop_zero_uv.py'


def run_case(tmp, *flags):
    src, out = tmp / 'src.blend', tmp / 'out.blend'
    subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python', str(FIXTURE), '--', 'build', str(src), *flags],
                   check=True, capture_output=True, timeout=300)
    run = subprocess.run([str(BLENDER), '-b', '--factory-startup', str(src), '--python', str(TOOL), '--',
                          '--object', 'Low', '--out', str(out)], capture_output=True, text=True, timeout=300)
    line = next(x for x in run.stdout.splitlines() if x.startswith('ZERO_UV_CLEAN '))
    return run, json.loads(line[len('ZERO_UV_CLEAN '):]), src, out


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class DropZeroUvCase(unittest.TestCase):
    def test_sliver_is_removed_and_other_uvs_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, src, out = run_case(Path(tmp))
            self.assertEqual(report['zero_uv_before'], 1)
            self.assertEqual(report['zero_uv_after_mm2'], [])
            self.assertEqual(report['loose_flecks_removed'], 1)
            self.assertTrue(out.is_file(), run.stdout[-800:])
            check = subprocess.run([str(BLENDER), '-b', '--factory-startup', str(out), '--python', str(FIXTURE), '--',
                                    'check', str(src)], capture_output=True, text=True, timeout=300)
            got = json.loads(next(x for x in check.stdout.splitlines() if x.startswith('FIXTURE '))[len('FIXTURE '):])
            self.assertEqual(got['zero_uv'], 0)
            self.assertEqual(got['grid_faces'], 200)
            self.assertEqual(got['faces'], 200)
            self.assertTrue(got['grid_uv_unchanged'])

    def test_visible_zero_uv_triangle_fails_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, _, out = run_case(Path(tmp), '--big')
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(len(report['zero_uv_after_mm2']), 1)
            self.assertFalse(out.exists())


if __name__ == '__main__':
    unittest.main()
