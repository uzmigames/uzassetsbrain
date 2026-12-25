"""A rigid-fit gate receives the attempt's fit/source-index-map.npz when the placed object is a covered cut."""
import json
import os
import unittest

import test_run as fixture
from test_run import PY, run

# Stands in for the gate: writes its own argv as the verdict, so the test sees what the runner passed.
ECHO = ('import json, sys\n'
        'out = sys.argv[sys.argv.index("--output") + 1]\n'
        'json.dump({"status": "pass", "argv": sys.argv[1:]}, open(out, "w"))\n')


class IndexMapCase(unittest.TestCase):
    setUp = fixture.RunCase.setUp
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    prod = fixture.RunCase.prod

    def gate(self, out):
        stage = self.recipe['kinds']['body']['stages'][0]
        (self.dir / 'echo_gate.py').write_text(ECHO)
        stage['gates'] = [{'id': 'rigid_fit', 'argv': [PY, str(self.dir / 'echo_gate.py'), run.RIGID_FIT_GATE,
                                                      '--output', '{out}/qa/v.json'],
                           'verdict': '{out}/qa/v.json', 'pass': [{'key': 'status', 'equals': 'pass'}]}]
        self.write_recipe()
        self.init()
        p = self.prod()
        (out / 'qa').mkdir(parents=True, exist_ok=True)
        piece, stage_id = '00-Body', stage['id']
        results, failures = p.run_gates(piece, stage_id, out, p.params(piece, stage_id, 1), {}, dict(os.environ))
        return results[0], failures, json.loads((out / 'qa' / 'v.json').read_text())['argv']

    def test_ordinary_fit_unchanged(self):
        out = self.dir / 'attempt'
        result, failures, argv = self.gate(out)
        self.assertEqual(failures, [])
        self.assertNotIn('--index-map', argv)
        self.assertNotIn('sidecars', result)

    def test_cut_copy_passes_its_map_and_pins_it(self):
        out = self.dir / 'attempt'
        (out / 'fit').mkdir(parents=True)
        (out / 'fit' / 'source-index-map.npz').write_bytes(b'map')
        result, failures, argv = self.gate(out)
        self.assertEqual(failures, [])
        self.assertEqual(argv[argv.index('--index-map') + 1], str(out / 'fit' / 'source-index-map.npz'))
        self.assertEqual(list(result['sidecars'].values()), [run.sha256(out / 'fit' / 'source-index-map.npz')])

    def test_map_changed_during_gate_fails(self):
        global ECHO
        out = self.dir / 'attempt'
        (out / 'fit').mkdir(parents=True)
        (out / 'fit' / 'source-index-map.npz').write_bytes(b'map')
        saved = ECHO
        ECHO += 'open(sys.argv[sys.argv.index("--index-map") + 1], "wb").write(b"other")\n'
        try:
            result, failures, _ = self.gate(out)
        finally:
            ECHO = saved
        self.assertFalse(result['passed'])
        self.assertIn('source-index map changed', failures[0])


if __name__ == '__main__':
    unittest.main()
