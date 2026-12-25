"""Regression: new skeleton imports must apply the configured normal pipeline."""
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock
import ast
from pathlib import Path
import unittest
from Pipeline.engine.tests.test_shared_skeleton_import import SharedSkeletonImport


class ExplicitNewSkeletonPipeline(SharedSkeletonImport):
    def test_new_skeleton_receives_explicit_pipeline_and_preserves_normals(self):
        manager = Mock()
        manager.import_asset.return_value = [self.mesh]
        self.scope['unreal'].InterchangeManager.get_interchange_manager_scripted = lambda: manager
        self.scope['AT'].import_asset_tasks = Mock(side_effect=AssertionError('ignored options path used'))
        self.scope['import_skeletal']()
        args = manager.import_asset.call_args.args
        self.assertEqual(args[2].override_pipelines, ['/Engine/Transient.Pipeline'])
        self.assertFalse(args[2].replace_existing)
        common = self.pipe.values['common_meshes_properties'].values
        self.assertFalse(common['recompute_normals'])
        self.assertTrue(common['recompute_tangents'])
        self.assertTrue(common['use_mikk_t_space'])
        self.assertFalse(self.pipe.values['material_pipeline'].values['import_materials'])
        self.assertFalse(self.pipe.values['animation_pipeline'].values['import_animations'])


class MaterialSlotReadback(unittest.TestCase):
    def test_import_uses_reflected_materials_and_supported_setter(self):
        slot = Mock()
        slot.get_editor_property.return_value = 'Body'
        mesh = Mock(spec=['get_editor_property', 'materials', 'modify'])
        setter = PropertyMock()
        type(mesh).materials = setter
        mesh.get_editor_property.return_value = [slot]
        instance = object()
        library = Mock()
        library.does_directory_exist.return_value = False
        scope = {'EAL': library, 'NAMESPACE': '/Game/Test', 'REPORT': {},
                 'import_textures': lambda: {}, 'materials': lambda textures: {'Body': instance},
                 'import_skeletal': lambda: mesh, 'inspect_mesh': lambda *args: {}, 'save_asset': lambda asset: None,
                 'CONFIG': {}}
        path = Path(__file__).resolve().parents[1] / 'engine_check_editor.py'
        node = next(n for n in ast.parse(path.read_text()).body
                    if isinstance(n, ast.FunctionDef) and n.name == 'import_stage')
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), scope)
        scope['import_stage']()
        mesh.get_editor_property.assert_called_once_with('materials')
        slot.set_editor_property.assert_called_once_with('material_interface', instance)
        setter.assert_called_once_with([slot])
