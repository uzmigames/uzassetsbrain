import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, PropertyMock, patch

from Pipeline.production import run


class PruneProvenanceTest(unittest.TestCase):
    def setUp(self):
        scratch = run.ROOT / '_tmp'
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.creature = Path(self.temp.name)
        self.stage = self.creature / 'Project/Body/Stages/low_uv'
        self.old, self.current = self.stage / 'a1', self.stage / 'a2'
        self.old.mkdir(parents=True)
        self.current.mkdir()
        self.source = self.old / 'low.blend'
        self.hair = self.old / 'Hair_Opacity.png'
        self.junk = self.old / 'unused.bin'
        for file in (self.source, self.hair, self.junk):
            file.write_bytes(b'fixture')
        self.production = run.Production.__new__(run.Production)
        self.production.creature = self.creature
        self.production.pieces = [{'id': 'Body'}]
        events_patch = patch.object(run.Production, 'events', new_callable=PropertyMock)
        self.event_mock = events_patch.start()
        self.addCleanup(events_patch.stop)
        self.event_mock.return_value = []
        self.production.stages = Mock(return_value=[{'id': 'low_uv'}])
        self.production.state = Mock(return_value={'attempt': 2, 'status': 'done'})
        self.production.attempt_dir = lambda piece, stage, attempt: self.stage / f'a{attempt}'
        self.production.append = Mock()

    def test_kept_source_and_transitive_hair_survive(self):
        dependency = self.old / 'report.json'
        dependency.write_text(json.dumps({'hair_atlas': [{'path': str(self.hair)}]}),encoding='utf-8')
        (self.current / 'report.json').write_text(json.dumps({'source': {
            'source': {'path': str(self.source.relative_to(run.ROOT))},
            'report': {'path': str(dependency.relative_to(self.creature))}}}),encoding='utf-8')
        self.production.prune('Body', 'low_uv', 2)
        self.assertTrue(self.source.exists())
        self.assertTrue(self.hair.exists())
        self.assertFalse(self.junk.exists())

    def test_active_candidate_in_another_stage_protects_source(self):
        active = self.creature / 'Project/Body/Stages/bake/a1'
        active.mkdir(parents=True)
        (active / 'inputs.json').write_text(json.dumps({'inputs':[str(self.source),str(self.hair)]}),encoding='utf-8')
        self.production.stages.return_value = [{'id':'low_uv'},{'id':'bake'}]
        self.production.state.side_effect = lambda piece, stage: {'attempt':2,'status':'done'} if stage=='low_uv' else {'attempt':1,'status':'open'}
        self.production.attempt_dir = lambda piece, stage, attempt: self.stage/f'a{attempt}' if stage=='low_uv' else active
        self.production.prune('Body','low_uv',2)
        self.assertTrue(self.source.exists())
        self.assertTrue(self.hair.exists())
        self.assertFalse(self.junk.exists())

    def test_incomplete_manifest_defers_all_deletion(self):
        (self.current/'report.json').write_text('{',encoding='utf-8')
        self.production.prune('Body','low_uv',2)
        self.assertTrue(self.junk.exists())
        self.production.append.assert_not_called()

    def test_prior_accepted_candidate_dependencies_survive(self):
        accepted = self.creature/'Project/Body/Stages/paint/a1'
        accepted.mkdir(parents=True)
        (accepted/'report.json').write_text(json.dumps({'source':str(self.source)}),encoding='utf-8')
        self.event_mock.return_value=[{'action':'review','piece':'Body','stage':'paint','data':{'attempt':1,'passed':True}}]
        self.production.attempt_dir=lambda piece,stage,attempt: self.stage/f'a{attempt}' if stage=='low_uv' else accepted
        self.production.prune('Body','low_uv',2)
        self.assertTrue(self.source.exists())
        self.assertFalse(self.junk.exists())


if __name__ == '__main__':
    unittest.main()
