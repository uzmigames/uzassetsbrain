"""Native template-conform boundaries, without loading Unreal or touching assets."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from Pipeline.engine import ue_mh_template_conform as wrapper


class TemplateConformTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source = self.root / 'template.fbx'
        source.write_bytes(b'template fixture')
        output = self.root / 'export'
        output.mkdir()
        self.body = output / 'MH_Test_Body.fbx'
        self.body.write_bytes(b'body fixture')
        self.args = dict(template_fbx=str(source), package='/Game/Pilot', name='MH_Test',
                         fbx_out=str(output), log=str(self.root / 'receipt.log'))
        self.character = object()
        self.vertices, self.rotations = [object()], [object(), object()]
        self.sub = Mock()
        self.sub.try_add_object_to_edit.return_value = True
        self.sub.get_mesh_for_body_conforming_from_template.return_value = ('success', self.vertices)
        self.sub.get_joints_for_body_conforming_from_template.return_value = ('success', [1, 2], self.rotations)
        self.sub.conform_body_to_target.return_value = True
        self.asset_tools = Mock()
        self.asset_tools.create_asset.return_value = self.character
        self.ue = Mock()
        self.ue.ImportErrorCode = SimpleNamespace(SUCCESS='success')
        self.ue.get_editor_subsystem.return_value = self.sub
        self.ue.AssetToolsHelpers.get_asset_tools.return_value = self.asset_tools
        self.ue.EditorAssetLibrary.does_asset_exist.return_value = False
        self.ue.EditorAssetLibrary.save_asset.return_value = True
        self.importer = Mock(return_value='/Game/Pilot/Template')
        self.exporter = Mock(return_value=[dict(fbx=str(self.body), ok=True, bytes=-1),
                                          dict(fbx=str(output / 'MH_Test_Head.fbx'), ok=True),
                                          dict(fbx=str(output / 'MH_Test_FullBody.fbx'), ok=True)])
        self.log = Mock()

    def run_conform(self, args=None):
        return wrapper.conform(self.args if args is None else args, self.ue,
                               self.importer, self.exporter, self.log)

    def assert_cleanup(self):
        self.sub.remove_object_to_edit.assert_called_once_with(self.character)

    def test_invalid_inputs_rejected_before_unreal_or_import(self):
        variants = [[], {}, dict(self.args, package='/Engine/Pilot'),
                    dict(self.args, package='/Game/../Pilot'), dict(self.args, name='bad/name'),
                    dict(self.args, template_fbx='relative.fbx'),
                    dict(self.args, template_fbx=str(self.root / 'missing.fbx')),
                    dict(self.args, fbx_out='relative'), dict(self.args, log='relative')]
        empty = self.root / 'empty.fbx'
        empty.touch()
        variants.append(dict(self.args, template_fbx=str(empty)))
        for key in self.args:
            for value in (None, '', 5):
                variants.append(dict(self.args, **{key: value}))
        for args in variants:
            with self.subTest(args=args), self.assertRaises(ValueError):
                wrapper.conform(args, self.ue, self.importer, self.exporter, self.log)
        self.assertEqual(self.ue.mock_calls, [])
        self.importer.assert_not_called()

    def test_success_uses_native_rotations_and_verified_body_only(self):
        receipt = self.run_conform()
        self.assertEqual(receipt, [dict(fbx=self.body.resolve().as_posix(), ok=True,
                                       bytes=self.body.stat().st_size)])
        call = self.sub.conform_body_to_target.call_args.args
        self.assertIs(call[0], self.character)
        self.assertIs(call[1], self.vertices)
        self.assertIs(call[2], self.rotations)
        self.assertEqual(call[3:], (True, True))
        self.sub.commit_body_state.assert_called_once_with(self.character)
        self.ue.EditorAssetLibrary.save_asset.assert_called_once_with('/Game/Pilot/MH_Test', only_if_is_dirty=False)
        self.assert_cleanup()

    def test_missing_loaded_assets_abort_before_character_mutation(self):
        for missing in range(3):
            with self.subTest(missing=missing):
                assets = [object(), object(), object()]
                assets[missing] = None
                self.ue.load_asset.side_effect = assets
                with self.assertRaisesRegex(RuntimeError, 'failed to load'):
                    self.run_conform()
        self.asset_tools.create_asset.assert_not_called()
        self.ue.EditorAssetLibrary.delete_asset.assert_not_called()
        self.sub.remove_object_to_edit.assert_not_called()

    def test_failed_edit_registration_does_not_cleanup_unopened_editor(self):
        self.sub.try_add_object_to_edit.return_value = False
        with self.assertRaisesRegex(RuntimeError, 'enter editing'):
            self.run_conform()
        self.sub.get_mesh_for_body_conforming_from_template.assert_not_called()
        self.sub.remove_object_to_edit.assert_not_called()

    def test_uv_failure_or_empty_vertices_never_falls_back(self):
        for result in [('failure', self.vertices), ('success', [])]:
            with self.subTest(result=result):
                self.sub.reset_mock()
                self.sub.get_mesh_for_body_conforming_from_template.return_value = result
                with self.assertRaisesRegex(RuntimeError, 'UV correspondence'):
                    self.run_conform()
                self.sub.get_mesh_for_body_conforming_from_template.assert_called_once()
                self.assertIs(self.sub.get_mesh_for_body_conforming_from_template.call_args.args[-1], True)
                self.sub.get_joints_for_body_conforming_from_template.assert_not_called()
                self.sub.conform_body_to_target.assert_not_called()
                self.assert_cleanup()

    def test_invalid_joints_abort_before_conform(self):
        for result in [('failure', [1], [2]), ('success', [], []),
                       ('success', [1], []), ('success', [], [2]), ('success', [1], [2, 3])]:
            with self.subTest(result=result):
                self.sub.reset_mock()
                self.sub.get_joints_for_body_conforming_from_template.return_value = result
                with self.assertRaisesRegex(RuntimeError, 'joint extraction'):
                    self.run_conform()
                self.sub.conform_body_to_target.assert_not_called()
                self.assert_cleanup()

    def test_conform_false_does_not_commit_save_or_export(self):
        self.sub.conform_body_to_target.return_value = False
        with self.assertRaisesRegex(RuntimeError, 'returned False'):
            self.run_conform()
        self.sub.commit_body_state.assert_not_called()
        self.ue.EditorAssetLibrary.save_asset.assert_not_called()
        self.exporter.assert_not_called()
        self.assert_cleanup()

    def test_save_false_does_not_export(self):
        self.ue.EditorAssetLibrary.save_asset.return_value = False
        with self.assertRaisesRegex(RuntimeError, 'save failed'):
            self.run_conform()
        self.exporter.assert_not_called()
        self.assert_cleanup()

    def test_missing_empty_failed_outside_or_multiple_body_exports_fail(self):
        empty = self.body.parent / 'Empty_Body.fbx'
        empty.touch()
        outside = self.root / 'Outside_Body.fbx'
        outside.write_bytes(b'outside')
        variants = [[], [dict(fbx=str(self.body), ok=False)],
                    [dict(fbx=str(empty), ok=True)],
                    [dict(fbx=str(self.body.parent / 'Missing_Body.fbx'), ok=True)],
                    [dict(fbx=str(outside), ok=True)],
                    [dict(fbx=str(self.body), ok=True)] * 2]
        for exports in variants:
            with self.subTest(exports=exports):
                self.sub.reset_mock()
                self.exporter.return_value = exports
                with self.assertRaisesRegex(RuntimeError, 'body FBX'):
                    self.run_conform()
                self.assert_cleanup()

    def test_cleanup_on_native_and_export_exceptions(self):
        for operation in (self.sub.get_mesh_for_body_conforming_from_template,
                          self.sub.commit_body_state, self.exporter):
            with self.subTest(operation=operation):
                self.sub.reset_mock()
                operation.side_effect = RuntimeError('native exception')
                with self.assertRaisesRegex(RuntimeError, 'native exception'):
                    self.run_conform()
                self.assert_cleanup()
                operation.side_effect = None

    def test_main_records_done_or_fail_and_always_quits(self):
        helper = SimpleNamespace(export_character_meshes=self.exporter, import_static_mesh=self.importer)
        for success in (True, False):
            with self.subTest(success=success):
                self.ue.SystemLibrary.quit_editor.reset_mock()
                self.sub.conform_body_to_target.return_value = success
                with patch.dict('sys.modules', unreal=self.ue, ue_mh_export=helper), \
                        patch.dict(os.environ, UE_MH_TEMPLATE_ARGS=json.dumps(self.args)), \
                        patch.object(wrapper.sys, 'path', list(wrapper.sys.path)):
                    wrapper.main()
                receipt = Path(self.args['log']).read_text(encoding='utf8')
                self.assertIn('DONE ' if success else 'FAIL ', receipt)
                self.assertNotIn('FAIL ' if success else 'DONE ', receipt)
                self.ue.SystemLibrary.quit_editor.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
