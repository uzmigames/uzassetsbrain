import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / 'mcp'))
import run  # noqa: E402
import guard_hook  # noqa: E402

PY = sys.executable
# A stage tool: writes each NAME (or NAME=CONTENT) inside the attempt folder; "FAIL" exits 1.
TOOL = r'''
import sys, pathlib
out = pathlib.Path(sys.argv[1])
for item in sys.argv[2:]:
    if item == "FAIL":
        sys.exit(1)
    name, _, content = item.partition("=")
    p = out / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(content or name)
'''
# The reviewer panel's command line: prompt out_dir model... --img image...
PANEL = r'''
import json, os, sys, pathlib
a = sys.argv[1:]
images = []
if "--img" in a:
    i = a.index("--img"); images = a[i + 1:]; a = a[:i]
    assert images and all(pathlib.Path(x).exists() for x in images), images
prompt, out, *models = a
out = pathlib.Path(out); status = {}
text = pathlib.Path(prompt).read_text()
requirements = next((json.loads(line[len('REFERENCE_CHECKS: '):]) for line in text.splitlines()
                     if line.startswith('REFERENCE_CHECKS: ')), None)
stage_checks = next((json.loads(line[len('STAGE_CHECKS: '):]) for line in text.splitlines()
                     if line.startswith('STAGE_CHECKS: ')), None)
for m in models:
    if m == os.environ.get("PANEL_SKIP"):
        status[m] = {"status": "failed"}
        continue
    if m == os.environ.get("PANEL_QUOTA"):
        (out / (m.replace("/", "_").replace(".", "-") + ".md")).write_text(
            'FAILED: HTTP Error 503: Service Unavailable {"error":{"message":"[429]: The usage limit has been reached"}}')
        status[m] = {"status": "failed"}
        continue
    response = os.environ.get("REVIEW_VERDICT", '{"pass": true, "differences": []}')
    by_model = json.loads(os.environ.get("REVIEW_CROSS_BY_MODEL" if 'CROSS-READING ROUND' in text
                                         else "REVIEW_BY_MODEL", '{}') or '{}')
    response = by_model.get(m, response)
    if requirements is not None and not os.environ.get('REFERENCE_RAW_VERDICT'):
        vote = json.loads(response)
        vote['checked'] = [dict(r, observation='Synthetic fixture observes distinct labeled geometry for ' + r['label']) for r in requirements]
        response = json.dumps(vote)
    if stage_checks is not None and not os.environ.get('STAGE_RAW_VERDICT'):
        vote = json.loads(response)
        vote['checks'] = [{'item': i, 'images': stage_checks['images'],
                          'observation': 'Synthetic fixture preserves labeled geometry in every assigned view.'}
                         for i in stage_checks['items']]
        response = json.dumps(vote)
    (out / (m.replace("/", "_").replace(".", "-") + ".md")).write_text(response)
    status[m] = {"status": "ok"}
(out / "_status.json").write_text(json.dumps(status))
sys.exit(int(os.environ.get("PANEL_EXIT", "0")))
'''
OWNER = ['"ficou bom pode seguir" (looks good, go on)', 'tenta mais uma vez com calma', 'pode adotar a receita nova']


def image(path, rgb=(0, 0, 0)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.full((8, 8, 3), rgb, np.uint8)).save(path)


