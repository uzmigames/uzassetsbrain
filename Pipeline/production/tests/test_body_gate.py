"""No high without a dummy, no low on a body that nobody looked at."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import test_run as fixture
from test_run import run

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import body_gate

LOOK = [f'{k}=ok, reads as real' for part in body_gate.LOOK.values() for k in part]


def check(folder, ok=True, **more):
    d = Path(folder) / 'Docs/body'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'body-sheet.jpg').write_bytes(b'sheet')
    row = dict(key='calf_girth', say='calf', value=41, low=40, high=50, ok=ok)
    base = dict(sha256='model', sheet='body-sheet.jpg', sheet_sha256=body_gate.digest(d / 'body-sheet.jpg'), parts=['leg', 'hand'],
                photos={s: True for part in body_gate.BESIDE.values() for s in part}, checks={'leg_l': {'rows': [row]}})
    (d / 'body-check.json').write_text(json.dumps(dict(base, **more)))


class RecordCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def sign(self, **k):
        return body_gate.sign(self.c, **dict(dict(maker='new-legs', reviewer='fable', look=LOOK), **k))

    def test_nothing_there_does_not_go_on(self):
        self.assertIn('no look', body_gate.missing(self.c)[0])

    def test_a_good_body_seen_by_another_goes_on(self):
        check(self.c)
        self.assertEqual(self.sign(), [])

    def test_numbers_alone_pass_nothing(self):
        check(self.c)
        self.assertEqual(len(self.sign(look=[])), len(LOOK))
        self.assertTrue(self.sign(look=[x.replace('ok, reads as real', 'ok') for x in LOOK]))
        check(self.c, sheet_sha256=None)
        self.assertIn('numbers alone', self.sign()[0])

    def test_one_fault_seen_holds_it_although_the_numbers_are_inside(self):
        check(self.c)
        left = self.sign(look=[x if x[:4] != 'toes' else 'toes=fault, tips under the foot' for x in LOOK])
        self.assertEqual(len(left), 1)
        self.assertIn('toes', left[0])

    def test_the_maker_does_not_judge_his_own_body(self):
        check(self.c)
        self.assertTrue(self.sign(reviewer='New-Legs'))

    def test_a_number_outside_needs_its_own_reason(self):
        check(self.c, ok=False)
        self.assertIn('leg_l.calf_girth', self.sign()[0])
        self.assertEqual(self.sign(on_purpose=['leg.calf_girth=heroic man, approved concept']), [])

    def test_a_side_without_photograph_holds(self):
        check(self.c, photos={'leg-front': True})
        self.assertTrue(self.sign())

    def test_a_new_model_needs_a_new_look(self):
        check(self.c)
        self.sign()
        check(self.c, sha256='another')
        self.assertIn('look again', body_gate.missing(self.c)[0])

    def test_goat_legs_are_said_to_be_goat_legs(self):
        self.assertTrue(self.sign(animal=True, note='goat'))
        self.assertEqual(self.sign(animal=True, note='goat legs and claws, laid beside four photographs of goats'), [])
        self.assertEqual(body_gate.guide_missing(self.c), [])

    def test_the_high_needs_the_dummy(self):
        self.assertTrue(body_gate.guide_missing(self.c))
        (self.c / 'Docs/body').mkdir(parents=True)
        (self.c / 'Docs/body/limb-guide-v1.jpg').write_bytes(b'x')
        self.assertEqual(body_gate.guide_missing(self.c), [])

    def test_the_command_of_the_check_ends_with_an_error(self):
        self.assertEqual(body_gate.main([str(self.c), 'check']), 1)

    def test_only_two_legged_factory_bodies_and_nothing_already_opened(self):
        r = dict(archetype='humanoid_factory_v2', slice_kind='body')
        self.assertTrue(body_gate.applies(r, 'body', 'low_uv', False))
        self.assertTrue(body_gate.applies(r, 'body', 'source', False))
        self.assertFalse(body_gate.applies(r, 'body', 'low_uv', True))
        self.assertFalse(body_gate.applies(r, 'body', 'paint', False))
        self.assertFalse(body_gate.applies(r, 'weapon', 'low_uv', False))
        self.assertFalse(body_gate.applies(dict(r, archetype='quadruped_factory_v1'), 'body', 'low_uv', False))

    def test_the_one_recipe_goes_by_the_body_of_the_contract(self):
        """Every kind of body, each with the planted fault: nobody made a dummy, nobody looked."""
        r = dict(archetype='creature', slice_kind='body')
        f = self.c / 'contract.json'
        for held, body in ((True, dict(legs=2, arms=2)), (True, dict(legs=2)), (True, dict(legs=2, wings=2, arms=0)), (True, dict(legs=0, arms=2)), (True, dict(legs=4, arms=2)),
                           (False, dict(legs=4)), (False, dict(legs=6, arms=0)), (False, dict(legs=0, tails=1)),
                           (True, dict(heads=1)), (True, dict(legs='two')), (True, dict(legs=True))):
            f.write_text(json.dumps(dict(construction_counts=body)))
            for stage in ('source', 'low_uv'):
                self.assertEqual(body_gate.applies(r, 'body', stage, False, f), held, (body, stage))
            self.assertFalse(body_gate.applies(r, 'body', 'low_uv', True, f))
            self.assertFalse(body_gate.applies(r, 'hand_item', 'low_uv', False, f))
        self.assertTrue(body_gate.applies(r, 'body', 'source', False, self.c / 'none.json'))
        self.assertTrue(body_gate.applies(r, 'body', 'source', False))


@unittest.skipUnless(hasattr(run.Production, 'body_form'), 'the door in run.py waits for a yes: Docs/analysis/anatomy/03-the-gate.md')
class RunnerCase(unittest.TestCase):
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    init = fixture.RunCase.init
    prod = fixture.RunCase.prod

    def setUp(self):
        fixture.RunCase.setUp(self)
        stage = lambda name: dict(id=name, mode='interactive', time_box_h=4, instructions=['work in {out}'], outputs={'board': 'review/board-*.png'})
        self.recipe.update(archetype='humanoid_factory_v2', owner_checkpoint_after='engine_check', required_pieces={}, lanes={},
                           kinds={'body': {'stages': [stage(s) for s in ('source', 'bake', 'paint', 'engine_check', 'final')]}})
        self.write_recipe()
        self.init(pieces=('00-Body:body:G_Body',))

    def test_the_runner_holds_the_high_and_opens_it_with_the_dummy(self):
        with self.assertRaises(run.Blocked) as held:
            self.prod().open_next('00-Body')
        self.assertIn('no dummy', str(held.exception))
        self.assertEqual(self.prod().state('00-Body', 'source')['attempts_used'], 0)          # nothing spent by it
        d = self.prod().creature / 'Docs/body'
        d.mkdir(parents=True)
        (d / 'limb-guide.png').write_bytes(b'x')
        self.prod().open_next('00-Body')
        self.assertEqual(self.prod().state('00-Body', 'source')['status'], 'open')

    def test_the_runner_holds_the_stage_after_the_high_until_the_look(self):
        p = self.prod()
        with self.assertRaises(run.Blocked) as held:
            p.body_form('00-Body', 'bake')
        self.assertIn('no look at the bare body', str(held.exception))
        body_gate.sign(p.creature, 'maker', 'fable', note='goat legs and claws beside photographs of goats', animal=True)
        p.body_form('00-Body', 'bake')

    def test_the_runner_reads_the_body_from_the_contract_of_the_one_recipe(self):
        p = self.prod()
        p.recipe, p.refs = dict(p.recipe, archetype='creature'), dict(p.refs, contract='Concept/contract.json')
        contract = p.creature / 'Concept/contract.json'
        for body, held in ((dict(legs=2, arms=2), True), (dict(legs=2, wings=2), True), (dict(legs=4), False), (dict(legs=0, arms=0), False)):
            contract.write_text(json.dumps(dict(construction_counts=body)))
            for stage, says in (('source', 'no dummy'), ('bake', 'no look at the bare body')):
                if held:
                    with self.assertRaisesRegex(run.Blocked, says):
                        p.body_form('00-Body', stage)
                else:
                    p.body_form('00-Body', stage)


if __name__ == '__main__':
    unittest.main()
