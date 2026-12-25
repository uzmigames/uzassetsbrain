"""Headless Blender test of garment_conform_mh_blender.py on a tiny synthetic fixture (about 10 s)."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
TOOL = ROOT / 'Pipeline/rig/garment_conform_mh_blender.py'
FIXTURE = Path(__file__).resolve().parent / 'garment_conform_mh_fixture_blender.py'
PROBE = """
import bpy, json, sys, numpy as np
args = sys.argv[sys.argv.index('--') + 1:]
res = {}
for item in args[1:]:
    label, path = item.split('=', 1)
    if label == 'skeleton':
        continue
    with bpy.data.libraries.load(path) as (s, d):
        d.objects = list(s.objects)
    ob = d.objects[0]
    m = np.array(ob.matrix_world)
    co = np.array([tuple(v.co) for v in ob.data.vertices]) @ m[:3, :3].T + m[:3, 3]
    uv = [tuple(l.uv) for l in ob.data.uv_layers[0].data]
    cn = [[ob.data.loops[i].vertex_index, list(ob.data.corner_normals[i].vector)] for i in range(len(ob.data.loops))]
    res[label] = {'co': co.tolist(), 'uv': uv, 'faces': [list(p.vertices) for p in ob.data.polygons], 'normals': cn}
for item in args[1:]:
    label, path = item.split('=', 1)
    if label == 'skeleton':
        bpy.ops.wm.open_mainfile(filepath=path)
        arm = bpy.data.objects['MH_Base']
        res['objects'] = [o.name for o in bpy.data.objects]
        res['bones'] = {b.name: [list(arm.matrix_world @ b.head_local), list(arm.matrix_world @ b.tail_local)]
                        for b in arm.data.bones}