class RunCase(unittest.TestCase):
    def test_numeric_max_gate(self):
        for value, expected in [(1e-7, True), (1e-6, True), (2e-6, False),
                                (float('nan'), False), (float('inf'), False), (True, False), ('0', False)]:
            self.assertEqual(run.Production.condition_holds({'error': value}, {'key': 'error', 'max': 1e-6})[0], expected)

    def test_failed_max_gate_reports_its_limit(self):
        # a max gate that fails is reported, not a KeyError
        low_uv = self.recipe['kinds']['body']['stages'][1]
        low_uv['params'] = {'verdict': '{"n": 5}'}
        low_uv['gates'] = [{'id': 'a0', 'verdict': '{out}/low/v.json', 'pass': [{'key': 'n', 'max': 1}]}]
        self.write_recipe()
        self.init()
        self.prod().open_next('00-Body')
        self.assertIn('n = 5, needs <= 1', self.prod().open_next('00-Body'))

    def assembled_recipe(self, after_fit=()):
        self.recipe['assembly_kind'] = 'assembly'
        self.recipe['kinds']['assembly'] = {'stages': [
            {'id': 'fit_check', 'mode': 'missing', 'time_box_h': 1, 'build': 'final assembly', 'outputs': {}}]}
        source = self.recipe['kinds']['separate_part']['stages'][0]
        source['outputs'] = {'high': 'high/*.blend'}
        source['argv'] = [PY, str(self.dir / 'tool.py'), '{out}', 'high/e.blend']
        self.recipe['kinds']['separate_part']['stages'].append(
            {'id': 'fit', 'mode': 'auto', 'time_box_h': 1, 'argv': [PY, str(self.dir / 'tool.py'), '{out}', 'fit.blend'],
             'outputs': {'placed': 'fit.blend'}})
        self.recipe['kinds']['separate_part']['stages'].extend(after_fit)
        self.write_recipe()
        self.init()
        checkpoint = {'id': 'assembled_high', 'mode': 'interactive', 'time_box_h': 1, 'attempts': 2,
                      'instructions': ['Render all fitted highs'], 'tools': [],
                      'outputs': {'scene': 'assembly.blend', 'board': 'board.png', 'report': 'report.json'},
                      'gates': [{'id': 'fit', 'verdict': '{out}/report.json',
                                 'pass': [{'key': 'status', 'equals': 'pass'}]}],
                      'review': {'images': ['ref:canonical', 'output:board'],
                                 'reviewers': 'default', 'checklist': ['All parts have correct proportion and fit']}}
        self.recipe['kinds']['assembly']['stages'].insert(0, checkpoint)
        self.recipe['assembled_high_checkpoint'] = {'stage': 'assembled_high',
                                                   'prerequisites': {'body': 'high', 'separate_part': 'fit'}}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)

    def pass_assembled(self):
        self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        self.prod().open_next('Eyes')
        self.prod().open_next('Assembly')
        out = self.prod().attempt_dir('Assembly', 'assembled_high', 1)
        (out / 'assembly.blend').write_text('assembled fixture')
        (out / 'report.json').write_text('{"status":"pass"}')
        image(out / 'board.png')
        self.prod().submit('Assembly')
        self.prod().review('Assembly')

    def test_assembled_checkpoint_blocks_downstream_until_exact_review(self):
        self.assembled_recipe()
        self.prod().open_next('00-Body')
        with self.assertRaises(run.Blocked):
            self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        self.prod().open_next('Eyes')
        self.prod().open_next('Assembly')
        out = self.prod().attempt_dir('Assembly', 'assembled_high', 1)
        (out / 'assembly.blend').write_text('assembled fixture')
        (out / 'report.json').write_text('{"status":"pass"}')
        image(out / 'board.png')
        self.prod().submit('Assembly')
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'low_uv')
        self.prod().review('Assembly')
        self.assertTrue(self.prod().assembled_ready())
        self.assertIn('FAILED 00-Body/low_uv', self.prod().open_next('00-Body'))

    def test_owner_continuation_releases_assembled_checkpoint(self):
        self.assembled_recipe()
        self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        self.prod().open_next('Eyes')
        self.prod().open_next('Assembly')
        out = self.prod().attempt_dir('Assembly', 'assembled_high', 1)
        (out / 'assembly.blend').write_text('assembled fixture')
        (out / 'report.json').write_text('{"status":"pass"}')
        image(out / 'board.png')
        self.prod().submit('Assembly')
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass":false,"differences":["cape edge beside the arm"]}'):
            self.prod().review('Assembly')
        self.assertFalse(self.prod().assembled_ready())
        self.assertIn('OWNER-AUTHORIZED CONTINUATION',
                      self.prod().accept(OWNER[0], continue_with_deviations=True, piece='Assembly'))
        p = self.prod()
        self.assertTrue(p.state('Assembly', 'assembled_high')['owner_continued'])
        self.assertTrue(p.assembled_ready())
        self.assertIn('FAILED 00-Body/low_uv', p.open_next('00-Body'))

    def test_adoption_after_checkpoint_prerequisites_keeps_assembly(self):
        self.assembled_recipe(after_fit=[{'id': 'low_uv', 'mode': 'missing', 'time_box_h': 1, 'build': 'part low',
                                          'outputs': {}}])
        self.pass_assembled()
        self.assertTrue(self.prod().assembled_ready())
        stages = self.recipe['kinds']['separate_part']['stages']
        stages[-1] = {'id': 'low_uv', 'mode': 'missing', 'time_box_h': 1.5, 'build': 'part low, route fixed', 'outputs': {}}
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(None, panel=True, adopt_recipe=True))
        self.assertTrue(self.prod().assembled_ready())
        self.assertEqual(self.prod().state('Assembly', 'assembled_high')['status'], 'done')
        # an invalidation the earlier rule made for this adoption is restored, keeping the accepted history
        with self.assertRaises(run.Blocked):
            self.prod().restore_assembly()
        self.prod().append('invalidated', 'Assembly', 'assembled_high', reason=['recipe changed for this stage or an earlier one'])
        self.assertFalse(self.prod().assembled_ready())
        self.assertIn('RESTORED', self.prod().restore_assembly())
        self.assertTrue(self.prod().assembled_ready())
        self.assertEqual(self.prod().state('Assembly', 'assembled_high')['status'], 'done')
        self.prod().append('invalidated', 'Assembly', 'assembled_high', reason=['assembled high inputs changed'])
        with self.assertRaises(run.Blocked):
            self.prod().restore_assembly()

    def test_slice_change_without_lane_dependency_keeps_other_pieces_and_restore(self):
        # stylized recipe: no lane requires the slice, so changing a later slice stage keeps
        # every other piece; an invalidation the old flat-order rule made for that adoption is restored
        self.through_paint_recipe()
        self.recipe['lanes']['requires'] = {}
        self.write_recipe()
        self.init()
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        self.prod().decide(OWNER[0], adopt_recipe=True)
        self.prod().open_next('Eyes')
        self.prod().review('Eyes')
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        self.recipe['kinds']['body']['stages'][-1]['build'] = 'a ROM tool, route fixed'
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(OWNER[2], adopt_recipe=True))
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        self.prod().append('invalidated', 'Eyes', 'source', reason=['recipe changed for this stage or an earlier one'])
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'pending')
        self.assertIn('Eyes/source', self.prod().restore_adoption())
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        # a second call finds nothing left to restore
        self.assertIn('no part stage', self.prod().restore_adoption())

    def test_adoption_that_brings_back_the_old_stage_restores_it(self):
        # chain quadruped 2026-12-21: a candidate recipe changed only the source review text and reopened the accepted
        # high; a later adoption that defines the source exactly as before restores it, the changed stage stays open
        self.through_paint_recipe()
        self.recipe['lanes']['requires'] = {}
        self.write_recipe()
        self.init()
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        self.prod().decide(OWNER[0], adopt_recipe=True)
        self.prod().open_next('Eyes')
        self.prod().review('Eyes')
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        source = self.recipe['kinds']['separate_part']['stages'][0]
        original = dict(source['review'])
        source['review'] = dict(original, checklist=['source construction, judged on the boards'])
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(OWNER[2], adopt_recipe=True))
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'pending')
        self.assertIn('no part stage', self.prod().restore_adoption())
        source['review'] = original
        self.recipe['kinds']['separate_part']['stages'][-1]['build'] = 'rig adapter, route fixed'
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(OWNER[1], adopt_recipe=True))
        self.assertIn('Eyes/source', self.prod().restore_adoption())
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        self.assertIn('no part stage', self.prod().restore_adoption())

    def test_changed_assembled_input_invalidates_approval_and_retains_budget(self):
        self.assembled_recipe()
        self.pass_assembled()
        before = self.prod().state('Assembly', 'assembled_high')
        self.prod().append('invalidated', 'Eyes', 'source', reason=['new fit input'])
        self.prod().open_next('Eyes')
        self.assertFalse(self.prod().assembled_ready())
        after = self.prod().state('Assembly', 'assembled_high')
        self.assertEqual(after['attempts_used'], before['attempts_used'])
        self.assertEqual(after['deadline'], before['deadline'])
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'low_uv')
        self.assertIn('attempt 2/2', self.prod().open_next('Assembly'))

    def test_assembled_rejects_mixed_source_uv_and_missing_piece(self):
        self.assembled_recipe()
        for change in ('mixed', 'missing'):
            p = self.prod()
            if change == 'mixed':
                p.recipe['kinds']['separate_part']['stages'][0]['outputs']['uv_report'] = 'uv.json'
            else:
                del p.recipe['assembled_high_checkpoint']['prerequisites']['separate_part']
            with self.assertRaises(run.Invalid):
                p.assembled_config()

    def test_assembly_prepend_keeps_existing_attempt_path(self):
        self.assembled_recipe()
        p = self.prod()
        historical = self.creature / 'Project/Assembly/Stages/01-fit_check/a1'
        p.append('open', 'Assembly', 'fit_check', attempt=1, dir=run.rel(historical), token='old', tools={})
        self.assertEqual(p.attempt_dir('Assembly', 'fit_check', 1), historical)
        self.assertEqual(p.attempt_dir('Assembly', 'fit_check', 2), historical.parent / 'a2')

    def test_stale_assembly_blocks_already_open_paint_and_submit(self):
        self.assembled_recipe()
        self.pass_assembled()
        self.prod().open_next('00-Body')
        self.prod().open_next('00-Body')
        self.prod().open_next('00-Body')
        before = self.prod().state('00-Body', 'paint')
        self.assertEqual(before['status'], 'open')
        self.prod().append('invalidated', 'Eyes', 'fit', reason=['new placement'])
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'paint')
        with self.assertRaises(run.Blocked):
            self.prod().submit('00-Body')
        after = self.prod().state('00-Body', 'paint')
        self.assertEqual(after['attempts_used'], before['attempts_used'])
        self.assertEqual(after['deadline'], before['deadline'])

    def test_changed_input_before_assembly_review_cannot_receive_old_pass(self):
        self.assembled_recipe()
        self.prod().open_next('00-Body')
        self.prod().open_next('Eyes')
        self.prod().open_next('Eyes')
        self.prod().open_next('Assembly')
        out = self.prod().attempt_dir('Assembly', 'assembled_high', 1)
        (out / 'assembly.blend').write_text('assembled fixture')
        (out / 'report.json').write_text('{"status":"pass"}')
        image(out / 'board.png')
        self.prod().submit('Assembly')
        self.prod().append('invalidated', 'Eyes', 'fit', reason=['new placement'])
        with self.assertRaises(run.Blocked):
            self.prod().review('Assembly')
        self.assertFalse(self.prod().assembled_ready())
        self.assertFalse(any(e['action'] == 'review' for e in self.prod().lifetime('Assembly', 'assembled_high')))

    def test_assembly_configuration_cannot_skip_fit_or_insert_other_stage(self):
        self.assembled_recipe()
        p = self.prod()
        p.recipe['assembled_high_checkpoint']['prerequisites']['separate_part'] = 'source'
        with self.assertRaisesRegex(run.Invalid, 'requires fit'):
            p.assembled_config()
        self.recipe['kinds']['body']['stages'].insert(0, {'id': 'random', 'mode': 'missing', 'time_box_h': 1})
        self.write_recipe()
        with self.assertRaisesRegex(run.Invalid, 'stage order'):
            self.prod().decide(OWNER[2], adopt_recipe=True)

    def test_parallel_lanes_adopt_events_of_other_pieces_only(self):
        self.init()
        stale, other = self.prod(), self.prod()
        other.append('note', 'Eyes', 'source', text='other lane')
        stale.append('note', '00-Body', 'high', text='this lane')
        self.assertEqual([(e['piece'], e['data']['text']) for e in self.prod().events[-2:]],
                         [('Eyes', 'other lane'), ('00-Body', 'this lane')])
        late, same = self.prod(), self.prod()
        same.append('note', '00-Body', 'high', text='same piece')
        with self.assertRaisesRegex(run.Blocked, 'changed under this command'):
            late.append('note', '00-Body', 'high', text='late')
        global_late, lane = self.prod(), self.prod()
        lane.append('note', 'Eyes', 'source', text='lane')
        with self.assertRaisesRegex(run.Blocked, 'changed under this command'):
            global_late.append('note', None, None, text='global')
        run.Production.check_chain(self.prod().data)

    def test_empty_attempt_folder_left_by_a_blocked_command_is_reused(self):
        self.init()
        out = self.prod().attempt_dir('00-Body', 'high', 1)
        out.mkdir(parents=True)
        self.assertIn('PASSED 00-Body/high attempt 1', self.prod().open_next())
        busy = self.prod().attempt_dir('00-Body', 'low_uv', 1)
        busy.mkdir(parents=True)
        (busy / 'stray.txt').write_text('stray')
        with self.assertRaisesRegex(run.Invalid, 'without a ledger entry'):
            self.prod().open_next()
        self.assertIn('SET ASIDE', self.prod().set_aside_orphan())
        self.assertFalse(busy.exists())
        moved = list((self.prod().creature / 'Temp' / 'orphan-attempts').glob('*/stray.txt'))
        self.assertEqual([m.read_text() for m in moved], ['stray'])
        self.assertIn('00-Body/low_uv attempt 1', self.prod().open_next())
        run.Production.check_chain(self.prod().data)

    def test_owner_words_change_a_piece_texture_sets(self):
        self.init()
        with self.assertRaisesRegex(run.Blocked, 'not in the owner'):
            self.prod().set_texture_sets('00-Body', ['G_Skin', 'G_Hair'], 'words nobody said')
        with self.assertRaisesRegex(run.Invalid, 'already used by another piece'):
            self.prod().set_texture_sets('00-Body', ['G_Skin', 'G_Eyes'], OWNER[0])
        with self.assertRaisesRegex(run.Invalid, 'unique and safe'):
            self.prod().set_texture_sets('00-Body', ['G Skin'], OWNER[0])
        self.assertIn("['G_Body'] -> ['G_Skin', 'G_Hair']",
                      self.prod().set_texture_sets('00-Body', ['G_Skin', 'G_Hair'], OWNER[0]))
        p = self.prod()
        self.assertEqual(next(x['texture_sets'] for x in p.pieces if x['id'] == '00-Body'), ['G_Skin', 'G_Hair'])
        self.assertEqual(next(x['texture_sets'] for x in p.pieces if x['id'] == 'Eyes'), ['G_Eyes'])
        self.assertEqual(p.expand('{texture_sets}', '00-Body', 'low_uv', self.dir, {}), 'G_Skin,G_Hair')
        self.assertEqual(p.events[0]['data']['pieces'][0]['texture_sets'], ['G_Body'])   # the init record stays
        with self.assertRaisesRegex(run.Blocked, 'already has'):
            p.set_texture_sets('00-Body', ['G_Skin', 'G_Hair'], OWNER[0])
        run.Production.check_chain(self.prod().data)

    def test_auto_attempt_whose_result_was_not_recorded_is_submitted_from_its_own_outputs(self):
        self.init()
        p = self.prod()
        piece, stage, _ = p.current()
        out = p.attempt_dir(piece, stage, 1)
        out.mkdir(parents=True)
        p.append('open', piece, stage, attempt=1, dir=run.rel(out), params={}, mode='auto', copies={},
                 tools=p.tool_files(piece, stage, out, {}), token='fixture')
        with self.assertRaisesRegex(run.Blocked, 'no finished tool output'):
            self.prod().submit()
        (out / 'tool.log').write_text('the tool ran')
        with self.assertRaisesRegex(run.Blocked, 'no finished tool output'):
            self.prod().submit()
        (out / 'high').mkdir()
        (out / 'high/h.blend').write_text('h')
        with self.assertRaisesRegex(run.Blocked, 'run.py submit'):
            self.prod().open_next()
        self.assertIn('PASSED 00-Body/high attempt 1', self.prod().submit())
        result = [e for e in self.prod().events if e['action'] == 'result'][-1]
        self.assertTrue(result['data']['resumed'])

    def test_cli_init_defaults_to_the_creature_recipe(self):
        with patch.object(run, 'init', return_value='fixture init') as initialize:
            self.assertEqual(run.main(['init', str(self.creature), '--piece', '00-Body:body:Body']), 0)
        self.assertEqual(initialize.call_args.args[1], 'creature')

    def test_the_default_recipe_opens_a_humanoid_at_its_source(self):
        source = HERE.parents[1] / 'recipes/creature.json'
        (self.recipes / source.name).write_text(source.read_text(encoding='utf-8'), encoding='utf-8')
        creature, refs = self.dir / 'Creatures/Undead/Lean Humanoid', []
        for index, name in enumerate(json.loads(source.read_text(encoding='utf-8'))['required_refs']):
            path = f'Concept/{name}.' + ('json' if name in ('parts_plan', 'contract') else 'png')
            if path.endswith('png'):
                image(creature / path, (index * 30, 0, 0))
            else:
                (creature / path).write_text(json.dumps({'height_m': 1.8, 'pieces': {}, 'construction_counts': {'legs': 2, 'arms': 2}}))
            refs.append(f'{name}={path}')
        run.init(str(creature), 'creature', ['00-Body:body:Body'], refs)
        self.assertEqual([(piece, stage) for piece, stage, _ in run.Production(creature).available()], [('00-Body', 'source')])

    def test_the_default_recipe_refuses_a_contract_that_does_not_count_the_legs(self):
        source = HERE.parents[1] / 'recipes/creature.json'
        (self.recipes / source.name).write_text(source.read_text(encoding='utf-8'), encoding='utf-8')
        creature, refs = self.dir / 'Creatures/Undead/Walker', []
        for name in json.loads(source.read_text(encoding='utf-8'))['required_refs']:
            (creature / 'Concept').mkdir(parents=True, exist_ok=True)
            (creature / f'Concept/{name}.json').write_text(json.dumps({'height_m': 1.8}))
            refs.append(f'{name}=Concept/{name}.json')
        with self.assertRaisesRegex(run.Invalid, 'kind of body'):
            run.init(str(creature), 'creature', ['00-Body:body:Body'], refs)

    def test_a_mount_brings_its_saddle_and_its_rider_a_lance_after_the_body(self):
        source = HERE.parents[1] / 'recipes/creature.json'
        (self.recipes / source.name).write_text(source.read_text(encoding='utf-8'), encoding='utf-8')
        creature, refs = self.dir / 'Creatures/Mounts/Mule', []
        for index, name in enumerate(json.loads(source.read_text(encoding='utf-8'))['required_refs']):
            path = f'Concept/{name}.' + ('json' if name in ('parts_plan', 'contract') else 'png')
            if path.endswith('png'):
                image(creature / path, (index * 30, 0, 0))
            else:
                (creature / path).write_text(json.dumps({'height_m': 1.8, 'pieces': {}, 'construction_counts': {'legs': 4}}))
            refs.append(f'{name}={path}')
        run.init(str(creature), 'creature', ['20-Saddle:hard_part:Saddle', '10-Lance:hand_item:Lance', '00-Body:body:Body'], refs)
        p = run.Production(creature)
        self.assertEqual([d['id'] for d in p.pieces], ['00-Body', '10-Lance', '20-Saddle'])
        self.assertEqual([(piece, stage) for piece, stage, _ in p.available()], [('00-Body', 'source')], 'the body goes first')
        self.assertEqual([s['id'] for s in p.stages('20-Saddle')][-2:], ['paint', 'rig'])
        self.assertEqual([s['id'] for s in p.stages('10-Lance')][-1], 'paint')

    def parts_creature(self, name, plan=True):
        creature = self.dir / 'Creatures/Undead' / name
        refs = {'canonical': 'Concept/front.png', 'apose_front': 'Concept/a-front.png', 'apose_back': 'Concept/a-back.png',
                'apose_side': 'Concept/a-side.png', 'apose_three_quarter': 'Concept/a-tq.png'}
        for index, path in enumerate(refs.values()):
            image(creature / path, (index * 30, 0, 0))
        if plan:
            (creature / 'Concept/Parts').mkdir(parents=True)
            (creature / 'Concept/Parts/plan.json').write_text(json.dumps({'height_m': 1.8, 'pieces': {}}))
            refs['parts_plan'] = 'Concept/Parts/plan.json'
        return creature, [f'{k}={v}' for k, v in refs.items()]

    @patch.object(run, 'archived_tools', lambda stage: [])      # a record: init refuses it today, its structure still holds
    def test_review_transport_preserves_originals_order_and_budget(self):
        images = []
        rng = np.random.default_rng(41)
        for index in range(3):
            path = self.dir / f'noise-{index}.png'
            Image.fromarray(rng.integers(0, 256, (1100, 1300, 3), dtype=np.uint8)).save(path)
            images.append(path)
        hashes = [run.sha256(p) for p in images]
        labels = ['output:board front', 'output:board back', 'output:closes hand']
        paths, record = run.stage_review_transport(images, labels, self.dir)
        self.assertEqual(hashes, [run.sha256(p) for p in images])
        self.assertEqual([m['label'] for m in record['mapping']], labels)
        self.assertEqual([m['source'] for m in record['mapping']], list(map(str, images)))
        self.assertLessEqual(sum(p.stat().st_size for p in paths), 2_500_000)
        self.assertTrue(all(max(m['proxy_dimensions']) <= 1024 for m in record['mapping']))
        self.assertTrue(all(m['source_dimensions'] == [1300, 1100] for m in record['mapping']))
        too_small = self.dir / 'too-small'
        too_small.mkdir()
        with self.assertRaisesRegex(run.Blocked, 'readable transport budget'):
            run.stage_review_transport(images, labels, too_small, raw_budget=1000)

    def test_small_review_keeps_original_paths(self):
        image(self.dir / 'small.png')
        paths, record = run.stage_review_transport([self.dir / 'small.png'], ['ref:canonical'], self.dir)
        self.assertEqual(paths, [self.dir / 'small.png'])
        self.assertIsNone(record)
        self.assertFalse((self.dir / 'transport').exists())

    def setUp(self):
        with patch.object(tempfile, "tempdir", str(run.ROOT / "_tmp")):
            self.tmp = tempfile.TemporaryDirectory()
        d = self.dir = Path(self.tmp.name)
        (d / 'tool.py').write_text(TOOL)
        (d / 'panel.py').write_text(PANEL)
        transcripts = d / 'transcripts'
        transcripts.mkdir()
        (transcripts / 's.jsonl').write_text('\n'.join(json.dumps({'type': 'user', 'message': {'content': q}}) for q in OWNER))
        os.environ['UZ_OWNER_TRANSCRIPTS'] = str(transcripts)
        self.creature = d / 'Creatures/Undead/Walker'
        image(self.creature / 'Concept/front.png')
        self.recipes = d / 'recipes'
        self.recipes.mkdir()
        tool = [PY, str(d / 'tool.py'), '{out}']
        self.recipe = {
            'schema': 'production-recipe-v1', 'slice_kind': 'body', 'owner_checkpoint_after': 'paint',
            'required_pieces': {'separate_part': ['eyes']}, 'required_refs': ['canonical'],
            'reviewers_default': ['a/one', 'b/two.1'],
            'kinds': {
                'body': {'stages': [
                    {'id': 'high', 'mode': 'auto', 'time_box_h': 2, 'argv': tool + ['high/h.blend'], 'outputs': {'high': 'high/*.blend'}},
                    {'id': 'low_uv', 'mode': 'auto', 'time_box_h': 2, 'argv': tool + ['low/l.blend', 'low/v.json={param:verdict}'],
                     'params': {'verdict': '{"status": "fail"}'}, 'repair_params': {'verdict': '{"status": "pass"}'},
                     'outputs': {'low': 'low/*.blend'},
                     'gates': [{'id': 'a0', 'verdict': '{out}/low/v.json', 'pass': [{'key': 'status', 'equals': 'pass'}]}]},
                    {'id': 'paint', 'mode': 'interactive', 'time_box_h': 4, 'instructions': ['paint in {out}'], 'tools': ['stack'],
                     'copy_inputs': {'low': 'low_uv.low'}, 'outputs': {'board': 'review/board-*.png'},
                     'review': {'images': ['ref:canonical', 'input:high.high', 'output:board'], 'reviewers': 'default', 'checklist': ['matches']}},
                    {'id': 'rig', 'mode': 'missing', 'time_box_h': 1, 'build': 'a ROM tool', 'outputs': {}}]},
                'separate_part': {'stages': [
                    {'id': 'source', 'mode': 'auto', 'time_box_h': 1, 'timeout_min': 5, 'argv': tool + ['low/e.blend'], 'outputs': {'low': 'low/*.blend'}}]}},
            'lanes': {'after_checkpoint': True, 'requires': {'separate_part': ['body/high']}}}
        # the review lists the high's .blend as an image only to prove input: resolution; the fake panel checks paths exist
        self.write_recipe()
        self.old = (run.RECIPES, run.PANEL)
        run.RECIPES, run.PANEL = self.recipes, d / 'panel.py'

    def tearDown(self):
        run.RECIPES, run.PANEL = self.old
        run.now = lambda: datetime.now(timezone.utc)
        for key in ('UZ_OWNER_TRANSCRIPTS', 'REVIEW_VERDICT', 'PANEL_EXIT', 'STAGE_RAW_VERDICT', 'PANEL_SKIP', 'PANEL_QUOTA'):
            os.environ.pop(key, None)
        self.tmp.cleanup()

    def write_recipe(self):
        (self.recipes / 'humanoid.json').write_text(json.dumps(self.recipe))

    def test_a_stage_with_an_archived_tool_is_not_started_and_names_the_recipe_that_replaces_it(self):
        good = json.loads(json.dumps(self.recipe))
        self.recipe['kinds']['body']['stages'][0]['argv'][1:1] = ['Pipeline/low/old.py']
        self.write_recipe()
        (self.recipes / 'humanoid_engine_20261225.json').write_text(json.dumps(good))
        self.init()                                                                       # started while the tool was in its place
        (self.dir / 'archive/low').mkdir(parents=True)
        (self.dir / 'archive/low/old.py').write_text('')
        with patch.object(run, 'ARCHIVE', self.dir / 'archive'):
            with self.assertRaises(run.Blocked) as blocked:
                self.prod().open_next('00-Body')
            self.assertRegex(str(blocked.exception), r'^00-Body/high: archived.*Pipeline/low/old\.py.*humanoid_engine_20261225\.json replaces humanoid\.json: run\.py decide .*--adopt-recipe --recipe .*$')
            self.assertEqual(self.prod().state('00-Body', 'high')['attempts_used'], 0)
            image(self.dir / 'Creatures/Undead/Ghast/Concept/front.png')
            with self.assertRaisesRegex(run.Invalid, 'A new model takes humanoid_engine_20261225'):
                run.init(str(self.dir / 'Creatures/Undead/Ghast'), 'humanoid', ['00-Body:body:G_Body', 'Eyes:separate_part:G_Eyes'], ['canonical=Concept/front.png'])

    def init(self, pieces=('00-Body:body:G_Body', 'Eyes:separate_part:G_Eyes')):
        result = run.init(str(self.creature), 'humanoid', list(pieces), ['canonical=Concept/front.png'])
        package = {'schema': 'reference-package-v1', 'canonical': 'Concept/front.png',
                   'equipped': {'front': 'Concept/front.png'}, 'anatomy': {}, 'details': {}, 'pieces': {},
                   'contract': 'Concept/contract.json'}
        for index, (group, name) in enumerate([('anatomy', 'front'), ('anatomy', 'back'), ('anatomy', 'side'),
                                                ('details', 'face'), ('details', 'hand_front'), ('details', 'hand_back')], 1):
            path = f'Concept/{group}-{name}.png'
            image(self.creature / path, (index * 20, 0, 0))
            package[group][name] = path
        (self.creature / 'Concept/contract.json').write_text(json.dumps({'height_m': 1.8, 'construction': 'Test construction contract'}))
        (self.creature / 'Concept/reference-package.json').write_text(json.dumps(package))
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": true, "differences": []}', PANEL_EXIT='0'):
            self.prod().references('Concept/reference-package.json')
        return result

    def prod(self):
        return run.Production(str(self.creature))

    def to_paint(self):
        self.init()
        self.prod().open_next()                        # high passes
        self.assertIn('FAILED 00-Body/low_uv attempt 1', self.prod().open_next())
        self.assertIn('PASSED 00-Body/low_uv attempt 2', self.prod().open_next())
        self.assertIn('OPEN 00-Body/paint', self.prod().open_next())
        image(self.prod().attempt_dir('00-Body', 'paint', 1) / 'review/board-front.png')

    # ---- init ------------------------------------------------------------------------------------------------
    def test_init_rules(self):
        refs = ['canonical=Concept/front.png']
        bad = [['Eyes:separate_part:E'], ['00-Body:body:B'], ['00-Body:body', 'Eyes:separate_part:E'],
               ['00-Body:body:B', '00-body:separate_part:E', 'Eyes:separate_part:F'], ['../x:body:B', 'Eyes:separate_part:E'],
               ['00-Body'], ['00-Body:body:B', 'Eyes:separate_part:B']]
        for pieces in bad:
            with self.assertRaises(run.Invalid, msg=pieces):
                run.init(str(self.creature), 'humanoid', pieces, refs)
        with self.assertRaises(run.Invalid):
            run.init(str(self.creature), 'humanoid', ['00-Body:body:B', 'Eyes:separate_part:E'], [])
        run.init(str(self.creature), 'humanoid', ['Eyes:separate_part:E', '00-Body:body:B'], refs)
        self.assertEqual([p['id'] for p in self.prod().pieces], ['00-Body', 'Eyes'])      # the recipe orders the pieces
        (self.creature / 'Project/production.json').unlink()
        run.init(str(self.creature), 'humanoid', ['00-Body:body:B'], refs, ['eyes=painted eyes on a mask'])
        with self.assertRaises(run.Blocked):
            self.init()

    # ---- sequence, gates, review, checkpoint -----------------------------------------------------------------
    def test_sequence_review_and_checkpoint(self):
        self.to_paint()
        p = self.prod()
        attempt = p.attempt_dir('00-Body', 'paint', 1)
        self.assertTrue((attempt / 'l.blend').exists())                   # copy_inputs cloned the low
        self.assertIn('ALLOWED', p.can('00-Body', 'paint'))
        with self.assertRaises(run.Blocked):
            p.can('00-Body', 'rig')
        self.assertIn('-> run.py review', self.prod().submit())
        self.assertTrue(self.prod().review().startswith('REVIEW PASSED'))
        with self.assertRaises(run.Blocked) as caught:
            self.prod().open_next()
        self.assertIn('slice checkpoint', str(caught.exception))
        with self.assertRaises(run.Blocked):
            self.prod().accept('ficou ótimo, pode seguir')                  # not something the owner wrote
        self.prod().accept('ficou bom pode seguir')
        with self.assertRaises(run.Blocked) as caught:
            self.prod().open_next()
        self.assertIn('no canonical tool yet', str(caught.exception))

    def test_done_stage_drops_the_failed_attempts_binaries(self):
        self.to_paint()
        p = self.prod()
        failed, passed = p.attempt_dir('00-Body', 'low_uv', 1), p.attempt_dir('00-Body', 'low_uv', 2)
        self.assertFalse((failed / 'low/l.blend').exists())
        self.assertTrue((failed / 'low/v.json').exists() and (failed / 'tool.log').exists())
        self.assertTrue((passed / 'low/l.blend').exists())
        self.assertEqual(p.events[-2]['action'], 'pruned')                # recorded, then paint opened

    def test_gate_needs_exit_zero_and_fresh_verdict(self):
        self.recipe['kinds']['body']['stages'][0]['gates'] = [
            {'id': 'g', 'argv': [PY, '-c', 'import sys; sys.exit(1)'], 'verdict': '{out}/high/h.blend.json',
             'pass': [{'key': 'status', 'equals': 'pass'}]}]
        self.recipe['kinds']['body']['stages'][0]['argv'] += ['high/h.blend.json={param:v}']
        self.recipe['kinds']['body']['stages'][0]['params'] = {'v': '{"status": "pass"}'}
        self.write_recipe()
        self.init()
        out = self.prod().open_next()
        self.assertIn('gate exited 1', out)

    def test_review_preserves_orphan_transport_and_uses_new_round_directory(self):
        self.to_paint()
        self.prod().submit()
        attempt = self.prod().attempt_dir('00-Body', 'paint', 1)
        orphan = attempt / 'review-3'
        orphan.mkdir()
        evidence = orphan / 'transport.json'
        evidence.write_text('orphan transport evidence')
        self.assertIn('REVIEW PASSED', self.prod().review())
        self.assertEqual(evidence.read_text(), 'orphan transport evidence')
        starts = [e for e in self.prod().history('00-Body', 'paint') if e['action'] == 'review_started']
        self.assertEqual(len(starts), 1)
        self.assertTrue(starts[0]['data']['dir'].endswith('/review-4'))

    def test_review_rules(self):
        self.to_paint()
        self.prod().submit()
        os.environ['REVIEW_VERDICT'] = '{"pass": true, "differences": ["cavities are flat"]}'
        self.assertIn('REVIEW FAILED', self.prod().review())          # pass with an open difference is not a pass
        self.prod().open_next()
        image(self.prod().attempt_dir('00-Body', 'paint', 2) / 'review/board-front.png')
        self.prod().submit()
        os.environ['REVIEW_VERDICT'] = '{"pass": true, "differences": []}'
        os.environ['PANEL_EXIT'] = '3'
        result = self.prod().review()
        self.assertIn('panel exited 3', result)
        self.assertIn('REVIEW NOT COMPLETED', result)                    # infrastructure: no verdict, no attempt spent
        os.environ.pop('PANEL_EXIT')
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["1. cavities are flat"]}'
        self.assertIn('REVIEW FAILED', self.prod().review())
        with self.assertRaises(run.Blocked) as caught:                  # two attempts spent
            self.prod().open_next()
        self.assertIn('only their decision reopens it', str(caught.exception))
        with self.assertRaises(run.Blocked):
            self.prod().decide('try again please', attempts=1)          # not the owner's words
        self.prod().decide('tenta mais uma vez com calma', attempts=1)
        self.assertIn('OPEN 00-Body/paint attempt 3/3', self.prod().open_next())

    def test_stage_review_refuses_empty_pass(self):
        self.to_paint()
        self.prod().submit()
        with patch.dict(os.environ, STAGE_RAW_VERDICT='1'):
            result = self.prod().review()
        self.assertIn('REVIEW NOT COMPLETED', result)
        self.assertIn('every checklist item exactly once', result)
        self.assertFalse(self.prod().history('00-Body', 'paint')[-1]['data']['passed'])

    def malformed_stage_review(self, real_failure=False):
        self.to_paint()
        self.prod().submit()
        original = run.subprocess.run
        def malformed(cmd, **kwargs):
            result = original(cmd, **kwargs)
            out = Path(cmd[3])
            answer = out / 'a_one.md'
            vote = json.loads(answer.read_text())
            vote['checks'] += [vote['checks'][0]]
            answer.write_text(json.dumps(vote))
            if real_failure:
                (out / 'b_two-1.md').write_text(json.dumps({'pass': False, 'differences': ['visible missing jaw']}))
            return result
        with patch.object(run.writer_ownership, 'run', side_effect=malformed):
            self.prod().review()

    def test_format_completion_reuses_valid_vote_and_preserves_attempt(self):
        self.malformed_stage_review()
        p = self.prod()
        before = p.state('00-Body', 'paint')
        self.assertEqual(before['status'], 'awaiting_review')
        history = p.history('00-Body', 'paint')
        old = history[-1]
        old_answer = p.attempt_dir('00-Body', 'paint', 1) / 'review-1/a_one.md'
        original_hash = run.sha256(old_answer)
        self.assertIn('REVIEW PASSED', p.review())
        started = next(e for e in reversed(p.events) if e['action'] == 'review_started')
        self.assertEqual(started['data']['reviewers'], ['a/one'])
        self.assertEqual(started['data']['reused_verdicts'], ['b/two.1'])
        self.assertEqual(p.events[-1]['data']['format_completion_of'], old['hash'])
        self.assertEqual(run.sha256(old_answer), original_hash)
        self.assertEqual(p.state('00-Body', 'paint')['attempts_used'], before['attempts_used'])

    def test_format_completion_never_waives_real_failure(self):
        self.malformed_stage_review(real_failure=True)
        with self.assertRaises(run.Blocked):
            self.prod().review()

    def test_format_completion_requires_unchanged_candidate(self):
        self.malformed_stage_review()
        image(self.prod().attempt_dir('00-Body', 'paint', 1) / 'review/board-front.png', (1, 2, 3))
        with self.assertRaises(run.Blocked):
            self.prod().review()

    def test_duplicate_completion_stays_invalid_and_has_no_second_retry(self):
        self.malformed_stage_review()
        duplicate = (self.prod().attempt_dir('00-Body', 'paint', 1) / 'review-1/a_one.md').read_text()
        with patch.dict(os.environ, STAGE_RAW_VERDICT='1', REVIEW_VERDICT=duplicate):
            self.assertIn('REVIEW FAILED', self.prod().review())
        with self.assertRaises(run.Blocked):
            self.prod().review()

    def test_owner_can_resume_only_format_after_expired_stage(self):
        self.malformed_stage_review()
        p = self.prod()
        before = p.state('00-Body', 'paint')
        resumed = run.now() + timedelta(days=1)
        with patch.object(run, 'now', return_value=resumed):
            self.assertEqual(p.state('00-Body', 'paint')['status'], 'blocked')
            result = p.review('00-Body', OWNER[1], resumed.isoformat(), (resumed + timedelta(minutes=10)).isoformat())
            self.assertIn('REVIEW PASSED', result)
            after = p.state('00-Body', 'paint')
            self.assertEqual(after['attempts_max'], before['attempts_max'])
            self.assertEqual(after['attempts_used'], before['attempts_used'])
            self.assertEqual(after['deadline'], before['deadline'])
            with self.assertRaises(run.Blocked):
                p.review('00-Body', OWNER[1], resumed.isoformat(), (resumed + timedelta(minutes=10)).isoformat())

    def test_owner_format_window_never_grants_more_than_ten_minutes(self):
        self.malformed_stage_review()
        p = self.prod()
        before = list(p.events)
        start = run.now()
        with self.assertRaises(run.Blocked):
            p.review('00-Body', OWNER[1], start.isoformat(), (start + timedelta(minutes=11)).isoformat())
        self.assertEqual(p.events, before)

    def with_review_report(self):
        stage = self.recipe['kinds']['body']['stages'][2]
        stage['outputs']['metrics'] = 'report.json'
        stage['review']['reports'] = {'metrics': {'hair.crossings_after': 'integer', 'sets.*.density.*': 'number'}}
        stage['gates'] = [{'id': 'hair', 'verdict': '{out}/report.json',
                          'pass': [{'key': 'hair.crossings_after', 'equals': 0}]}]
        self.write_recipe()
        self.to_paint()
        report = self.prod().attempt_dir('00-Body', 'paint', 1) / 'report.json'
        report.write_text(json.dumps({'hair': {'crossings_after': 0}, 'sets': {'Bone': {'density': [30, 33, 35]}}}))
        self.prod().submit()
        return report

    def test_stage_review_pass_saves_checks_and_current_report(self):
        self.with_review_report()
        self.assertIn('REVIEW PASSED', self.prod().review())
        history = self.prod().history('00-Body', 'paint')
        started = next(e for e in history if e['action'] == 'review_started')
        fields = started['data']['report_evidence']['reports'][0]['fields']
        self.assertEqual(fields['hair.crossings_after'], 0)
        self.assertEqual(fields['sets.Bone.density.0'], 30)
        prompt = (run.ROOT / started['data']['dir'] / 'prompt.md').read_text()
        self.assertIn('STAGE_REPORTS:', prompt)
        self.assertIn('not artistic approval', prompt)
        review = next(e for e in history if e['action'] == 'review')
        self.assertTrue(all(v['checks'] for v in review['data']['verdicts'].values()))

    def test_stage_review_refuses_report_changed_during_panel(self):
        report = self.with_review_report()
        real_run = run.subprocess.run

        def mutate_after_panel(*args, **kwargs):
            result = real_run(*args, **kwargs)
            report.write_text('{}')
            return result

        with patch.object(run.writer_ownership, 'run', side_effect=mutate_after_panel):
            result = self.prod().review()
        self.assertIn('REVIEW FAILED', result)
        self.assertIn('report evidence changed during panel review', result)

    def test_stage_review_refuses_transported_image_changed_during_panel(self):
        self.with_review_report()
        real_run = run.subprocess.run

        def proxies(images, labels, directory, raw_budget=2_500_000):
            folder = Path(directory) / 'transport'
            folder.mkdir()
            out = []
            for index, source in enumerate(images):
                proxy = folder / f'{index:03d}.jpg'
                proxy.write_bytes(Path(source).read_bytes())
                out.append(proxy)
            return out, {'schema': 'stage-review-transport-v1', 'mapping': [str(p) for p in out]}

        def mutate_proxy_after_panel(cmd, *args, **kwargs):
            result = real_run(cmd, *args, **kwargs)
            if '--img' in cmd:
                Path(cmd[cmd.index('--img') + 1]).write_bytes(b'changed proxy')
            return result

        with patch.object(run, 'stage_review_transport', side_effect=proxies), \
             patch.object(run.writer_ownership, 'run', side_effect=mutate_proxy_after_panel):
            result = self.prod().review()
        self.assertIn('REVIEW FAILED', result)
        self.assertIn('transported review image changed during panel review', result)

    def test_unanswered_reviewer_repeats_the_review_without_failing_the_attempt(self):
        self.with_review_report()
        os.environ['PANEL_SKIP'] = 'b/two.1'
        try:
            result = self.prod().review()
        finally:
            del os.environ['PANEL_SKIP']
        self.assertIn('REVIEW NOT COMPLETED', result)
        self.assertEqual(self.prod().state('00-Body', 'paint')['status'], 'awaiting_review')
        self.assertIn('REVIEW PASSED', self.prod().review())

    def test_unanswered_reviewer_with_a_failing_verdict_is_a_failed_review(self):
        self.with_review_report()
        os.environ['PANEL_SKIP'] = 'b/two.1'
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["1. concrete defect"]}'
        try:
            result = self.prod().review()
        finally:
            del os.environ['PANEL_SKIP']
        self.assertIn('REVIEW FAILED', result)
        self.assertEqual(self.prod().state('00-Body', 'paint')['status'], 'failed')

    def with_composite_report(self):
        stage = self.recipe['kinds']['body']['stages'][2]
        stage['outputs']['report'] = 'source-report.json'
        self.write_recipe()
        self.to_paint()
        out = self.prod().attempt_dir('00-Body', 'paint', 1)
        (out / 'source-report.json').write_text(json.dumps({'status': 'pass', 'method': 'composite', 'high': {
            'composite_sha256': 'c' * 64,
            'components': [{'name': n, 'component': n.split('__')[0], 'vertices': 8, 'triangles': 12,
                            'local_geometry_uv_digest': 'd' * 64, 'bbox_m': {'min': [0, 0, 0], 'max': [1, 1, 1]}}
                           for n in ('Head_Skin__000', 'Head_Hair__000')]},
            'component_sources': [{'name': n, 'sha256': 'e' * 64} for n in ('Head_Skin', 'Head_Hair')]}))
        self.prod().submit()

    def test_composite_source_inventory_reaches_the_stage_review(self):
        self.with_composite_report()
        self.prod().review()
        started = next(e for e in self.prod().history('00-Body', 'paint') if e['action'] == 'review_started')
        fields = started['data']['report_evidence']['reports'][0]['fields']
        self.assertEqual(fields['high.components.0.name'], 'Head_Skin__000')
        self.assertEqual(fields['high.components.1.triangles'], 12)
        self.assertEqual(fields['component_sources.1.name'], 'Head_Hair')
        self.assertIn('Head_Hair__000', (run.ROOT / started['data']['dir'] / 'prompt.md').read_text())

    def test_continuation_receives_the_same_composite_inventory(self):
        self.with_composite_report()
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["1. crown shape differs"]}'
        try:
            self.assertIn('REVIEW FAILED', self.prod().review())
        finally:
            del os.environ['REVIEW_VERDICT']
        questions = []
        original = run.Production.panel_decision

        def capture(p, piece, stage, question, *args, **kwargs):
            questions.append(question)
            return original(p, piece, stage, question, *args, **kwargs)

        with patch.object(run.Production, 'panel_decision', capture):
            self.prod().accept(panel=True, continue_with_deviations=True)
        self.assertIn('STAGE_REPORTS', questions[0])
        self.assertIn('Head_Skin__000', questions[0])
        self.assertIn('Head_Hair', questions[0])

    def test_stage_review_refuses_missing_report_field_before_panel(self):
        report = self.with_review_report()
        st = self.prod().state('00-Body', 'paint')
        spec = dict(self.prod().stage_def('00-Body', 'paint')['review'])
        spec['reports'] = {'metrics': {'hair.missing': 'integer'}}
        with self.assertRaisesRegex(run.Invalid, 'missing required evidence'):
            self.prod().review_reports('00-Body', 'paint', st, spec)

    def test_stage_review_refuses_unknown_report_output(self):
        self.to_paint()
        self.prod().submit()
        p = self.prod()
        st = p.state('00-Body', 'paint')
        with self.assertRaisesRegex(run.Invalid, 'needs registered outputs'):
            p.review_reports('00-Body', 'paint', st, {'reports': {'missing': {'status': 'string'}}})

    # ---- integrity ----------------------------------------------------------------------------------------
    def test_stale_artifact_blocks_every_command_and_keeps_budget(self):
        self.to_paint()
        low = self.prod().attempt_dir('00-Body', 'low_uv', 2) / 'low/l.blend'
        low.write_text('edited outside the runner')
        with self.assertRaises(run.Blocked):
            self.prod().can('00-Body', 'paint')
        st = self.prod().state('00-Body', 'low_uv')
        self.assertEqual(st['attempts_used'], 2)                          # spent attempts are not returned
        self.assertEqual(st['status'], 'blocked')

    def test_repair_decision_includes_bounded_diagnosis_without_acceptance(self):
        self.to_paint()
        p = self.prod()
        piece, stage, st = p.current()
        out = p.attempt_dir(piece, stage, st['attempt'])
        (out / 'tool.log').write_text('x' * 20000 + '\nactual failing assertion')
        repair = self.creature / 'Concept' / 'repairs' / f"{stage}-a{st['attempt'] + 1}.json"
        repair.parent.mkdir(parents=True, exist_ok=True)
        repair.write_text(json.dumps({'triangles_per_island': list(range(5051)),
                                     'diagnosis': 'boundary corner false tile', 'fixture': 'synthetic proof passed'}))
        before = list(p.events)
        records = p.repair_decision_evidence(piece, stage, st)
        self.assertEqual(p.events, before)
        self.assertLessEqual(sum(len(r['tail_excerpt'].encode()) for r in records), 16000)
        self.assertTrue(records[0]['truncated'])
        self.assertIn('actual failing assertion', records[0]['tail_excerpt'])
        self.assertEqual(records[-1]['sha256'], run.sha256(repair))
        self.assertIn('"item_count": 5051', records[-1]['tail_excerpt'])
        with patch.object(run.Production, 'panel', return_value=(False, {}, ['repair not accepted'], out)) as panel:
            self.assertIn('DECISION REFUSED', p.decide(attempts=1, panel=True))
        question = panel.call_args.args[2]
        self.assertIn('boundary corner false tile', question)
        self.assertIn('actual failing assertion', question)
        self.assertEqual(p.state(piece, stage)['attempts_max'], st['attempts_max'])
        self.assertFalse(any(e['action'] == 'decision' for e in p.events[len(before):]))

    def test_panel_decides_the_checkpoint_and_reopenings(self):
        self.to_paint()
        self.prod().submit()
        self.prod().review()
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["the face is flat"]}'
        self.assertIn('CHECKPOINT REFUSED', self.prod().accept(panel=True))
        os.environ['REVIEW_VERDICT'] = '{"pass": true, "differences": []}'
        self.assertIn('ACCEPTED 00-Body/paint by the panel', self.prod().accept(panel=True))
        self.assertTrue(self.prod().accepted('00-Body', 'paint'))
        self.assertEqual(self.prod().events[-1]['data']['by'], 'panel')
        self.assertTrue((self.creature / 'Project/Panel').is_dir())
        with self.assertRaises(run.Blocked):
            self.prod().accept('not the owner words either')
        # a blocked stage reopened by the panel, within the budget rules
        self.recipe['kinds']['body']['stages'][0]['argv'] += ['high/extra.txt']
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED by the panel', self.prod().decide(adopt_recipe=True, panel=True))
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["same method"]}'
        self.assertIn('DECISION REFUSED', self.prod().decide(attempts=1, panel=True))
        with self.assertRaises(run.Invalid):
            self.prod().decide(attempts=3, panel=True)

    def test_adoption_evidence_names_file_hashes_beside_canonical_digests(self):
        # dummy refusals 305 and 2026-10-30 13:51Z: the panel saw only canonical digests while the decision
        # pinned the recipe file bytes, and read the two as different recipes
        self.to_paint()
        self.prod().submit()
        self.prod().review()
        adopted = run.sha256(self.prod().recipe_path)       # pinned bytes, before the in-place edit
        self.recipe['kinds']['body']['stages'][0]['argv'] += ['high/extra.txt']
        self.write_recipe()
        seen = []
        build = run.build_decision_evidence
        with patch.object(run, 'build_decision_evidence', side_effect=lambda *a, **k: seen.append(k) or build(*a, **k)):
            self.assertIn('RECIPE ADOPTED by the panel', self.prod().decide(adopt_recipe=True, panel=True))
        request = seen[0]['request']
        self.assertEqual(request['adopted_recipe']['file_sha256'], adopted)
        self.assertEqual(request['candidate_recipe']['file_sha256'], run.sha256(self.prod().recipe_path))
        self.assertNotEqual(request['adopted_recipe']['file_sha256'], request['candidate_recipe']['file_sha256'])
        self.assertTrue(datetime.fromisoformat(request['utc']).tzinfo)
        record = build(seen[0]['request'] and self.prod().snapshot(), self.prod().recipe, root=run.ROOT,
                       creature=self.creature, piece='00-Body', stage='paint', history=[], artifacts={})['record']
        self.assertIn('file_sha256', record['recipe_delta']['hash_basis'])

    def test_split_decision_goes_to_one_cross_reading_round_then_majority(self):
        # a split is not a refusal; one cross-reading round, majority decides
        self.to_paint()
        self.prod().submit()
        self.prod().review()
        self.recipe['kinds']['body']['stages'][0]['argv'] += ['high/extra.txt']
        self.recipe['reviewers_default'] = ['a/one', 'b/two.1', 'c/three']
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED by the panel', self.prod().decide(adopt_recipe=True, panel=True))
        yes, no = '{"pass": true, "differences": []}', '{"pass": false, "differences": ["same method"]}'
        split = json.dumps({'a/one': yes, 'b/two.1': no, 'c/three': no})

        def crosses():
            return [e for e in self.prod().events if e['action'] == 'panel' and e['data'].get('label') == 'decide-cross']
        with patch.dict(os.environ, REVIEW_BY_MODEL=split, REVIEW_CROSS_BY_MODEL=split):
            self.assertIn('DECISION REFUSED', self.prod().decide(attempts=1, panel=True))   # still 1/3
        self.assertEqual(crosses()[-1]['data']['majority'], '1/3')
        # a malformed answer makes the round incomplete: two yes votes do not grant
        malformed = json.dumps({'a/one': yes, 'b/two.1': yes, 'c/three': 'not json'})
        with patch.dict(os.environ, REVIEW_BY_MODEL=split, REVIEW_CROSS_BY_MODEL=malformed):
            self.assertIn('DECISION REFUSED', self.prod().decide(attempts=1, panel=True))
        # a transport failure in the first round is not a split: no cross round
        before = len(crosses())
        with patch.dict(os.environ, REVIEW_BY_MODEL=split, PANEL_EXIT='1'):
            self.assertIn('DECISION REFUSED', self.prod().decide(attempts=1, panel=True))
        self.assertEqual(len(crosses()), before)
        # a unanimous refusal is not a split either
        with patch.dict(os.environ, REVIEW_VERDICT=no):
            self.assertIn('DECISION REFUSED', self.prod().decide(attempts=1, panel=True))
        self.assertEqual(len(crosses()), before)
        # 2/3 after the cross-reading round grants
        majority = json.dumps({'a/one': yes, 'b/two.1': yes, 'c/three': no})
        with patch.dict(os.environ, REVIEW_BY_MODEL=split, REVIEW_CROSS_BY_MODEL=majority):
            self.assertIn('DECISION recorded', self.prod().decide(attempts=1, panel=True))
        self.assertEqual(crosses()[-1]['data']['majority'], '2/3')
        decision = [e for e in self.prod().events if e['action'] == 'decision'][-1]['data']
        self.assertEqual(set(decision['split_first_round']), {'a/one', 'b/two.1', 'c/three'})

    def test_recipe_adoption_panel_receives_complete_delta_and_failed_stage_board(self):
        self.to_paint()
        self.prod().submit()
        expected_artifacts = self.prod().current()[2]['artifacts']['board']
        os.environ['REVIEW_VERDICT'] = '{"pass": false, "differences": ["specific cheek defect"]}'
        self.prod().review()
        before = self.prod().current()[2]
        self.assertEqual(before['artifacts'], {})  # Failed state never exposes outputs as accepted inputs.
        expected_images = [item['path'] for item in expected_artifacts]
        self.recipe['kinds']['body']['stages'][0]['build'] = 'unrelated unchanged prefix ' * 700
        self.recipe['kinds']['body']['stages'][2]['review']['checklist'].append('Last complete acceptance rule')
        self.write_recipe()
        os.environ['REVIEW_VERDICT'] = '{"pass": true, "differences": []}'
        self.assertIn('RECIPE ADOPTED', self.prod().decide(adopt_recipe=True, panel=True))
        event = next(e for e in reversed(self.prod().events)
                     if e['action'] == 'panel_started' and e['data']['label'] == 'decide')
        directory = run.ROOT / event['data']['dir']
        prompt = (directory / 'prompt.md').read_text()
        evidence = json.loads((directory / 'evidence.json').read_text())
        self.assertIn('DECISION_EVIDENCE', prompt)
        self.assertIn('Last complete acceptance rule', prompt)
        self.assertIn('specific cheek defect', prompt)
        self.assertEqual(list(event['data']['images']), expected_images)
        self.assertEqual(event['data']['images'], {item['path']: item['sha256'] for item in expected_artifacts})
        self.assertEqual(len(evidence['images']), len(expected_images))

    def test_pilot_evidence_requires_panel_adoption(self):
        self.init()
        for kwargs in ({}, {'panel': True}, {'adopt_recipe': True}):
            with self.assertRaisesRegex(run.Invalid, 'requires --panel --adopt-recipe'):
                self.prod().decide(pilot_evidence='unused.json', **kwargs)

    def pilot_manifest(self):
        root_patch = patch.object(run, 'ROOT', self.dir)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.init()
        piece, stage, _ = self.prod().current()
        folder = run.ROOT / 'Docs/analysis/fixture/pilots/proof'
        folder.mkdir(parents=True, exist_ok=True)
        image = folder / 'board.png'
        Image.new('RGB', (4, 4)).save(image)
        manifest = folder / 'manifest.json'
        manifest.write_text(json.dumps({'schema': 'production-decision-pilot-v1', 'piece': piece,
                                       'stage': stage, 'images': [{'path': str(image), 'sha256': run.sha256(image),
                                         'label': 'Local proof', 'provenance': 'Isolated pipeline test, not stage pass'}]}))
        return manifest, image

    def test_pilot_adoption_records_provenance_without_result_or_gate_pass(self):
        manifest, image = self.pilot_manifest()
        prior = self.prod().current()[2]
        def panel(piece, stage, question, images, label, evidence_record=None, deadline=None):
            self.assertEqual(images, [image])
            self.assertEqual(evidence_record['images'], [])
            return True, {}, [], manifest.parent
        with patch.object(run.Production, 'panel', side_effect=panel):
            self.assertIn('RECIPE ADOPTED', self.prod().decide(panel=True, adopt_recipe=True, pilot_evidence=manifest))
        production = self.prod()
        decision = next(e for e in reversed(production.events) if e['action'] == 'decision')
        self.assertEqual(decision['data']['pilot_evidence']['images'][0]['evidence_role'], 'unregistered_pipeline_pilot')
        self.assertEqual(production.current()[2]['status'], prior['status'])
        self.assertFalse(any(e['action'] == 'result' for e in production.events))

    def test_pilot_changed_during_panel_cannot_be_adopted(self):
        manifest, image = self.pilot_manifest()
        def panel(*args, **kwargs):
            Image.new('RGB', (4, 4), 'red').save(image)
            return True, {}, [], manifest.parent
        with patch.object(run.Production, 'panel', side_effect=panel):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.prod().decide(panel=True, adopt_recipe=True, pilot_evidence=manifest)
        self.assertFalse(any(e['action'] == 'decision' for e in self.prod().events))

    def failed_high_review(self):
        self.recipe['kinds']['body']['stages'][0]['review'] = {
            'images': ['ref:canonical', 'output:high'], 'reviewers': 'default', 'checklist': ['source detail']}
        self.write_recipe()
        self.init()
        self.prod().open_next()
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass":false,"differences":["source cheek detail"]}'):
            self.prod().review()

    def test_count_measures_the_latest_high_into_creature_docs(self):
        self.init()
        self.prod().open_next()                        # high/h.blend registered
        calls = []

        def fake_count(argv, **kwargs):
            calls.append(argv)
            out = Path(argv[3])
            out.write_text(json.dumps({'connected_parts': 2, 'slices': [{'fraction': 0.3, 'sections': 10}]}))
            return subprocess.CompletedProcess(argv, 0, 'CONSTRUCTION_COUNTS', '')
        result = self.prod().count('00-Body', 'high', runner=fake_count)
        self.assertIn('COUNTED', result)
        self.assertEqual((calls[0][0], Path(calls[0][1]).name), (sys.executable, 'construction_counts.py'))
        record = json.loads(next((self.creature / 'Docs/counts').glob('00-Body-high-a1-*.json')).read_text())
        self.assertEqual(record['slices'][0]['sections'], 10)
        self.assertEqual(record['blend_sha256'], run.sha256(Path(calls[0][2])))
        p = self.prod()
        evidence = p.review_reports('00-Body', 'high', p.state('00-Body', 'high'), {})
        counted = next(iter(evidence['construction_counts'].values()))
        self.assertEqual((counted['connected_parts'], counted['sections_per_slice']), (2, {'0.3': 10}))
        with self.assertRaises(run.Blocked):
            self.prod().count('00-Body', 'paint')      # nothing opened there yet

    def test_restart_archives_the_whole_project_and_allows_a_new_init(self):
        self.init()
        self.prod().open_next()
        ledger = (self.creature / 'Project/production.json').read_bytes()
        with self.assertRaises(run.Blocked):
            run.restart(str(self.creature), 'recomeca do zero sem palavras do dono')
        self.assertIn('RESTARTED', run.restart(str(self.creature), OWNER[0]))
        self.assertFalse((self.creature / 'Project').exists())
        archived = next((self.creature / 'Archive').glob('Project-restart-*'))
        self.assertEqual((archived / 'production.json').read_bytes(), ledger)
        record = json.loads((archived / 'restart.json').read_text())
        self.assertEqual(record['quote'], OWNER[0])
        self.assertEqual(record['ledger_sha256'], run.sha256(archived / 'production.json'))
        self.init()
        self.assertEqual(self.prod().events[0]['action'], 'init')

    def test_panel_may_carry_the_init_scope_only_after_an_owner_restart(self):
        self.through_paint_recipe()
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        self.init()
        with self.assertRaisesRegex(run.Blocked, 'verified owner'):
            self.prod().decide(adopt_recipe=True, panel=True)            # a plain init grants nothing
        run.restart(str(self.creature), OWNER[0])
        self.init()
        self.recipe['kinds']['body']['stages'][-1]['build'] = 'a ROM tool, route fixed'
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(adopt_recipe=True, panel=True))
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'source'}
        self.write_recipe()
        with self.assertRaisesRegex(run.Blocked, 'verified owner'):
            self.prod().decide(adopt_recipe=True, panel=True)            # changing the scope still needs the owner

    def test_owner_form_answer_counts_but_not_the_question_text(self):
        form = {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'content': 'answered'}]},
                'toolUseResult': {'questions': [{'question': 'Qual padrao usar para o cranio do modelo?'}],
                                  'answers': {'Qual padrao usar para o cranio do modelo?': 'Aceitar automatico (Recomendado)'}}}
        model = {'type': 'assistant', 'message': {'content': 'Aceitar automatico nas costuras do cranio'}}
        path = Path(os.environ['UZ_OWNER_TRANSCRIPTS']) / 'form.jsonl'
        path.write_text(json.dumps(form) + '\n' + json.dumps(model) + '\n')
        self.assertTrue(run.owner_said('Aceitar automatico (Recomendado)'))
        self.assertFalse(run.owner_said('Qual padrao usar para o cranio do modelo?'))
        self.assertFalse(run.owner_said('Aceitar automatico nas costuras do cranio'))

    def test_owner_continuation_preserves_failed_review_and_advances_exact_artifacts(self):
        self.failed_high_review()
        result = next(e for e in reversed(self.prod().events) if e['action'] == 'result')
        self.assertIn('OWNER-AUTHORIZED CONTINUATION', self.prod().accept(OWNER[0], continue_with_deviations=True))
        p = self.prod()
        state = p.state('00-Body', 'high')
        self.assertTrue(state['owner_continued'])
        self.assertEqual(state['artifacts'], result['data']['artifacts'])
        self.assertEqual(p.current()[1], 'low_uv')
        self.assertEqual(p.artifacts_of('high.high', '00-Body'), [run.ROOT / result['data']['artifacts']['high'][0]['path']])
        self.assertIn('not panel-approved', p.status())
        self.assertTrue(state['retained_differences'])
        review = next(e for e in reversed(p.events) if e['action'] == 'review')
        self.assertFalse(review['data']['passed'])
        self.assertEqual(p.events[-1]['action'], 'owner_continue')
        self.assertFalse(p.events[-1]['data']['panel_approved'])
        path = p.artifacts_of('high.high', '00-Body')[0]
        path.write_text('changed')
        self.assertIn('CHANGED', p.verify())
        self.assertFalse(p.state('00-Body', 'high').get('owner_continued', False))

    def test_panel_continuation_decides_non_blocking_items(self):
        # the panel, not owner words, judges whether the retained items block
        self.failed_high_review()
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": false, "differences": ["the silhouette is wrong"]}'):
            self.assertIn('CONTINUATION REFUSED', self.prod().accept(panel=True, continue_with_deviations=True))
        self.assertFalse(self.prod().state('00-Body', 'high').get('owner_continued', False))
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": true, "differences": []}'):
            self.assertIn('PANEL-AUTHORIZED CONTINUATION', self.prod().accept(panel=True, continue_with_deviations=True))
        p = self.prod()
        self.assertTrue(p.state('00-Body', 'high')['owner_continued'])
        self.assertEqual(p.events[-1]['data']['by'], 'panel')
        self.assertFalse(p.events[-1]['data']['panel_approved'])
        self.assertEqual(p.current()[1], 'low_uv')

    def test_panel_checkpoint_shows_hashed_context_evidence(self):
        # tailed biped 2026-12-22: the checkpoint dropped --context-evidence, so the reviewers never saw the concept
        self.to_paint()
        self.prod().submit()
        self.prod().review()
        creature = Path(self.prod().creature)
        folder = creature / 'Temp/coordination'
        folder.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (8, 8), (200, 200, 200)).save(folder / 'concept.png')
        record = folder / 'context.json'
        record.write_text(json.dumps({'note': 'the concept beside the render', 'images': [
            {'path': 'Temp/coordination/concept.png', 'sha256': run.sha256(folder / 'concept.png'), 'label': 'concept'}]}))
        name, seen = 'Temp/coordination/context.json', []
        original = run.Production.panel

        def capture(p, piece, stage, question, images, *args, **kwargs):
            seen.append((question, [str(i) for i in images]))
            return original(p, piece, stage, question, images, *args, **kwargs)

        def tamper(p, *args, **kwargs):
            answer = original(p, *args, **kwargs)
            record.write_text(json.dumps({'note': 'another record'}))
            return answer

        with patch.object(run.Production, 'panel', capture):
            with patch.dict(os.environ, REVIEW_VERDICT='{"pass": false, "differences": ["the face is flat"]}'):
                self.assertIn('CHECKPOINT REFUSED', self.prod().accept(panel=True, context_evidence=name))
            self.assertFalse(self.prod().accepted('00-Body', 'paint'))
        self.assertIn('the concept beside the render', seen[0][0])
        self.assertIn('concept.png', seen[0][1][-1])                              # after the registered frames
        self.assertGreater(len(seen[0][1]), 1)
        before = record.read_text()
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": true, "differences": []}'):
            with patch.object(run.Production, 'panel', tamper), self.assertRaisesRegex(run.Blocked, 'changed during'):
                self.prod().accept(panel=True, context_evidence=name)
            self.assertFalse(self.prod().accepted('00-Body', 'paint'))
            record.write_text(before)
            self.assertIn('ACCEPTED 00-Body/paint by the panel', self.prod().accept(panel=True, context_evidence=name))
        self.assertEqual(self.prod().events[-1]['data']['context_evidence']['path'], name)

    def test_reviewer_out_of_quota_is_excused_only_when_the_others_agree(self):
        # one of the three has no quota: the remaining two must both answer and pass; any other missing
        # answer, or a split between the two, still refuses
        self.recipe['reviewers_default'] = ['a/one', 'b/two.1', 'c/three']
        self.write_recipe()
        self.failed_high_review()
        reviewers = self.prod().recipe['reviewers_default']
        gone = reviewers[-1]
        with patch.dict(os.environ, PANEL_SKIP=gone):          # an answer missing for another reason still blocks
            self.assertIn('CONTINUATION REFUSED', self.prod().accept(panel=True, continue_with_deviations=True))
        split = json.dumps({reviewers[0]: '{"pass": false, "differences": ["the silhouette is wrong"]}'})
        with patch.dict(os.environ, PANEL_QUOTA=gone, REVIEW_BY_MODEL=split, REVIEW_CROSS_BY_MODEL=split):
            self.assertIn('CONTINUATION REFUSED', self.prod().accept(panel=True, continue_with_deviations=True))
        cross = [e for e in self.prod().events if e['action'] == 'panel' and e['data']['label'].endswith('-cross')]
        self.assertEqual(cross[-1]['data']['majority'], '1/2')
        self.assertIn(gone, cross[-1]['data']['unavailable'])
        with patch.dict(os.environ, PANEL_QUOTA=gone, REVIEW_VERDICT='{"pass": true, "differences": []}'):
            self.assertIn('PANEL-AUTHORIZED CONTINUATION', self.prod().accept(panel=True, continue_with_deviations=True))
        panel = next(e for e in reversed(self.prod().events) if e['action'] == 'panel')
        self.assertIn('usage limit', panel['data']['unavailable'][gone])
        self.assertNotIn(gone, panel['data']['verdicts'])
        self.assertEqual(run.provider_unavailable(Path(self.tmp.name), reviewers[:2], {}), {})   # never below two

    def test_a_request_limit_of_zero_is_a_spent_quota(self):
        # panel 2026-12-21 (Kimi, GPT): xAI answers a team without quota with a limit of 0/0, not with "usage limit"
        out, models = Path(self.tmp.name), ['a/one', 'b/two', 'c/three']
        words = ('FAILED: HTTP Error 503: Service Unavailable {"error":{"message":"[c/three] [429]: {\\"code\\":'
                 '\\"resource-exhausted\\",\\"error\\":\\"Too many requests for team 0. Your team\'s rate limit is '
                 'Requests per Minute (actual/limit): %s. (reset after 1m)\\"}"}}')
        failed = {'c/three': {'status': 'failed'}}
        for limit, excused in (('0/0', True), ('12/10', False), ('0/05', False), ('0/60', False)):
            (out / 'c_three.md').write_text(words % limit)
            self.assertEqual('c/three' in run.provider_unavailable(out, models, failed), excused, limit)
        (out / 'c_three.md').write_text(words % '0/0')
        self.assertEqual(run.provider_unavailable(out, models[1:], failed), {})          # never below two
        (out / 'c_three.md').write_text('FAILED: HTTP Error 503: Service Unavailable')
        self.assertEqual(run.provider_unavailable(out, models, failed), {})              # an outage is not a quota

    def test_stage_review_excuses_a_reviewer_out_of_quota(self):
        self.recipe['reviewers_default'] = ['a/one', 'b/two.1', 'c/three']
        self.write_recipe()
        self.to_paint()
        self.prod().submit()
        with patch.dict(os.environ, PANEL_QUOTA='c/three', REVIEW_VERDICT='{"pass": true, "differences": []}'):
            self.assertIn('REVIEW PASSED', self.prod().review())
        review = next(e for e in reversed(self.prod().events) if e['action'] == 'review')
        self.assertEqual(sorted(review['data']['verdicts']), ['a/one', 'b/two.1'])
        self.assertIn('c/three', review['data']['unavailable'])

    def test_panel_continuation_shows_hashed_context_evidence(self):
        # a reviewer misreading the reference is answered with a hashed comparison board, recorded with the decision
        import hashlib
        self.failed_high_review()
        creature = Path(self.prod().creature)
        folder = creature / 'Temp/coordination/cont'
        folder.mkdir(parents=True)
        Image.new('RGB', (8, 8), (200, 200, 200)).save(folder / 'board.png')
        board = 'Temp/coordination/cont/board.png'
        sha = hashlib.sha256((creature / board).read_bytes()).hexdigest()
        attempt = self.prod().attempt_dir('00-Body', 'high', 1) / 'evidence'
        attempt.mkdir()
        Image.new('RGB', (8, 8), (90, 90, 90)).save(attempt / 'combined.png')     # an attempt's own combined view
        combined = (attempt / 'combined.png').relative_to(creature).as_posix()
        outside = creature / 'Project/loose.png'                                  # Project, but not a stage attempt
        Image.new('RGB', (8, 8)).save(outside)
        item = lambda p: {'path': p, 'sha256': hashlib.sha256((creature / p).read_bytes()).hexdigest(), 'label': 'x'}
        with self.assertRaisesRegex(ValueError, 'outside allowed'):
            run.load_context_images(creature, {'data': {'images': [item('Project/loose.png')]}})
        (folder / 'context.json').write_text(json.dumps(
            {'note': 'the canonical shows a silver toe',
             'images': [{'path': board, 'sha256': sha, 'label': 'legs'}, item(combined)]}))
        questions, images_seen = [], []
        original = run.Production.panel_decision

        def capture(p, piece, stage, question, images, *args, **kwargs):
            questions.append(question)
            images_seen.append(list(images))
            return original(p, piece, stage, question, images, *args, **kwargs)

        with patch.object(run.Production, 'panel_decision', capture), \
                patch.dict(os.environ, REVIEW_VERDICT='{"pass": true, "differences": []}'):
            self.assertIn('PANEL-AUTHORIZED CONTINUATION', self.prod().accept(
                panel=True, continue_with_deviations=True, context_evidence='Temp/coordination/cont/context.json'))
        self.assertIn('the canonical shows a silver toe', questions[0])
        self.assertTrue(any('board.png' in str(i) for i in images_seen[0]))
        self.assertTrue(any('combined.png' in str(i) for i in images_seen[0]))
        self.assertEqual(self.prod().events[-1]['data']['context_evidence']['path'], 'Temp/coordination/cont/context.json')

    def test_owner_continuation_rejects_missing_quote_and_changed_output(self):
        self.failed_high_review()
        for quote in ('invented approval', None):
            with self.assertRaises(run.Blocked):
                self.prod().accept(quote, continue_with_deviations=True)
        path = self.prod().attempt_dir('00-Body', 'high', 1) / 'high/h.blend'
        path.write_text('changed')
        with self.assertRaisesRegex(run.Blocked, 'missing or changed'):
            self.prod().accept(OWNER[0], continue_with_deviations=True)

    def test_owner_continuation_preserves_exact_backup_without_overwriting_current(self):
        self.failed_high_review()
        p = self.prod()
        original = p.attempt_dir('00-Body', 'high', 1) / 'high/h.blend'
        backup = p.creature / 'Source/Registered/High-a2.blend'
        backup.parent.mkdir(parents=True)
        backup.write_bytes(original.read_bytes())
        original.write_text('concurrent user save')
        p.accept(OWNER[0], continue_with_deviations=True, preserved_artifacts=['high=' + str(backup)])
        p = self.prod()
        self.assertEqual(p.artifacts_of('high.high', '00-Body'), [backup])
        self.assertEqual(original.read_text(), 'concurrent user save')
        self.assertTrue(p.state('00-Body', 'high')['owner_continued'])
        self.assertEqual(p.current()[1], 'low_uv')
        backup.write_text('altered backup')
        self.assertIn('CHANGED', p.verify())

    def test_owner_continuation_rejects_nonidentical_preserved_artifact(self):
        self.failed_high_review()
        p = self.prod()
        backup = p.creature / 'bad.blend'
        backup.write_text('different geometry')
        with self.assertRaisesRegex(run.Blocked, 'exact-hash'):
            p.accept(OWNER[0], continue_with_deviations=True, preserved_artifacts=['high=' + str(backup)])

    def test_owner_continuation_never_uses_previous_attempt_or_technical_failure(self):
        self.failed_high_review()
        self.prod().open_next()
        with self.assertRaisesRegex(run.Blocked, 'current failed reviewed'):
            self.prod().accept(OWNER[0], continue_with_deviations=True)
        self.prod().append('review', '00-Body', 'high', attempt=2, passed=False,
                           differences=['failed'], verdicts={'test': {'pass': False, 'differences': ['failed']}})
        # A failing technical result is tested on the same attempt; no older pass may replace it.
        self.prod().append('result', '00-Body', 'high', attempt=2, passed=False, failures=['gate failed'],
                           artifacts={}, gates=[])
        with self.assertRaisesRegex(run.Blocked, 'failed technical result'):
            self.prod().accept(OWNER[0], continue_with_deviations=True)

    def test_lanes_open_after_the_checkpoint_with_requirements(self):
        self.to_paint()
        self.assertEqual([(p, s, st['status']) for p, s, st in self.prod().available()], [('00-Body', 'paint', 'open')])   # serial before the checkpoint
        with self.assertRaises(run.Blocked):
            self.prod().open_next('Eyes')
        self.prod().submit()
        self.prod().review()
        self.assertEqual([(p, s, st['status']) for p, s, st in self.prod().available()], [('00-Body', 'paint', 'awaiting_owner')])
        self.prod().accept(panel=True)
        lanes = self.prod().available()
        self.assertEqual([(p, s) for p, s, _ in lanes], [('00-Body', 'rig'), ('Eyes', 'source')])
        self.assertIn('LANES open', self.prod().status())
        self.assertIn('PASSED Eyes/source attempt 1', self.prod().open_next('Eyes'))
        with self.assertRaises(run.Blocked) as caught:
            self.prod().open_next()                                          # the first lane: body/rig has no tool
        self.assertIn('no canonical tool', str(caught.exception))
        self.assertEqual(self.prod().state('Eyes', 'source')['status'], 'done')
        # an unmet requirement keeps the lane closed
        self.recipe['lanes']['requires']['separate_part'] = ['body/rig']
        self.write_recipe()
        self.prod().decide(adopt_recipe=True, panel=True)
        self.assertEqual([(p, s) for p, s, _ in self.prod().available()], [('00-Body', 'rig')])

    def test_owner_pre_slice_sources_keep_body_budget_and_downstream_closed(self):
        self.expired_stage()
        before = self.prod().state('00-Body', 'high')
        self.recipe['owner_pre_slice_sources'] = {'separate_part': 'source'}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.assertEqual([(p, s, st['status']) for p, s, st in self.prod().available()],
                         [('Eyes', 'source', 'pending')])
        after = self.prod().state('00-Body', 'high')
        for key in ('attempts_used', 'attempts_max', 'deadline'):
            self.assertEqual(before[key], after[key])
        self.assertIn('PASSED Eyes/source', self.prod().open_next('Eyes'))
        self.assertEqual([(p, s) for p, s, _ in self.prod().available()], [('00-Body', 'high')])
        self.assertEqual(self.prod().current()[2]['status'], 'blocked')

    def test_pre_slice_sources_cannot_be_enabled_by_init_or_panel(self):
        self.recipe['owner_pre_slice_sources'] = {'separate_part': 'source'}
        self.write_recipe()
        self.init()
        self.assertEqual(self.prod().owner_pre_slice_sources(), {})
        self.assertEqual(self.prod().current()[0], '00-Body')
        with self.assertRaisesRegex(run.Blocked, 'verified owner'):
            self.prod().decide(adopt_recipe=True, panel=True)
        with self.assertRaises(run.Blocked):
            self.prod().decide('invented quote', adopt_recipe=True)

    def test_pre_slice_multiple_interactive_sources_open_independently(self):
        source = self.recipe['kinds']['separate_part']['stages'][0]
        source.update(mode='interactive', instructions=['Generate {piece} in {out}'], tools=[])
        source.pop('argv')
        self.write_recipe()
        self.init(('00-Body:body:G_Body', 'Eyes:separate_part:G_Eyes', 'Teeth:separate_part:G_Teeth'))
        self.recipe['owner_pre_slice_sources'] = {'separate_part': 'source'}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.assertIn('OPEN Eyes/source', self.prod().open_next('Eyes'))
        self.assertIn('OPEN Teeth/source', self.prod().open_next('Teeth'))
        self.assertEqual([(p, s, st['status']) for p, s, st in self.prod().available()],
                         [('Eyes', 'source', 'open'), ('Teeth', 'source', 'open')])
        self.assertIn('ALLOWED', self.prod().can('Eyes', 'source'))
        self.assertIn('ALLOWED', self.prod().can('Teeth', 'source'))
        self.assertEqual(self.prod().state('00-Body', 'high')['attempts_used'], 0)

    def test_piece_decision_changes_only_selected_lane_budget(self):
        self.test_pre_slice_multiple_interactive_sources_open_independently()
        before = self.prod()
        body = before.state('00-Body', 'high')
        eyes = before.state('Eyes', 'source')
        teeth = before.state('Teeth', 'source')
        visible = before.visible_deadline()
        self.prod().decide(OWNER[1], attempts=1, hours=.1, lane='Teeth')
        after = self.prod()
        self.assertEqual(after.state('00-Body', 'high'), body)
        self.assertEqual(after.state('Eyes', 'source'), eyes)
        self.assertEqual(after.visible_deadline(), visible)
        changed = after.state('Teeth', 'source')
        self.assertEqual(changed['attempts_max'], teeth['attempts_max'] + 1)
        self.assertGreater(changed['deadline'], teeth['deadline'])
        self.assertEqual(after.events[-1]['piece'], 'Teeth')

    def test_piece_decision_rejects_unknown_and_closed_lane(self):
        self.init()
        count = len(self.prod().events)
        for name in ('Missing', 'Eyes'):
            with self.assertRaisesRegex(run.Blocked, 'no open lane'):
                self.prod().decide(OWNER[1], hours=.1, lane=name)
        self.assertEqual(len(self.prod().events), count)

    def test_pre_slice_scope_rejects_body_and_non_source_stages(self):
        self.init()
        for mapping in ({'body': 'high'}, {'separate_part': 'paint'}, {'unknown': 'source'}, ['source']):
            self.recipe['owner_pre_slice_sources'] = mapping
            self.write_recipe()
            with self.subTest(mapping=mapping), self.assertRaises(run.Invalid):
                self.prod().decide(OWNER[2], adopt_recipe=True)

    def test_pre_slice_source_still_spends_attempts_and_obeys_stage_deadline(self):
        self.expired_stage()
        self.recipe['owner_pre_slice_sources'] = {'separate_part': 'source'}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        p = self.prod()
        p.append('open', 'Eyes', 'source', attempt=1, dir=run.rel(p.attempt_dir('Eyes', 'source', 1)),
                 params={}, mode='auto', copies={}, tools={}, token='t')
        first = run.now()
        run.now = lambda: first + timedelta(hours=2)
        self.assertEqual(self.prod().current('Eyes')[2]['status'], 'blocked')
        self.assertEqual(self.prod().state('Eyes', 'source')['attempts_used'], 1)
        with self.assertRaises(run.Blocked):
            self.prod().open_next('Eyes')

    def through_paint_recipe(self):
        source = self.recipe['kinds']['separate_part']['stages'][0]
        source['review'] = {'images': ['ref:canonical'], 'reviewers': 'default', 'checklist': ['source construction']}
        self.recipe['kinds']['separate_part']['stages'] += [
            {'id': 'paint', 'mode': 'interactive', 'time_box_h': 1, 'instructions': ['Paint validated source'],
             'outputs': {'board': 'review/board.png'}},
            {'id': 'rig', 'mode': 'missing', 'time_box_h': 1, 'outputs': {}, 'build': 'rig adapter'}]
        self.write_recipe()

    def test_owner_pre_slice_through_keeps_review_order_and_stops_at_paint(self):
        self.through_paint_recipe()
        self.recipe['lanes']['requires']['separate_part'] = []
        self.expired_stage()
        before = self.prod().state('00-Body', 'high')
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.prod().open_next('Eyes')
        self.assertEqual(self.prod().current('Eyes')[1:], ('source', self.prod().state('Eyes', 'source')))
        with self.assertRaisesRegex(run.Blocked, 'review'):
            self.prod().open_next('Eyes')
        self.prod().review('Eyes')
        self.assertIn('OPEN Eyes/paint', self.prod().open_next('Eyes'))
        image(self.prod().attempt_dir('Eyes', 'paint', 1) / 'review/board.png')
        self.prod().submit('Eyes')
        with self.assertRaises(run.Blocked):
            self.prod().current('Eyes')
        after = self.prod().state('00-Body', 'high')
        for key in ('deadline', 'attempts_used', 'attempts_max'):
            self.assertEqual(before[key], after[key])

    def test_owner_pre_slice_through_preserves_dependencies_and_failed_review(self):
        self.through_paint_recipe()
        self.expired_stage()
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.prod().open_next('Eyes')
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": false, "differences": ["bad hood construction"]}'):
            self.prod().review('Eyes')
        self.assertEqual(self.prod().current('Eyes')[1], 'source')
        self.assertEqual(self.prod().current('Eyes')[2]['status'], 'failed')
        self.prod().open_next('Eyes')
        self.prod().review('Eyes')
        # Body/high is still failed: finishing source does not waive the downstream support dependency.
        with self.assertRaises(run.Blocked):
            self.prod().current('Eyes')

    def test_owner_pre_slice_through_rejects_panel_body_rig_and_missing_cutoff(self):
        self.through_paint_recipe()
        self.init()
        for mapping in ({'body': 'paint'}, {'separate_part': 'rig'}, {'separate_part': 'bake'}, ['paint']):
            self.recipe['owner_pre_slice_through'] = mapping
            self.write_recipe()
            with self.subTest(mapping=mapping), self.assertRaises(run.Invalid):
                self.prod().decide(OWNER[2], adopt_recipe=True)
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'paint'}
        self.write_recipe()
        with self.assertRaisesRegex(run.Blocked, 'verified owner'):
            self.prod().decide(adopt_recipe=True, panel=True)
        # once the owner adopted that scope, the panel may adopt a recipe that keeps it unchanged
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.recipe['kinds']['body']['stages'][-1]['build'] = 'a ROM tool, route fixed'
        self.write_recipe()
        self.assertIn('RECIPE ADOPTED', self.prod().decide(adopt_recipe=True, panel=True))
        self.assertEqual(self.prod().owner_pre_slice_scope('owner_pre_slice_through'), {'separate_part': 'paint'})
        self.recipe['owner_pre_slice_through'] = {'separate_part': 'source'}
        self.write_recipe()
        with self.assertRaisesRegex(run.Blocked, 'verified owner'):
            self.prod().decide(adopt_recipe=True, panel=True)

    def test_piece_source_override_preserves_healthy_sibling_and_spent_attempt(self):
        self.recipe['owner_pre_slice_sources'] = {'separate_part': 'source'}
        self.write_recipe()
        self.init(('00-Body:body:G_Body', 'Eyes:separate_part:G_Eyes', 'Teeth:separate_part:G_Teeth'))
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.prod().open_next('Eyes')
        self.prod().open_next('Teeth')
        healthy = self.prod().state('Teeth', 'source')
        old = self.prod().state('Eyes', 'source')
        self.recipe['piece_stage_overrides'] = {'Eyes': {'source': {'build': 'bounded changed source method'}}}
        self.write_recipe()
        self.prod().decide(OWNER[2], adopt_recipe=True)
        self.assertEqual(self.prod().stage_def('Eyes', 'source')['build'], 'bounded changed source method')
        self.assertEqual(self.prod().state('Teeth', 'source'), healthy)
        repaired = self.prod().state('Eyes', 'source')
        self.assertEqual(repaired['status'], 'pending')
        for key in ('attempts_used', 'attempts_max', 'deadline'):
            self.assertEqual(old[key], repaired[key])
        self.assertIn('attempt 2', self.prod().open_next('Eyes'))

    def test_piece_source_override_cannot_change_gate_budget_or_other_stages(self):
        self.init()
        cases = [
            {'Eyes': {'source': {'time_box_h': 9}}},
            {'Eyes': {'source': {'review': {}}}},
            {'Eyes': {'source': {'outputs': {}}}},
            {'Eyes': {'paint': {'build': 'wrong stage'}}},
            {'00-Body': {'high': {'build': 'body repair'}}},
            {'unknown': {'source': {'build': 'unknown piece'}}}]
        for mapping in cases:
            self.recipe['piece_stage_overrides'] = mapping
            candidate = self.recipes / 'override.json'
            candidate.write_text(json.dumps(self.recipe))
            with self.subTest(mapping=mapping), self.assertRaises(run.Invalid):
                self.prod().decide(OWNER[2], adopt_recipe=True, recipe=str(candidate))

    def test_acceptance_is_bound_to_the_artifacts(self):
        self.to_paint()
        self.prod().submit()
        self.prod().review()
        self.prod().accept('ficou bom pode seguir')
        self.assertTrue(self.prod().accepted('00-Body', 'paint'))
        (self.prod().attempt_dir('00-Body', 'paint', 1) / 'review/board-front.png').write_bytes(b'changed')
        self.assertIn('CHANGED', self.prod().verify())
        self.assertFalse(self.prod().accepted('00-Body', 'paint'))

    def test_hand_edit_and_concurrent_writer(self):
        self.init()
        state = self.creature / 'Project/production.json'
        a, b = self.prod(), self.prod()
        a.open_next()
        with self.assertRaises(run.Blocked):
            b.append('decision', None, None, quote='x', attempts=1, hours=0)
        data = json.loads(state.read_text())
        data['events'][1]['data']['attempt'] = 7
        state.write_text(json.dumps(data))
        with self.assertRaises(run.Invalid):
            self.prod()

    def test_recipe_change_needs_owner_and_reopens_changed_stages(self):
        self.init()
        self.prod().open_next()
        self.recipe['kinds']['body']['stages'][0]['argv'] = self.recipe['kinds']['body']['stages'][0]['argv'] + ['high/extra.txt']
        self.write_recipe()
        with self.assertRaises(run.Blocked):
            self.prod().open_next()
        self.assertIn('RECIPE ADOPTED', self.prod().decide('pode adotar a receita nova', adopt_recipe=True))
        self.assertEqual(self.prod().state('00-Body', 'high')['status'], 'pending')
        self.assertIn('PASSED 00-Body/high attempt 2', self.prod().open_next())

    def test_alternate_recipe_adoption_persists_path_and_preserves_source(self):
        self.init()
        self.prod().open_next()
        original = (self.recipes / 'humanoid.json').read_bytes()
        candidate = json.loads(original)
        candidate['kinds']['body']['stages'][0]['argv'].append('high/new.txt')
        alternate = self.recipes / 'humanoid_visible.json'
        alternate.write_text(json.dumps(candidate))
        result = self.prod().decide(OWNER[2], adopt_recipe=True, recipe=str(alternate))
        self.assertIn('RECIPE ADOPTED', result)
        p = self.prod()
        self.assertEqual(p.recipe_path, alternate)
        self.assertEqual(p.recipe, candidate)
        self.assertEqual(p.snapshot(), candidate)
        self.assertEqual(p.state('00-Body', 'high')['status'], 'pending')
        self.assertEqual((self.recipes / 'humanoid.json').read_bytes(), original)
        p.guard_recipe()
        alternate.write_text(json.dumps(dict(candidate, changed=True)))
        with self.assertRaises(run.Blocked):
            self.prod().guard_recipe()

    def test_alternate_recipe_requires_authorized_adoption_and_containment(self):
        self.init()
        alternate = self.recipes / 'alternate.json'
        alternate.write_text(json.dumps(self.recipe))
        with self.assertRaisesRegex(run.Invalid, 'requires --adopt-recipe'):
            self.prod().decide(OWNER[2], recipe=str(alternate))
        with self.assertRaises(run.Blocked):
            self.prod().decide(adopt_recipe=True, recipe=str(alternate))
        outside = self.dir / 'outside.json'
        outside.write_text(json.dumps(self.recipe))
        with self.assertRaisesRegex(run.Invalid, 'inside Pipeline'):
            self.prod().decide(OWNER[2], adopt_recipe=True, recipe=str(outside))
        candidate = json.loads(alternate.read_text())
        del candidate['kinds']['body']
        alternate.write_text(json.dumps(candidate))
        with self.assertRaisesRegex(run.Invalid, 'piece kinds and stage order'):
            self.prod().decide(OWNER[2], adopt_recipe=True, recipe=str(alternate))

    # ---- time ------------------------------------------------------------------------------------------------
    def expired_stage(self):
        self.recipe['slice_visible_deadline_h'] = 1
        self.write_recipe()
        self.init()
        p = self.prod()
        p.append('open', '00-Body', 'high', attempt=1, dir=run.rel(p.attempt_dir('00-Body', 'high', 1)),
                 params={}, mode='auto', copies={}, tools={}, token='t')
        p.append('result', '00-Body', 'high', passed=False, failures=['fixture failure'], artifacts={})
        later = datetime.now(timezone.utc) + timedelta(days=2)
        run.now = lambda: later
        return later

    def test_verified_owner_resumes_expired_stage_and_slice_without_restoring_attempts(self):
        later = self.expired_stage()
        before = self.prod().events
        self.prod().decide(OWNER[1], attempts=1, hours=0.5)
        p = self.prod()
        st = p.state('00-Body', 'high')
        self.assertEqual(p.events[:len(before)], before)
        self.assertEqual(st['deadline'], (later + timedelta(minutes=30)).isoformat())
        self.assertEqual(p.visible_deadline(), later + timedelta(minutes=30))
        self.assertEqual((st['attempts_used'], st['attempts_max']), (1, 3))
        self.assertEqual(st['status'], 'failed')
        # Later ordinary grants extend the recorded resumed deadline, rather than restarting it.
        p.decide(OWNER[1], hours=0.25)
        self.assertNotIn('owner_resume_deadline', self.prod().events[-1]['data'])
        self.assertEqual(self.prod().state('00-Body', 'high')['deadline'],
                         (later + timedelta(minutes=45)).isoformat())
        self.assertEqual(self.prod().visible_deadline(), later + timedelta(minutes=30))

    def test_historical_and_panel_grants_do_not_restart_expired_clock(self):
        later = self.expired_stage()
        p = self.prod()
        old_deadline = datetime.fromisoformat(p.state('00-Body', 'high')['deadline'])
        old_visible = p.visible_deadline()
        p.append('decision', '00-Body', 'high', by='owner', quote=OWNER[1], hours=0.5,
                 attempts=1, visible_deadline=True)
        self.assertEqual(self.prod().state('00-Body', 'high')['deadline'],
                         (old_deadline + timedelta(minutes=30)).isoformat())
        self.assertEqual(self.prod().visible_deadline(), old_visible + timedelta(minutes=30))
        votes = {name: {'pass': True, 'differences': []} for name in p.recipe['reviewers_default']}
        with patch.object(run.Production, 'panel', return_value=(True, votes, [], self.creature)):
            self.prod().decide(panel=True, hours=0.5)
        data = self.prod().events[-1]['data']
        self.assertNotIn('owner_resume_deadline', data)
        self.assertNotIn('owner_resume_visible_deadline', data)
        self.assertLess(datetime.fromisoformat(self.prod().state('00-Body', 'high')['deadline']), later)
        self.assertEqual(self.prod().visible_deadline(), old_visible + timedelta(hours=1))

    def test_expired_stage_rejects_unverified_owner_resumption(self):
        self.expired_stage()
        before = self.prod().events
        with self.assertRaises(run.Blocked):
            self.prod().decide('invented permission', hours=0.5)
        self.assertEqual(self.prod().events, before)

    def test_time_box_and_late_result(self):
        self.recipe['kinds']['body']['stages'] = [self.recipe['kinds']['body']['stages'][2]]
        del self.recipe['kinds']['body']['stages'][0]['copy_inputs']
        self.recipe['kinds']['body']['stages'][0]['review']['images'] = ['ref:canonical', 'output:board']
        self.write_recipe()
        self.init()
        self.prod().open_next()
        image(self.prod().attempt_dir('00-Body', 'paint', 1) / 'review/board-front.png')
        run.now = lambda: datetime.now(timezone.utc) + timedelta(hours=5)
        self.assertEqual(self.prod().current()[2]['status'], 'blocked')
        with self.assertRaises(run.Blocked):
            self.prod().submit()

    def test_interrupted_auto_attempt_is_failed_not_stuck(self):
        self.init()
        p = self.prod()
        out = p.attempt_dir('00-Body', 'high', 1)
        out.mkdir(parents=True)
        p.append('open', '00-Body', 'high', attempt=1, dir=run.rel(out), params={}, mode='auto', copies={}, tools={}, token='t')
        self.assertIn('interrupted', self.prod().open_next())
        self.assertIn('PASSED 00-Body/high attempt 2', self.prod().open_next())

    def test_codex_launcher_scope_and_budget(self):
        import codex_run
        self.to_paint()
        prompt = self.dir / 'prompt.md'
        prompt.write_text('brief')
        attempt = str(self.prod().attempt_dir('00-Body', 'paint', 1))
        project = str(self.creature / 'Project')
        self.assertEqual(codex_run.main(['--scope', attempt, '--piece', '00-Body', '--stage', 'low_uv', '--prompt', str(prompt)]), 1)
        self.assertEqual(codex_run.main(['--scope', project, '--piece', '00-Body', '--stage', 'paint', '--prompt', str(prompt)]), 1)
        self.assertEqual(codex_run.main(['--scope', str(self.creature), '--prompt', str(prompt)]), 2)
        self.prod().reserve_codex('00-Body', 'paint')
        with self.assertRaises(run.Blocked):
            self.prod().reserve_codex('00-Body', 'paint')

    # ---- timeouts and the clock --------------------------------------------------------------------------------
    def test_tool_timeout_is_per_tool_and_spends_the_attempt(self):
        stage = self.recipe['kinds']['body']['stages'][0]
        stage['argv'] = [PY, '-c', 'import time, sys; print("working"); sys.stdout.flush(); time.sleep(60)']
        stage['timeout_min'] = 0.03                                     # 1.8 s against a 2 h time box
        self.write_recipe()
        self.init()
        started = datetime.now(timezone.utc)
        out = self.prod().open_next()
        self.assertLess((datetime.now(timezone.utc) - started).total_seconds(), 30)
        self.assertIn('timed out after 0.03 min (timeout_min', out)
        self.assertIn('log tail: working', out)
        result = self.prod().events[-1]
        self.assertEqual(result['action'], 'result')
        self.assertTrue(result['data']['infrastructure'])
        self.assertLess(result['data']['tool_seconds'], 30)
        st = self.prod().state('00-Body', 'high')
        self.assertEqual((st['status'], st['attempts_used']), ('failed', 1))     # a timeout spends its attempt
        self.assertIn('timed out', self.prod().open_next())                       # the repair attempt, same hang
        self.assertEqual(self.prod().state('00-Body', 'high')['status'], 'blocked')

    def test_gate_timeout_is_its_own(self):
        stage = self.recipe['kinds']['body']['stages'][0]
        stage['gates'] = [{'id': 'slow', 'argv': [PY, '-c', 'import time; time.sleep(60)'], 'timeout_min': 0.03,
                           'verdict': '{out}/high/v.json', 'pass': [{'key': 'status', 'equals': 'pass'}]}]
        self.write_recipe()
        self.init()
        started = datetime.now(timezone.utc)
        out = self.prod().open_next()
        self.assertLess((datetime.now(timezone.utc) - started).total_seconds(), 30)
        self.assertIn('slow: gate exited timed out after 0.03 min', out)
        gate = self.prod().events[-1]['data']['gates'][0]
        self.assertFalse(gate['passed'])
        self.assertLess(gate['seconds'], 30)

    def test_status_prints_the_clock(self):
        self.to_paint()
        p = self.prod()
        rows = {(r['piece'], r['stage']): r for r in p.times()}
        self.assertEqual(set(rows), {('00-Body', 'high'), ('00-Body', 'low_uv'), ('00-Body', 'paint')})
        self.assertEqual(rows[('00-Body', 'high')]['attempts_used'], 1)
        self.assertEqual([a['outcome'] for a in rows[('00-Body', 'low_uv')]['attempts']], ['failed', 'passed'])
        self.assertEqual(rows[('00-Body', 'paint')]['status'], 'open')
        self.assertTrue(all(e['data'].get('tool_seconds') is not None for e in p.events if e['action'] == 'result'))
        self.assertEqual(rows[('00-Body', 'low_uv')]['timeouts'], 0)
        text = p.status()
        self.assertIn('TIMES (h:mm)', text)
        self.assertIn('00-Body/low_uv', text)
        self.assertIn('elapsed since init', text)
        self.assertNotIn('      a1 ', text)
        self.assertIn('      a1 ', p.status(times=True))
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            self.assertEqual(run.main(['status', str(self.creature), '--times']), 0)
        self.assertIn('a2 ', captured.getvalue())

    def test_expand_placeholders(self):
        self.init()
        p = self.prod()
        out = p.attempt_dir('00-Body', 'high', 1)
        text = p.expand('{character_name} {out} {ref:canonical} {param:x}', '00-Body', 'high', out, {'x': 'y'})
        self.assertEqual(text, f'Walker {out} {self.creature / "Concept/front.png"} y')
        with self.assertRaises(run.Invalid):
            p.expand('{nope}', '00-Body', 'high', out, {})

    def test_surface_detail_ignores_background(self):
        flat = self.dir / 'flat.png'
        rgb = np.zeros((16, 16, 3), np.uint8)
        rgb[:8] = (128, 128, 255)
        Image.fromarray(rgb).save(flat)
        self.assertEqual(run.surface_detail_fraction(flat), 0.0)
        rgb[:4] = (190, 100, 230)
        Image.fromarray(rgb).save(flat)
        self.assertAlmostEqual(run.surface_detail_fraction(flat), 0.5)


