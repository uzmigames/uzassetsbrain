"""uv_crease_regions.py + uv_region_unwrap.py on a Blender fixture (a sphere with three extruded spikes): the spikes
come out as their own HAIR regions cut on the concave step, a seed names the sphere SKIN, and the unwrap gives each
region its own islands in two texture sets, flip-free and inside 0-1, with the layout images and the report."""
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURE = Path(__file__).resolve().parent / 'blender_region_uv_fixture.py'
REGIONS = ROOT / 'Pipeline/uv/uv_crease_regions.py'
UNWRAP = ROOT / 'Pipeline/uv/uv_region_unwrap.py'


def blender(*args, timeout=600):
    return subprocess.run([str(BLENDER), '-b', '--factory-startup', *map(str, args)], capture_output=True, text=True,
                          timeout=timeout)


def check(path):
    run = blender(path, '--python', FIXTURE, '--', 'check')
    return json.loads(next(x for x in run.stdout.splitlines() if x.startswith('FIXTURE '))[len('FIXTURE '):])


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class RegionToolsCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.src, cls.reg, cls.out = t / 'src.blend', t / 'regions.blend', t / 'out.blend'
        blender('--python', FIXTURE, '--', 'build', cls.src)
        cls.reg_run = blender(cls.src, '--python-exit-code', '1', '--python', REGIONS, '--', '--object', 'Fix_Low',
                              '--output', cls.reg, '--report', t / 'regions.json', '--groove', '0',
                              '--merge-barrier', '0', '--min-region-cm2', '2', '--smooth', '0', '--erode', '0',
                              '--smooth-borders', '2', '--seed', 'Face:SKIN:0,0,-0.5:0,0,1:0.05',
                              '--keep-whole', 'Face')
        cls.regions = json.loads((t / 'regions.json').read_text()) if (t / 'regions.json').exists() else {}
        cls.unwrap_run = blender(cls.reg, '--python-exit-code', '1', '--python', UNWRAP, '--', '--object', 'Fix_Low',
                                 '--output', cls.out, '--out-dir', t / 'uv', '--sets', 'Fix_Skin=SKIN;Fix_Hair=HAIR',
                                 '--mask-size', '512', '--split-rounds', '1', timeout=900)
        cls.uvdir = t / 'uv'

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_spikes_become_hair_regions_and_the_seed_names_the_skin(self):
        self.assertEqual(self.reg_run.returncode, 0, self.reg_run.stdout[-1500:] + self.reg_run.stderr[-1500:])
        names = {r['name']: r['material'] for r in self.regions['region_list']}
        self.assertEqual(names.get('Face'), 'SKIN')
        self.assertGreaterEqual(sum(1 for m in names.values() if m == 'HAIR'), 3)
        got = check(self.reg)
        for attr in ('UV_region', 'Material_ID', 'UV_whole'):
            self.assertIn(attr, got['attributes'])
        self.assertEqual(got['materials'], [0, 1])

    def test_unwrap_gives_two_clean_sets_one_region_per_island(self):
        self.assertEqual(self.unwrap_run.returncode, 0, self.unwrap_run.stdout[-1500:] + self.unwrap_run.stderr[-1500:])
        got = check(self.out)
        self.assertEqual(got['slots'], ['Fix_Skin', 'Fix_Hair'])
        self.assertEqual(got['regions_per_island_max'], 1)       # no island mixes two regions (or two IDs)
        self.assertEqual(got['flipped'], 0)
        self.assertEqual(got['outside'], 0)
        report = json.loads((self.uvdir / 'report.json').read_text())
        self.assertEqual(report['islands_mixing_materials'], [])
        self.assertEqual([s['name'] for s in report['texture_sets']], ['Fix_Skin', 'Fix_Hair'])
        for name in ('layout-id-Fix_Skin.png', 'layout-id-Fix_Hair.png', 'M_SKIN.png', 'M_HAIR.png'):
            self.assertTrue((self.uvdir / name).exists(), name)


if __name__ == '__main__':
    unittest.main()