open(args[0], 'w').write(json.dumps(res))
"""


def blender(*args, timeout=180):
    return subprocess.run([str(BLENDER), '-b', '--factory-startup', *args], capture_output=True, text=True,
                          timeout=timeout)


@unittest.skipUnless(BLENDER.exists(), 'Blender not installed')
class GarmentConformMHTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / '_tmp').mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / '_tmp')
        d = Path(cls.tmp.name)
        r = blender('--python', str(FIXTURE), '--', str(d))
        assert 'FIXTURE OK' in r.stdout, r.stdout + r.stderr
        cls.fx = json.loads((d / 'fixture.json').read_text())
        cmd = ['--python', str(TOOL), '--', '--out', str(d / 'out'), '--base', str(d / 'base.blend'),
               '--garment', 'sleeves', str(d / 'garment.blend'), 'Garment',
               '--rigid-hands', 'hands', str(d / 'hands.blend'), 'Hands', '--arm-ratio', 'r', '0.9']
        for s, side in cls.fx['sides'].items():
            cmd += ['--wrist-target', s, *map(str, side['cuff'])]
        cls.run_ = blender(*cmd)
        assert (d / 'out/conform-report.json').exists(), cls.run_.stdout[-3000:] + cls.run_.stderr[-3000:]
        cls.report = json.loads((d / 'out/conform-report.json').read_text())
        o = d / 'out'
        p = blender('--python-expr', PROBE, '--', str(o / 'probe.json'), f"garment={o / 'garments/sleeves.blend'}",
                    f"hands={o / 'garments/hands.blend'}", f"skeleton={o / 'skeleton/MH_Proportioned.blend'}")
        assert (o / 'probe.json').exists(), p.stdout + p.stderr
        cls.probe = json.loads((o / 'probe.json').read_text())
        g = blender('--python-expr', PROBE, '--', str(o / 'source.json'), f"garment={d / 'garment.blend'}")
        assert (o / 'source.json').exists(), g.stdout + g.stderr
        cls.source = json.loads((o / 'source.json').read_text())
        w = d / 'wrist'   # --sleeve-to-wrist: MH skeleton unchanged, cuffs stretched to the MH wrists; field to a low
        cmd = ['--python', str(TOOL), '--', '--out', str(w), '--base', str(d / 'base.blend'), '--sleeve-to-wrist',
               '--garment', 'sleeves', str(d / 'garment.blend'), 'Garment',
               '--transfer', 'sleeves', 'sleeves_low', str(d / 'garment_low.blend'), 'GarmentLow']
        for s, side in cls.fx['sides'].items():
            cmd += ['--wrist-target', s, *map(str, side['cuff'])]
        cls.run_w = blender(*cmd)
        assert (w / 'conform-report.json').exists(), cls.run_w.stdout[-3000:] + cls.run_w.stderr[-3000:]
        cls.report_w = json.loads((w / 'conform-report.json').read_text())
        p = blender('--python-expr', PROBE, '--', str(w / 'probe.json'), f"garment={w / 'garments/sleeves.blend'}",
                    f"low={w / 'garments/sleeves_low.blend'}", f"skeleton={w / 'skeleton/MH_Proportioned.blend'}")
        assert (w / 'probe.json').exists(), p.stdout + p.stderr
        cls.probe_w = json.loads((w / 'probe.json').read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exit_and_report(self):
        self.assertEqual(self.run_.returncode, 0, self.run_.stdout[-2000:] + self.run_.stderr[-2000:])
        self.assertEqual(self.report['status'], 'pass')
        g = self.report['garments']['sleeves']
        self.assertTrue(g['topology_uv_unchanged'])
        self.assertEqual(g['moved_outside_arm_region_max_m'], 0.0)

    def test_sleeves_reach_mh_arm_direction_torso_still(self):
        co = np.array(self.probe['garment']['co'])
        src = np.array(self.source['garment']['co'])
        self.assertEqual(self.probe['garment']['uv'], self.source['garment']['uv'])
        self.assertEqual(self.probe['garment']['faces'], self.source['garment']['faces'])
        lo, hi = self.fx['torso_range']
        self.assertLess(np.abs(co[lo:hi] - src[lo:hi]).max(), 1e-6)
        for s, side in self.fx['sides'].items():
            sh, d = np.array(side['shoulder']), np.array(side['mh_dir'])
            cuff = co[side['cuff_ring']].mean(0)
            v = cuff - sh
            self.assertGreater(v @ d / np.linalg.norm(v), np.cos(np.radians(0.5)), s)
            self.assertAlmostEqual(np.linalg.norm(v), np.linalg.norm(np.array(side['cuff']) - sh), places=4)
            ring = set(side['cuff_ring'])   # custom normals rotated with the sleeve: still across the MH arm axis
            normals = np.array([n for vi, n in self.probe['garment']['normals'] if vi in ring])
            self.assertLess(np.abs(normals @ d).max(), 0.02, s)
        g = self.report['garments']['sleeves']
        self.assertTrue(g['custom_split_normals_rotated'])
        self.assertLess(g['edge_strain']['max'], 0.5)

    def test_skeleton_proportioned_directions_kept(self):
        bones = self.probe['bones']
        self.assertEqual(sorted(self.probe['objects']), ['Body', 'MH_Base'])
        deltas = [np.linalg.norm(self.report['rigid_hands']['hands']['translation_m'][s]) for s in ('l', 'r')]
        self.assertAlmostEqual(self.report['skeleton']['skinned_meshes_rest_moved_max_m']['Body'], max(deltas), places=5)
        for s, side in self.fx['sides'].items():
            sh, d, wr = np.array(side['shoulder']), np.array(side['mh_dir']), np.array(side['mh_wrist'])
            k = 0.9 if s == 'r' else np.linalg.norm(np.array(side['cuff']) - sh) / np.linalg.norm(wr - sh)
            self.assertAlmostEqual(self.report['sides'][s]['arm_length_ratio_used'], k, places=6)
            up = np.array(bones[f'upperarm_{s}'])
            self.assertAlmostEqual(np.linalg.norm(up[1] - up[0]), 0.28 * k, places=5)
            hand = np.array(bones[f'hand_{s}'])
            np.testing.assert_allclose(hand[0], sh + k * (wr - sh), atol=1e-5)
            self.assertAlmostEqual(np.linalg.norm(hand[1] - hand[0]), 0.08, places=5)
            for name in (f'upperarm_{s}', f'lowerarm_{s}', f'hand_{s}', f'middle_01_{s}'):
                b = np.array(bones[name])
                self.assertGreater((b[1] - b[0]) @ d / np.linalg.norm(b[1] - b[0]), 1 - 1e-6, name)
            np.testing.assert_allclose(np.array(bones[f'clavicle_{s}'])[1], sh, atol=1e-6)

    def test_rigid_hands_translated_to_proportioned_wrist(self):
        moved = self.report['rigid_hands']['hands']
        self.assertTrue(moved['topology_uv_unchanged'])
        for s, side in self.fx['sides'].items():
            sh, wr = np.array(side['shoulder']), np.array(side['mh_wrist'])
            k = self.report['sides'][s]['arm_length_ratio_used']
            np.testing.assert_allclose(moved['translation_m'][s], (k - 1) * (wr - sh), atol=1e-9)

    def test_sleeve_to_wrist_cuff_on_mh_wrist_skeleton_unchanged_low_same_field(self):
        self.assertEqual(self.run_w.returncode, 0, self.run_w.stdout[-2000:] + self.run_w.stderr[-2000:])
        r = self.report_w
        self.assertEqual(r['status'], 'pass')
        co = np.array(self.probe_w['garment']['co'])
        low = np.array(self.probe_w['low']['co'])
        src = np.array(self.source['garment']['co'])
        lo, hi = self.fx['torso_range']
        self.assertLess(np.abs(co[lo:hi] - src[lo:hi]).max(), 1e-6)
        bones = self.probe_w['bones']
        for s, side in self.fx['sides'].items():
            sh, d, wr = np.array(side['shoulder']), np.array(side['mh_dir']), np.array(side['mh_wrist'])
            self.assertAlmostEqual(r['sides'][s]['arm_length_ratio_used'], 1.0)
            self.assertAlmostEqual(r['sides'][s]['sleeve_stretch'], 1 / 0.8, places=6)
            np.testing.assert_allclose(np.array(bones[f'hand_{s}'])[0], wr, atol=1e-5)
            np.testing.assert_allclose(co[side['cuff_ring']].mean(0), wr, atol=1e-4)
            np.testing.assert_allclose(low[side['low_cuff_ring']].mean(0), wr, atol=1e-4)
            ring = set(side['cuff_ring'])   # the stretch is along the axis: cuff normals stay across it
            normals = np.array([n for vi, n in self.probe_w['garment']['normals'] if vi in ring])
            self.assertLess(np.abs(normals @ d).max(), 0.02, s)
        for label in ('sleeves', 'sleeves_low'):
            g = r['garments'][label]
            self.assertTrue(g['topology_uv_unchanged'], label)
            self.assertLess(g['edge_strain']['max'], 0.3, label)   # the axial stretch itself is 0.25
        self.assertLess(r['garments']['sleeves_low']['displacement_deviation_from_field_source_m']['max'], 1e-3)


if __name__ == '__main__':
    unittest.main()
