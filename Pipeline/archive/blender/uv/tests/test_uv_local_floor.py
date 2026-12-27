"""uv_local_floor_blender.py on Blender fixtures: a compressed island and a concentrated low triangle inside a connected
chart reach the floor; a full tile forces a new tile; a centimetre scene measures the same metres. Geometry, normals,
transform, material indices and the untouched islands' UV stay exact; every Bone face is exported to its tile set."""
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = Path(__file__).resolve().parent / 'blender_local_floor_fixture.py'
TOOL = ROOT / 'Pipeline/uv/uv_local_floor_blender.py'


def run_case(tmp, *flags):
    src, out, sets = tmp / 'src.blend', tmp / 'out.blend', tmp / 'sets.blend'
    subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python', str(FIXTURE), '--', 'build', str(src), *flags],
                   check=True, capture_output=True, timeout=300)
    run = subprocess.run([str(BLENDER), '-b', '--factory-startup', str(src), '--python', str(TOOL), '--',
                          '--material', 'Bone', '--floor', '30', '--out', str(out), '--sets-out', str(sets),
                          '--work', str(tmp / 'work')], capture_output=True, text=True, timeout=600)
    line = next(x for x in run.stdout.splitlines() if x.startswith('LOCAL_FLOOR '))
    report = json.loads(line[len('LOCAL_FLOOR '):])
    check = subprocess.run([str(BLENDER), '-b', '--factory-startup', str(out), '--python', str(FIXTURE), '--',
                            'check', str(src)], capture_output=True, text=True, timeout=300)
    got = json.loads(next(x for x in check.stdout.splitlines() if x.startswith('FIXTURE '))[len('FIXTURE '):])
    return run, report, got


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class LocalFloorCase(unittest.TestCase):
    def assert_preserved(self, run, report, got):
        self.assertEqual(run.returncode, 0, run.stdout[-800:])
        self.assertEqual(report['area_fraction_under_floor_after'], 0)
        self.assertEqual(report['exported_faces'], report['source_faces'])
        self.assertGreaterEqual(got['untouched_faces'], 2)
        for key in ('same_geometry', 'same_normals', 'same_material_indices', 'same_transform', 'untouched_uv_unchanged',
                    'source_in_tile'):
            self.assertTrue(got[key], key)
        self.assertGreaterEqual(got['min_density'], 30.0)

    def test_connected_chart_triangle_is_detached_and_floor_reached(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, got = run_case(Path(tmp))
            self.assert_preserved(run, report, got)
            self.assertTrue(got['c_connected_before'])
            self.assertFalse(got['c_connected_after'])
            self.assertGreaterEqual(report['detached_triangles'], 1)

    def test_full_tile_overflows_into_a_new_tile(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, got = run_case(Path(tmp), '--full')
            self.assert_preserved(run, report, got)
            self.assertEqual(report['new_tiles'], [1002])
            self.assertEqual(got['tiles'], [1001, 1002])

    def test_centimetre_scene_measures_metres(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, report, got = run_case(Path(tmp), '--cm')
            self.assert_preserved(run, report, got)
            self.assertGreaterEqual(report['detached_triangles'], 1)


if __name__ == '__main__':
    unittest.main()