def recipe_faults(root):
    """What is wrong with the recipes of a project folder, and the kind of each recipe: `pinned` (a project holds it by its hash and its
    tools are archived), `replaced` (archived tools, no project holds it: its place is the history) or `open` (a new model can take it)."""
    recipes, pins, faults, kinds = root / 'Pipeline/production/recipes', {}, [], {}
    for project in [p for top in ('Creatures', 'Races') for depth in ('*', '*/*') for p in root.glob(f'{top}/{depth}/Project/production.json')]:
        for e in json.loads(project.read_text(encoding='utf8')).get('events', []):
            if e['action'] in ('init', 'decision') and e.get('data', {}).get('recipe_sha256'):
                pins.setdefault(Path(e['data']['recipe']).name, []).append(project.parent.parent.name)
    for path in sorted(recipes.glob('*.json')):
        gone, archived = [], []
        for kind, spec in json.loads(path.read_text(encoding='utf8'))['kinds'].items():
            for stage in spec['stages']:
                where = f'{path.name} {kind}/{stage["id"]}'
                scripts = run.stage_scripts(stage)
                if stage['mode'] not in ('auto', 'interactive', 'missing'):
                    faults.append(f'{where}: mode {stage["mode"]}')
                if stage['mode'] == 'auto' and not [a for a in stage['argv'] if a.endswith('.py')]:
                    faults.append(f'{where}: an automatic stage names its script')
                if stage['mode'] == 'auto' and not stage.get('timeout_min', 0) > 0:
                    faults.append(f'{where}: an automatic stage names its timeout')
                if stage['mode'] == 'missing' and not stage.get('build'):
                    faults.append(f'{where}: a missing stage says what has to be built')
                archived += [f'{where}: {a}' for a in run.archived_tools(stage)]
                gone += [f'{where}: {a}' for a in scripts if not (root / a).is_file() and a not in run.archived_tools(stage)]
        faults += [f'{g} is neither in its place nor in the archive' for g in gone]
        kinds[path.name] = 'open' if not archived else 'pinned' if path.name in pins else 'replaced'
        if kinds[path.name] == 'replaced':
            faults.append(f'{archived[0]} is archived and no project holds this recipe: Docs/History/recipes, or a tool that exists')
        if kinds[path.name] == 'pinned' and not run.recipe_replacement(path):
            faults.append(f'{path.name}: held by {pins[path.name][0]}, its tools are archived, and no recipe replaces it')
    return faults, kinds


