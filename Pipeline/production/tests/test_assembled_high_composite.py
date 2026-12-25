"""Composite assembly must retain every registered source object, through fit."""
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from Pipeline.production import assembled_high_stage as stage


class CompositeInventory(unittest.TestCase):
    def setUp(self):
        self.production = Mock()
        self.production.stages.return_value = [{'id': 'source'}, {'id': 'fit'}]
        self.production.state.return_value = {'artifacts': {'report': [
            {'path': 'registered/high/report.json', 'sha256': 'pinned'}]}}
        self.report = {'method': 'composite', 'high': {'components': [
            {'name': 'Head_Skin__000'}, {'name': 'Head_Hair__000'}, {'name': 'Head_Hair__001'}]}}
        self.part = {'id': 'Head', 'source': 'fit/placed.blend', 'instances': [
            {'object': item['name']} for item in self.report['high']['components']]}
        for target, value in ((stage, 'sha256'), (Path, 'is_file'), (Path, 'read_text')):
            mocked = patch.object(target, value)
            result = mocked.start()
            self.addCleanup(mocked.stop)
            setattr(self, value, result)
        self.sha256.return_value = 'pinned'
        self.is_file.return_value = True
        self.read_text.side_effect = lambda **kw: json.dumps(self.report)

    def check(self):
        stage.validate_composite_instances(self.production, self.part)

    def test_complete_inventory_from_registered_source_not_fit_report(self):
        self.check()
        self.production.state.assert_called_once_with('Head', 'source')

    def test_omission_duplicate_extra_and_unknown_rejected(self):
        original = list(self.part['instances'])
        for instances in (original[:2], original + original[:1],
                          original[:2] + original[:1], original[:2] + [{'object': 'Other'}]):
            with self.subTest(instances=instances):
                self.part['instances'] = instances
                with self.assertRaisesRegex(ValueError, 'every composite object exactly once'):
                    self.check()

    def test_missing_and_changed_report_rejected(self):
        self.is_file.return_value = False
        with self.assertRaisesRegex(ValueError, 'source report'):
            self.check()
        self.is_file.return_value = True
        self.sha256.return_value = 'changed'
        with self.assertRaisesRegex(ValueError, 'source report'):
            self.check()

    def test_report_must_be_registered_unambiguously(self):
        self.production.state.return_value = {'artifacts': {'report': []}}
        with self.assertRaisesRegex(ValueError, 'one registered source report'):
            self.check()

    def test_empty_duplicate_or_unnamed_inventory_rejected(self):
        for components in ([], [{'name': 'X'}, {'name': 'X'}], [{}]):
            with self.subTest(components=components):
                self.report['high']['components'] = components
                with self.assertRaisesRegex(ValueError, 'object inventory'):
                    self.check()

    def test_legacy_source_method_keeps_repeated_instances(self):
        self.report['method'] = 'meshy'
        self.part['instances'] *= 2
        self.check()

    def test_legacy_recipe_without_source_stage_unchanged(self):
        self.production.stages.return_value = [{'id': 'high'}]
        self.check()
        self.production.state.assert_not_called()


if __name__ == '__main__':
    unittest.main()
