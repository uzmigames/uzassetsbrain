"""Test pure selection policy without importing Blender's executable script."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

source = Path(__file__).resolve().parents[1] / 'export_skm_blender.py'
node = next(n for n in ast.parse(source.read_text()).body
            if isinstance(n, ast.FunctionDef) and n.name == 'export_bone_names')
scope = {}
exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), scope)
select = scope['export_bone_names']


class RequiredBones(unittest.TestCase):
    def setUp(self):
        self.root = SimpleNamespace(name='root', use_deform=False, parent=None)
        self.helper = SimpleNamespace(name='helper', use_deform=False, parent=self.root)
        self.weighted = SimpleNamespace(name='weighted', use_deform=True, parent=self.helper)
        self.weapon = SimpleNamespace(name='weapon_r', use_deform=False, parent=self.weighted)
        self.ik = SimpleNamespace(name='ik_leaf', use_deform=False, parent=self.root)
        self.bones = [self.root, self.helper, self.weighted, self.weapon, self.ik]

    def test_required_unweighted_leaf_and_ancestor(self):
        self.assertEqual(select(self.bones, ['weapon_r', 'ik_leaf']), {b.name for b in self.bones})
        self.assertFalse(self.weapon.use_deform)

    def test_default_preserves_deform_ancestors_not_unrelated_leaves(self):
        self.assertEqual(select(self.bones, []), {'root', 'helper', 'weighted'})

    def test_missing_required_refused(self):
        with self.assertRaisesRegex(ValueError, 'required bones absent: tail_08'):
            select(self.bones, ['tail_08'])

    def test_invalid_policy_refused(self):
        for invalid in ('weapon_r', None, [1], ['']):
            with self.assertRaises(ValueError):
                select(self.bones, invalid)


if __name__ == '__main__':
    unittest.main()