class RealRecipesCase(unittest.TestCase):
    def test_real_recipes_name_existing_tools(self):
        faults, kinds = recipe_faults(run.ROOT)
        self.assertEqual(faults, [], '\n'.join(faults))
        self.assertEqual(kinds['creature.json'], 'open', 'the default of run.py init')

    def fixture(self, root, recipes, pinned=()):
        for folder in ('Pipeline/production/recipes', 'Pipeline/archive/blender/low', 'Pipeline/low', 'Creatures/Undead/Lean Humanoid/Project'):
            (root / folder).mkdir(parents=True)
        (root / 'Pipeline/archive/blender/low/old.py').write_text('')
        (root / 'Pipeline/low/new.py').write_text('')
        for name, tool in recipes.items():
            stage = {'id': 'low', 'mode': 'auto', 'timeout_min': 5, 'argv': ['{python}', f'Pipeline/low/{tool}.py']}
            (root / f'Pipeline/production/recipes/{name}.json').write_text(json.dumps({'archetype': 'biped', 'kinds': {'body': {'stages': [stage]}}}))
        events = [{'action': 'init', 'data': {'recipe': f'Pipeline/production/recipes/{n}.json', 'recipe_sha256': 'x'}} for n in pinned]
        (root / 'Creatures/Undead/Lean Humanoid/Project/production.json').write_text(json.dumps({'events': events}))

    def faults(self, recipes, pinned=()):
        with tempfile.TemporaryDirectory(dir=run.ROOT / '_tmp') as temp:
            root = Path(temp)
            self.fixture(root, recipes, pinned)
            with patch.multiple(run, ROOT=root, RECIPES=root / 'Pipeline/production/recipes', ARCHIVE=root / 'Pipeline/archive/blender'):
                return recipe_faults(root)

    def test_a_held_recipe_may_name_an_archived_tool_and_nothing_else_that_is_missing(self):
        good = {'a_v1': 'old', 'a_v1_engine_20261225': 'new'}
        self.assertEqual(self.faults(good, ['a_v1']), ([], {'a_v1.json': 'pinned', 'a_v1_engine_20261225.json': 'open'}))
        self.assertIn('neither in its place nor in the archive', self.faults({**good, 'a_v1': 'nowhere'}, ['a_v1'])[0][0])
        self.assertIn('no recipe replaces it', self.faults({'a_v1': 'old'}, ['a_v1'])[0][0])

    def test_a_replaced_recipe_that_nobody_holds_belongs_in_the_history(self):
        faults, kinds = self.faults({'a_v1': 'old', 'a_v1_engine_20261225': 'new'})
        self.assertEqual((len(faults), kinds['a_v1.json']), (1, 'replaced'))
        self.assertIn('Docs/History/recipes', faults[0])

    def test_a_recipe_for_a_new_model_names_only_tools_in_their_place(self):
        faults, kinds = self.faults({'a_v1_engine_20261225': 'nowhere'})
        self.assertEqual((len(faults), kinds), (1, {'a_v1_engine_20261225.json': 'open'}))

    def test_the_runner_names_the_recipe_that_replaces_an_archived_one(self):
        recipes = {'a_v1.lods_20261222': 'old', 'a_v1.lods_engine_20261225': 'new', 'a_v1.engine_20261227': 'new', 'a_v1.late_20261228': 'old'}
        with tempfile.TemporaryDirectory(dir=run.ROOT / '_tmp') as temp:
            root = Path(temp)
            self.fixture(root, recipes)
            folder = root / 'Pipeline/production/recipes'
            with patch.multiple(run, ROOT=root, RECIPES=folder, ARCHIVE=root / 'Pipeline/archive/blender'):
                self.assertEqual(run.recipe_replacement(folder / 'a_v1.lods_20261222.json').stem, 'a_v1.lods_engine_20261225')
                (folder / 'a_v1.lods_engine_20261225.json').unlink()
                self.assertEqual(run.recipe_replacement(folder / 'a_v1.lods_20261222.json').stem, 'a_v1.engine_20261227')


