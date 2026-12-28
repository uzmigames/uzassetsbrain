"""Split of one skinned mesh into delivery parts by region ID: the rules of the mapping (export_scene.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from export_scene import resolve_parts  # noqa: E402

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


if __name__ == '__main__':
    unittest.main()
