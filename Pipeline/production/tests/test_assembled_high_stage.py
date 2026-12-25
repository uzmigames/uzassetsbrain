"""Source registration checks for the assembled-high production adapter."""
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from Pipeline.production.assembled_high_stage import validate_sources
from Pipeline.production.run import sha256


class Sources(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source = root / 'high.blend'
        self.source.write_bytes(b'original high')
        self.reference = root / 'ref.png'
        self.reference.write_bytes(b'reference')
        self.production = Mock()
        self.production.stages.return_value = [{'id': 'high'}]
        self.production.creature = root
        self.production.refs = {'canonical': 'ref.png'}
        self.production.pieces = [{'id': 'Body', 'kind': 'body'}, {'id': 'Assembly', 'kind': 'assembly'}]
        self.production.assembled_config.return_value = ({'prerequisites': {'body': 'high'}}, 'Assembly')
        self.production.state.return_value = {'artifacts': {'high': [{'path': str(self.source), 'sha256': sha256(self.source)}]}}
        self.manifest = {'inventory': ['Body'], 'parts': [{'id': 'Body', 'source': str(self.source),
                         'sha256': sha256(self.source), 'source_status': 'pass'}],
                         'reference': {'path': str(self.reference), 'sha256': sha256(self.reference)}}

    def test_complete_registered_source(self):
        validate_sources(self.production, self.manifest)
        self.production.assembled_inputs.assert_called_once()

    def test_missing_duplicate_and_unregistered_sources(self):
        for change in ('duplicate', 'unregistered', 'failed'):
            manifest = copy.deepcopy(self.manifest)
            if change == 'duplicate': manifest['inventory'] *= 2
            if change == 'unregistered': manifest['parts'][0]['source'] = str(self.reference)
            if change == 'failed': manifest['parts'][0]['source_status'] = 'fail'
            with self.assertRaises(ValueError): validate_sources(self.production, manifest)

    def test_changed_source_and_wrong_reference(self):
        self.source.write_bytes(b'changed high')
        with self.assertRaises(ValueError): validate_sources(self.production, self.manifest)
        self.source.write_bytes(b'original high')
        self.manifest['reference']['path'] = str(self.source)
        with self.assertRaises(ValueError): validate_sources(self.production, self.manifest)


if __name__ == '__main__':
    unittest.main()
