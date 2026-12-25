"""Terminal publication adoption preserves the live prefix and requires exact engine acceptance."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixture

run = fixture.run


class FinalStageAdoption(unittest.TestCase):
    prod = fixture.RunCase.prod
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    tearDown = fixture.RunCase.tearDown

    def setUp(self):
        fixture.RunCase.setUp(self)
        self.recipe['owner_checkpoint_after'] = 'engine_check'
        self.recipe['required_pieces'] = {}
        self.recipe['lanes']['requires'] = {}
        high = self.recipe['kinds']['body']['stages'][0]
        self.recipe['kinds']['body']['stages'] = [high,
            {'id': 'low_uv', 'mode': 'interactive', 'time_box_h': 1,
             'instructions': ['write low.blend'], 'outputs': {'low': 'low.blend'}},
            {'id': 'engine_check', 'mode': 'auto', 'time_box_h': 1,
             'argv': [fixture.PY, str(self.dir / 'tool.py'), '{out}', 'engine.json'],
             'outputs': {'receipt': 'engine.json'}}]
        self.write_recipe()
        self.init(('00-Body:body:Body',))
        self.prod().open_next()
        self.prod().open_next()
        self.final = {'id': 'final', 'mode': 'interactive', 'time_box_h': 0.25,
                      'instructions': ['publish accepted delivery and write final-manifest.json'],
                      'outputs': {'manifest': 'final-manifest.json'}}

    def candidate(self):
        candidate = deepcopy(self.recipe)
        candidate['kinds']['body']['stages'].append(deepcopy(self.final))
        return candidate

    def adopt(self, candidate, alternate=True):
        path = self.recipes / ('with-final.json' if alternate else 'humanoid.json')
        path.write_text(json.dumps(candidate))
        return self.prod().decide(panel=True, adopt_recipe=True, recipe=str(path) if alternate else None)

    def test_reviewed_append_preserves_open_prefix_and_records_final(self):
        before = self.prod()
        events = deepcopy(before.events)
        states = {s: before.state('00-Body', s) for s in ('high', 'low_uv', 'engine_check')}
        self.assertIn('RECIPE ADOPTED', self.adopt(self.candidate()))
        p = self.prod()
        self.assertEqual(events, p.events[:len(events)])
        self.assertEqual(states, {s: p.state('00-Body', s) for s in states})
        self.assertTrue(any(e['action'] == 'panel' for e in p.events[len(events):]))
        self.assertFalse(any(e['action'] == 'invalidated' for e in p.events[len(events):]))
        out = p.attempt_dir('00-Body', 'low_uv', 1)
        (out / 'low.blend').write_text('unchanged-prefix fixture')
        p.submit()
        self.prod().open_next()
        self.assertEqual(self.prod().current()[2]['status'], 'awaiting_owner')
        with self.assertRaises(run.Blocked):
            self.prod().open_next()
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'final')
        p = self.prod()
        with self.assertRaisesRegex(run.Blocked, 'current engine_check artifacts'):
            p.finish('00-Body', 'final', 1, p.attempt_dir('00-Body', 'final', 1))
        self.assertFalse(p.history('00-Body', 'final'))
        self.prod().accept(fixture.OWNER[0])
        accepted_engine = self.prod().state('00-Body', 'engine_check')
        engine_history = deepcopy(self.prod().history('00-Body', 'engine_check'))
        self.prod().open_next()
        p = self.prod()
        self.assertIn('ALLOWED', p.can('00-Body', 'final'))
        self.assertIn('FAILED', p.submit())  # Publication omitted its required manifest.
        p = self.prod()
        self.assertEqual(p.state('00-Body', 'final')['status'], 'failed')
        self.assertFalse(p.state('00-Body', 'final')['artifacts'])
        self.assertTrue(p.accepted('00-Body', 'engine_check'))
        self.assertEqual(p.state('00-Body', 'engine_check'), accepted_engine)
        self.assertEqual(p.history('00-Body', 'engine_check'), engine_history)
        p.open_next()
        p = self.prod()
        self.assertEqual(p.state('00-Body', 'final')['attempt'], 2)
        out = p.attempt_dir('00-Body', 'final', 2)
        (out / 'final-manifest.json').write_text('{"published":true}')
        p.submit()
        p = self.prod()
        self.assertEqual(p.state('00-Body', 'final')['status'], 'done')
        self.assertEqual(len(p.state('00-Body', 'final')['artifacts']['manifest']), 1)
        results = [e for e in p.history('00-Body', 'final') if e['action'] == 'result']
        self.assertEqual([e['data']['passed'] for e in results], [False, True])
        self.assertEqual(results[0]['data']['artifacts']['manifest'], [])
        self.assertEqual(p.history('00-Body', 'engine_check'), engine_history)
        run.Production.check_chain(p.data)

    def test_same_path_append_supported(self):
        self.assertIn('RECIPE ADOPTED', self.adopt(self.candidate(), alternate=False))
        self.assertEqual(self.prod().state('00-Body', 'low_uv')['status'], 'open')

    def test_append_does_not_bypass_panel_refusal(self):
        with patch.object(run.Production, 'panel_decision', return_value=(False, {}, ['denied'], self.dir, None)):
            self.assertIn('DECISION REFUSED', self.adopt(self.candidate()))
        self.assertNotIn('final', [s['id'] for s in self.prod().stages('00-Body')])

    def test_prefix_changes_removal_reorder_and_extra_additions_refused(self):
        for mutation in ('edit', 'remove', 'reorder', 'extra', 'wrong_checkpoint'):
            for alternate in (True, False):
                with self.subTest(mutation=mutation, alternate=alternate):
                    candidate = self.candidate()
                    stages = candidate['kinds']['body']['stages']
                    if mutation == 'edit':
                        stages[1]['time_box_h'] = 2
                    elif mutation == 'remove':
                        stages.pop(0)
                    elif mutation == 'reorder':
                        stages[0], stages[1] = stages[1], stages[0]
                    elif mutation == 'extra':
                        stages.append(dict(self.final, id='extra'))
                    else:
                        candidate['owner_checkpoint_after'] = 'low_uv'
                    original = self.prod().path.read_bytes()
                    with self.assertRaisesRegex(run.Invalid, 'preserve existing piece kinds and stage order'):
                        self.adopt(candidate, alternate)
                    self.assertEqual(self.prod().path.read_bytes(), original)
                    self.write_recipe()

    def test_stale_engine_acceptance_cannot_authorize_final(self):
        p = self.prod()
        with patch.object(p, 'accepted', return_value=False):
            with self.assertRaisesRegex(run.Blocked, 'current engine_check artifacts'):
                p.require_final_acceptance('00-Body', 'final')


if __name__ == '__main__':
    unittest.main()
