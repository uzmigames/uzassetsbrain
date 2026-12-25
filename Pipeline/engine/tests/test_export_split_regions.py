"""Split of one skinned mesh into delivery parts by region ID: mapping rules and a real Blender fixture."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from Pipeline.engine.export_split_regions_blender import exact_binds, resolve_parts

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / 'export_split_regions_blender.py'
FIXTURE = HERE / 'blender_split_regions_fixture.py'
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
NAMES = {0: 'cloth', 1: 'steel', 2: 'skin', 3: 'hair'}


class MappingRules(unittest.TestCase):
    def test_names_and_ids_resolve(self):
        owner, unused = resolve_parts({'Upper': ['cloth', 'steel'], 'Head': ['skin', 'eyes_unused'], 'Hair': [3]},
                                      [0, 1, 2, 3], {**NAMES, 4: 'eyes_unused'})
        self.assertEqual(owner, {0: 'Upper', 1: 'Upper', 2: 'Head', 4: 'Head', 3: 'Hair'})
        self.assertEqual(unused, ['eyes_unused'])

    def test_material_labels_need_no_legend(self):
        owner, _ = resolve_parts({'A': ['Cloth'], 'B': ['Skin']}, ['Cloth', 'Skin'])
        self.assertEqual(owner, {'Cloth': 'A', 'Skin': 'B'})

    def test_unmapped_label_refused(self):
        with self.assertRaisesRegex(ValueError, r'mapped to no part: 3 \(hair\)'):
            resolve_parts({'Upper': ['cloth', 'steel'], 'Head': ['skin']}, [0, 1, 2, 3], NAMES)

    def test_label_mapped_twice_refused(self):
        with self.assertRaisesRegex(ValueError, 'mapped twice'):
            resolve_parts({'Upper': ['cloth', 'steel'], 'Head': ['skin', 0], 'Hair': ['hair']}, [0, 1, 2, 3], NAMES)

    def test_unknown_name_empty_part_and_unsafe_name_refused(self):
        with self.assertRaisesRegex(ValueError, 'not in the legend'):
            resolve_parts({'A': ['cloth', 'steel', 'skin', 'hair', 'wings']}, [0, 1, 2, 3], NAMES)
        with self.assertRaisesRegex(ValueError, 'no faces: B'):
            resolve_parts({'A': [0, 1, 2, 3], 'B': [9]}, [0, 1, 2, 3], NAMES)
        with self.assertRaisesRegex(ValueError, 'safe identifier'):
            resolve_parts({'Upper Body': [0, 1, 2, 3]}, [0, 1, 2, 3], NAMES)


class ExactBinds(unittest.TestCase):
    def test_a_bind_that_is_almost_a_rotation_becomes_one_and_the_joint_stays(self):
        columns = [1, 0, 0, 0, 4e-5, 1, 0, 0, 0, 0, 1, 0, -1, -2, -3, 1]        # sheared by 4e-5
        doc = {'skins': [{'inverseBindMatrices': 0}], 'accessors': [{'bufferView': 0, 'byteOffset': 4, 'count': 1}], 'bufferViews': [{'byteOffset': 8}]}
        text = json.dumps(doc).encode()
        text += b' ' * (-len(text) % 4)
        body = b'before the' + b'..' + struct.pack('<16f', *columns) + b'after'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.glb'
            head = struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(body), len(text), 0x4E4F534A)
            path.write_bytes(head + text + struct.pack('<II', len(body), 0x004E4942) + body)
            size = path.stat().st_size
            self.assertAlmostEqual(exact_binds(path), 2e-5, places=7)
            data = path.read_bytes()
        self.assertEqual((len(data), data[-5:]), (size, b'after'))
        m = struct.unpack('<16f', data[-69:-5])
        for i in range(3):
            for j in range(3):
                self.assertAlmostEqual(sum(m[4 * i + k] * m[4 * j + k] for k in range(3)), float(i == j), places=6)
        joint = [-sum(m[4 * i + k] * m[12 + k] for k in range(3)) for i in range(3)]      # -R^T t
        for got, want in zip(joint, (1 - 8e-5, 2, 3)):
            self.assertAlmostEqual(got, want, places=6)


@unittest.skipUnless(BLENDER.is_file(), 'Blender not installed')
class BlenderSplit(unittest.TestCase):
    def blender(self, script, *args):
        return subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2',
                               '--python', str(script), '--', *map(str, args)],
                              capture_output=True, text=True, encoding='utf8', errors='replace', timeout=300)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        proc = self.blender(FIXTURE, 'create', self.dir)
        self.assertIn('SPLIT_FIXTURE_CREATED', proc.stdout, proc.stdout[-3000:] + proc.stderr[-3000:])

    def split(self, out='out'):
        return self.blender(TOOL, '--rig', self.dir / 'rig.blend', '--parts', self.dir / 'parts.json',
                            '--out', self.dir / out, '--format', 'both', '--render')

    def test_split_exports_and_reimports(self):
        rig_bytes = (self.dir / 'rig.blend').read_bytes()
        proc = self.split()
        self.assertEqual(proc.returncode, 0, proc.stdout[-4000:] + proc.stderr[-3000:])
        proc = self.blender(FIXTURE, 'verify', self.dir)
        self.assertIn('SPLIT_FIXTURE_PASS', proc.stdout, proc.stdout[-4000:] + proc.stderr[-3000:])
        report = json.loads((self.dir / 'out/split-report.json').read_text(encoding='utf8'))
        self.assertEqual({p: e['faces'] for p, e in report['parts'].items()}, {'UpperBody': 12, 'Head': 6, 'Hair': 6})
        self.assertEqual(report['faces_parts_sum'], report['faces_source'])
        self.assertEqual(sorted(p.name for p in (self.dir / 'out').glob('*.fbx')),
                         ['SKM_Fixture.fbx', 'SKM_Fixture_Hair.fbx', 'SKM_Fixture_Head.fbx', 'SKM_Fixture_UpperBody.fbx'])
        self.assertEqual((self.dir / 'rig.blend').read_bytes(), rig_bytes)

    def test_without_parts_only_the_combined_mesh(self):
        rig_bytes = (self.dir / 'rig.blend').read_bytes()
        proc = self.blender(TOOL, '--rig', self.dir / 'rig.blend', '--out', self.dir / 'one', '--format', 'both',
                            '--name', 'Fixture')
        self.assertEqual(proc.returncode, 0, proc.stdout[-4000:] + proc.stderr[-3000:])
        report = json.loads((self.dir / 'one/split-report.json').read_text(encoding='utf8'))
        self.assertEqual((report['status'], report['split'], report['parts']), ('pass', False, {}))
        self.assertIsNone(report['parts_spec'])
        self.assertEqual(report['combined']['faces'], report['faces_source'])
        self.assertEqual([s['material'] for s in report['combined']['material_sections']], ['Cloth', 'Skin', 'Hair'])
        self.assertEqual(sorted(p.name for p in (self.dir / 'one').iterdir()),
                         ['SKM_Fixture.fbx', 'SKM_Fixture.glb', 'split-report.json'])
        self.assertEqual((self.dir / 'rig.blend').read_bytes(), rig_bytes)

    def test_unmapped_label_writes_nothing(self):
        spec = json.loads((self.dir / 'parts.json').read_text(encoding='utf8'))
        del spec['parts']['Hair']
        (self.dir / 'parts.json').write_text(json.dumps(spec), encoding='utf8')
        proc = self.split('bad')
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('mapped to no part: 3 (hair)', proc.stdout + proc.stderr)
        self.assertFalse((self.dir / 'bad').exists())


if __name__ == '__main__':
    unittest.main()
