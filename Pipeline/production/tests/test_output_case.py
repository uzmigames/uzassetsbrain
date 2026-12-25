"""Output patterns match file names case-sensitively: on Windows maps/*ORM*.png must not register Body_Normal.png."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run  # noqa: E402


class OutputCaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=run.ROOT / '_tmp')
        self.out = Path(self.tmp.name)
        (self.out / 'maps').mkdir()
        for name in ('Body_BaseColor.png', 'Body_Normal.png', 'Body_ORM.png'):
            (self.out / 'maps' / name).write_bytes(name.encode())
        outputs = {'orm': 'maps/*ORM*.png', 'normal': 'maps/*Normal*.png'}
        self.prod = SimpleNamespace(stage_def=lambda piece, stage: {'outputs': outputs})

    def tearDown(self):
        self.tmp.cleanup()

    def test_collect_matches_names_case_sensitively(self):
        artifacts, missing = run.Production.collect(self.prod, 'P', 'paint', self.out)
        self.assertEqual(missing, [])
        self.assertEqual([Path(a['path']).name for a in artifacts['orm']], ['Body_ORM.png'])
        self.assertEqual([Path(a['path']).name for a in artifacts['normal']], ['Body_Normal.png'])

    def test_artifact_resolves_a_registration_made_case_insensitively(self):
        items = [{'path': 'X/maps/Body_Normal.png'}, {'path': 'X/maps/Body_ORM.png'}]
        prod = SimpleNamespace(stage_def=self.prod.stage_def,
                               state=lambda piece, stage: {'status': 'done', 'artifacts': {'orm': items}})
        self.assertEqual(run.Production.artifact(prod, 'P', 'paint', 'orm').name, 'Body_ORM.png')


if __name__ == '__main__':
    unittest.main()