class GuardCase(unittest.TestCase):
    INFOS = [{'project': 'creatures/undead/walker/project', 'open': ['creatures/undead/walker/project/00-body/stages/06-paint/a1'],
              'registered': {'creatures/undead/walker/project/00-body/stages/04-low_uv/a2/low/l.blend'}}]

    def deny(self, tool, cwd=None, **data):
        return guard_hook.decide({'tool_name': tool, 'tool_input': data, 'cwd': cwd or str(guard_hook.ROOT)}, self.INFOS)

    def test_file_tools(self):
        root = str(guard_hook.ROOT)
        self.assertTrue(self.deny('Write', file_path=root + r'\Creatures\Undead\Walker\Project\00-Body\x.json'))
        self.assertTrue(self.deny('Edit', file_path='Creatures/Undead/Wanderer/Project/production.json'))
        self.assertTrue(self.deny('Edit', file_path='Creatures/Undead/Walker/Project/00-Body/Stages/04-low_uv/a2/low/l.blend'))
        self.assertIsNone(self.deny('Write', file_path='Creatures/Undead/Walker/Project/00-Body/Stages/06-paint/a1/masks/m.png'))
        self.assertTrue(self.deny('Write', cwd=root + '/Creatures/Undead/Walker/Project', file_path='00-Body/x.blend'))
        self.assertIsNone(self.deny('Write', file_path='Creatures/Undead/Wanderer/Project/00-Body/x.json'))

    def test_shell(self):
        p = 'Creatures/Undead/Walker/Project'
        denied = [f'cp a.blend {p}/00-Body/', f'blender -b --python x.py -- {p}/a.blend', rf'Copy-Item a.png Creatures\Undead\Walker\Project\00-Body',
                  f'python _tmp/claude/fix.py {p}/00-Body', f'cd {p} && cp /tmp/x.blend 00-Body/x.blend', f'echo x > {p}/x.txt',
                  f'cp x.blend {p}/x.blend # Pipeline/production/run.py', f"node -e \"require('fs').writeFileSync('{p}/x.blend','x')\"",
                  'codex -c model=gpt exec - < p.md', 'cd x && codex exec -s workspace-write - < p.md', 'out=$(codex exec - < p.md)',
                  '& codex.cmd exec -', "$dest='Creatures/Undead/Walker/Project/x.blend'; Copy-Item x.blend $dest",
                  f'python Pipeline/generation/part_high_stage.py --out {p}/10-Hood/Stages/01-source/a3 --piece {p}/10-Hood --manifest m.json --submit-only > {p}/x.txt']
        for command in denied:
            self.assertTrue(self.deny('Bash', command=command), command)
        allowed = [f'ls {p}/00-Body', f'git diff -- {p}/blender-export.py', f'python Pipeline/production/run.py next Creatures/Undead/Walker',
                   f'cp a.png {p}/00-Body/Stages/06-paint/a1/review/board-1.png', 'grep -rn "codex exec" Docs', 'echo codex exec',
                   "python - <<'EOF'\ns = 'run `codex exec` directly'\nEOF", 'cp a b',
                   f'python Pipeline/render/render_ref_view_crops.py --out {p}/00-Body/Stages/06-paint/a1/review',
                   f'python Pipeline/generation/part_high_stage.py --out {p}/10-Hood/Stages/01-source/a3 --piece {p}/10-Hood --manifest m.json --submit-only']
        for command in allowed:
            self.assertIsNone(self.deny('Bash', command=command), command)

    def test_tools_that_read_registered_files(self):
        p, tools = 'Creatures/Undead/Walker/Project', 'python Pipeline'
        rig, paint = f'{p}/00-Body/Stages/04-low_uv/a2/low/l.blend', f'{p}/00-Body/Stages/06-paint/a1'
        scratch = 'Creatures/Undead/Walker/Temp/anim'
        allowed = [f'{tools}/rig/hexapod_anim_stage.py --body serpent --out {scratch} --rig {rig} --name Walker --basecolor {rig} --changes',
                   f'{tools}/rig/winged_biped_anim_stage.py --out "{scratch}" --rig "{rig}" --name Walker',
                   f'{tools}/engine/engine_export_stage.py --out {paint}/x --rig {rig} --high {rig} --contract {rig} --name Walker',
                   f'{tools}/engine/engine_check.py --delivered-fbx {rig} --rom-rig {rig} --out {scratch}',
                   f'{tools}/engine/ragdoll_bodies.py --rig {rig} --out {scratch}/bodies.json',
                   f'{tools}/engine/ue_creature_live.py Walker --bodies b.json --clips {rig} --source {p}/00-Body --out {scratch}',
                   f'"C:/Program Files/Python/python.exe" {guard_hook.ROOT.as_posix()}/Pipeline/rig/hexapod_anim_stage.py --out {scratch} --rig {rig}']
        for command in allowed:
            self.assertIsNone(self.deny('Bash', command=command), command)
        denied = [f'{tools}/rig/hexapod_anim_stage.py --out {p}/00-Body/anim --rig {rig}',          # the output is still checked
                  f'{tools}/rig/hexapod_anim_stage.py --rig {rig} --out {rig}',
                  f'{tools}/rig/hexapod_anim_stage.py --rig --out {rig}',                           # a flag is not a value
                  f'{tools}/rig/hexapod_anim_stage.py --out {scratch} --rig {rig} > {rig}',
                  f'{tools}/rig/hexapod_anim_stage.py --out {scratch} --rig {rig} --name {p}/x.blend',
                  f'{tools}/rig/hexapod_anim_stage.py --out {scratch} --rig {rig} && cp a.blend {rig}',
                  f'{tools}/engine/engine_export_stage.py --rom-board {p}/00-Body/unreal',          # this option writes
                  f'{tools}/engine/ragdoll_bodies.py --rig {rig} --out {p}/bodies.json',
                  f'python _tmp/Pipeline/rig/hexapod_anim_stage.py --out {scratch} --rig {rig}',     # the project's own tool, not a namesake
                  f'python _tmp/tool.py --rig {rig} --out {scratch}', f'blender -b {rig} --python x.py', f'cp {rig} {scratch}/l.blend',
                  f'cd {p} && python ../../../../Pipeline/rig/hexapod_anim_stage.py --out x --rig 00-Body/Stages/04-low_uv/a2/low/l.blend']
        for command in denied:
            self.assertTrue(self.deny('Bash', command=command), command)


    def test_foreground_waits(self):
        denied = ['sleep 120', 'sleep 2m', 'until [ -f x.txt ]; do sleep 5; done', 'while true; do sleep 1; done',
                  'for i in $(seq 10); do sleep 30; done', 'Start-Sleep -Seconds 300', 'while (!(Test-Path x)) { Start-Sleep 5 }',
                  'cd Docs && sleep 600', 'timeout /t 120', 'do { Start-Sleep -s 10 } while ($true)',
                  'until grep -q Ready dev.log; do sleep 0.5; done']
        for command in denied:
            self.assertTrue(self.deny('Bash', command=command), command)
            self.assertTrue(self.deny('PowerShell', command=command), command)
        allowed = ['sleep 5', 'sleep 60', 'Start-Sleep -Milliseconds 500', 'grep -rn "sleep 600" Docs', 'echo until done',
                   "python - <<'EOF'\nimport time\nwhile True:\n    time.sleep(600)\nEOF", 'timeout 600 python x.py',
                   'git log --until=2026-10-01', 'for f in *.png; do echo $f; done', 'python Pipeline/production/run.py status X']
        for command in allowed:
            self.assertIsNone(self.deny('Bash', command=command), command)
        for command in denied:
            self.assertIsNone(self.deny('Bash', command=command, run_in_background=True), command)

    def test_blender_mcp(self):
        root = str(guard_hook.ROOT).replace('\\', '/')
        code = f'bpy.ops.wm.save_as_mainfile(filepath="{root}/Creatures/Undead/Walker/Project/a.blend")'
        self.assertTrue(self.deny('mcp__blender__execute_blender_code', code=code))
        self.assertIsNone(self.deny('mcp__blender__execute_blender_code', code='print(1)'))


if __name__ == '__main__':
    unittest.main()
