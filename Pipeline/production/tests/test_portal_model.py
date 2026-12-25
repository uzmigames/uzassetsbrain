"""Results viewer (Pipeline/panel/portal.py): which model of a creature is shown."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import portal  # noqa: E402

PIECE = '00-Body'


class PaintedModelCase(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / '_tmp'   # temporary files stay inside the project
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.creature = self.root / 'Creatures/Demons/Test'
        (self.creature / 'Temp').mkdir(parents=True)
        root = patch.object(portal, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)
        self.prod = SimpleNamespace(events=[], pieces=[{'id': PIECE, 'kind': 'body'}, {'id': '01-Cleaver', 'kind': 'hand_item'}])

    def attempt(self, stage, folder, name, mtime):
        base = f'Creatures/Demons/Test/Project/{PIECE}/Stages/{folder}'
        self.prod.events.append({'action': 'open', 'piece': PIECE, 'stage': stage, 'data': {'dir': base, 'attempt': 1}})
        return self.file(f'Project/{PIECE}/Stages/{folder}/{name}', mtime)

    def file(self, name, mtime):
        path = self.creature / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x')
        os.utime(path, (mtime, mtime))
        return path

    def model(self, cited=()):
        return portal.painted_model(self.creature, self.prod, PIECE, list(cited))

    def test_runner_paint_on_the_rig(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.assertIsNone(self.model())   # nothing painted yet
        self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        self.file(f'Project/{PIECE}/Stages/05-paint/a1/maps/Body_Emissive.png', 200)
        rig = self.attempt('rig', '06-rig/a1', 'rig/rig.blend', 300)
        model = self.model()
        self.assertEqual(model['blend'], rig)
        self.assertEqual(set(model['maps']['Body']), {'basecolor', 'emissive'})
        self.assertTrue(model['registered'])

    def test_newer_temp_work_is_shown_and_marked_unregistered(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        fixed = self.file('Temp/paint-fix/maps/Body_BaseColor.png', 400)
        clips = self.file('Temp/anim-iter/2/animations.blend', 500)
        model = self.model([fixed])
        self.assertEqual((model['blend'], model['maps']['Body']['basecolor']), (clips, str(fixed)))
        self.assertFalse(model['registered'])

    def test_a_paint_in_progress_is_shown_until_the_paint_is_exported(self):
        low = self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.attempt('paint', '05-paint/a1', 'x.txt', 150)
        part = self.file('Temp/paint/work/progress/002/Body_BaseColor.png', 200)
        (part.parent / 'progress.json').write_text('{"done": ["Skin"], "total": 7}', encoding='utf8')
        lane = part.parents[2] / 'lane.json'
        lane.write_text('{"attempt": "Creatures/Demons/Test/Project/01-Cleaver/Stages/05-paint/a1"}', encoding='utf8')
        self.assertIsNone(self.model())   # the paint of another piece
        lane.write_text(f'{{"attempt": "Creatures/Demons/Test/Project/{PIECE}/Stages/05-paint/a1"}}', encoding='utf8')
        model = self.model()
        self.assertEqual((model['blend'], model['maps']['Body']['basecolor']), (low, str(part)))
        self.assertIn('being painted · 1 of 7 materials: Skin', model['label'])
        self.assertFalse(model['registered'])
        whole = self.file(f'Project/{PIECE}/Stages/05-paint/a1/maps/Body_BaseColor.png', 300)
        self.assertEqual(self.model()['maps']['Body']['basecolor'], str(whole))

    def test_a_paint_touched_up_in_final_is_shown_and_the_same_paint_is_not(self):
        self.prod.pieces[0]['texture_sets'] = ['Body']
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        paint = self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        occlusion = self.file(f'Project/{PIECE}/Stages/05-paint/a1/maps/Body_AO.png', 200)
        final = self.file('Final/master/T_Test_Body_BaseColor.png', 300)
        self.assertEqual(self.model()['maps']['Body']['basecolor'], str(paint))   # the same picture, copied at the delivery
        final.write_bytes(b'touched up')
        self.file('Final/master/T_Test_Body_ORM.png', 300)
        self.file('Final/Cleaver/master/T_Test_Cleaver_BaseColor.png', 400)   # the hand item is another piece
        model = self.model()
        self.assertEqual(model['maps'], {'Body': {'basecolor': str(final), 'orm': str(final.with_name('T_Test_Body_ORM.png')), 'ao': str(occlusion)}})
        self.assertTrue(model['registered'])

    def test_a_rig_registered_after_the_clips_does_not_hide_them(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        clips = self.file('Temp/rig/anim/animations.blend', 300)
        self.attempt('rig', '06-rig/a1', 'rig/rig.blend', 400)
        self.assertEqual(self.model()['blend'], clips)

    def test_a_hand_item_is_shown_alone_not_as_the_creature_that_holds_it(self):
        low = self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.file('Temp/rig/anim/animations.blend', 300)
        self.assertEqual(portal.moving_mesh(self.creature, self.prod, '01-Cleaver', low), low)

    def test_a_closed_project_shows_the_clips_and_maps_kept_in_docs(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        maps = self.file('Docs/sources/paint-fix/Body_BaseColor.png', 400)
        clips = self.file('Docs/sources/anim/animations.blend', 500)
        (self.creature / 'Temp').rmdir()
        model = self.model([maps])
        self.assertEqual((model['blend'], model['maps']['Body']['basecolor']), (clips, str(maps)))

    def test_the_delivered_clips_hide_an_older_set_with_more_of_them(self):
        low = self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        old, new = self.file('Temp/old/animations.blend', 300), self.file('Docs/sources/anim/animations.blend', 500)
        for folder, names in (('Temp/old/fbx', 'abc'), ('Docs/sources/anim/fbx', 'ab')):
            for n in names:
                self.file(f'{folder}/{n}.fbx', 300)
        shown = lambda: portal.moving_mesh(self.creature, self.prod, PIECE, low)
        self.assertEqual(shown(), old)                                       # nothing delivered yet: the fuller set
        for n in 'ab':
            self.file(f'Final/animations/{n}.fbx', 500)
        self.assertEqual(shown(), new)
        later = self.file('Temp/later/animations.blend', 600)
        for n in 'abcd':
            self.file(f'Temp/later/fbx/{n}.fbx', 600)
        self.assertEqual(shown(), later)                                     # work after the delivery is shown again

    def test_paint_and_clips_of_an_older_low_are_left_out(self):
        self.attempt('paint', '05-paint/a1', 'maps/Body_BaseColor.png', 200)
        self.file('Temp/rig-pilot/animations.blend', 150)
        low = self.attempt('low_uv', '03-low_uv/a2', 'low/low.blend', 300)
        self.assertIsNone(self.model())   # the paint belongs to the previous UV
        self.attempt('paint', '05-paint/a2', 'maps/Body_BaseColor.png', 400)
        self.assertEqual(self.model()['blend'], low)

    def test_the_runner_bake_is_shown_on_its_low(self):
        low = self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 300)
        old = self.attempt('bake', '04-bake/a1', 'maps/T_Body_1001_Normal.png', 200)
        with patch.object(portal.occurrences, 'state', return_value={}):
            self.prod.pieces, self.prod.recipe = [{'id': PIECE, 'kind': 'body'}], {}
            self.assertEqual(portal.model_source(self.creature, self.prod, PIECE)['maps'], {})   # a bake of the previous UV
            os.utime(old, (400, 400))
            model = portal.model_source(self.creature, self.prod, PIECE)
        self.assertEqual((model['blend'], model['maps']['bake']['normal']), (low, str(old)))
        self.assertTrue(model['registered'])

    def test_clips_are_shown_on_the_baked_low_before_the_paint(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 300)
        normal = self.attempt('bake', '04-bake/a1', 'maps/T_Body_1001_Normal.png', 400)
        self.file('Temp/anim/old/animations.blend', 200)   # clips of the previous low
        clips = self.file('Temp/anim/r4/animations.blend', 500)
        with patch.object(portal.occurrences, 'state', return_value={}):
            self.prod.pieces, self.prod.recipe = [{'id': PIECE, 'kind': 'body'}], {}
            model = portal.model_source(self.creature, self.prod, PIECE)
        self.assertEqual((model['blend'], model['maps']['bake']['normal']), (clips, str(normal)))
        self.assertFalse(model['registered'])

    def test_clips_are_shown_on_a_low_that_is_not_baked_yet(self):
        low = self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 300)
        with patch.object(portal.occurrences, 'state', return_value={}):
            self.prod.pieces, self.prod.recipe = [{'id': PIECE, 'kind': 'body'}], {}
            model = portal.model_source(self.creature, self.prod, PIECE)
            self.assertEqual((model['blend'], model['label'], model['registered']), (low, 'low (runner)', True))
            clips = self.file('Temp/rig/anim/animations.blend', 500)
            model = portal.model_source(self.creature, self.prod, PIECE)
        self.assertEqual((model['blend'], model['maps'], model['registered']), (clips, {}, False))

    def test_an_accepted_race_is_listed_under_players_with_its_concepts(self):
        from PIL import Image
        folder = self.root / 'Races/Humans/Concept'
        folder.mkdir(parents=True)
        for name in ('Hero', 'Old', 'Rejected'):
            Image.new('RGB', (4, 6)).save(folder / f'{name}.png')
        data = {'format': 'uz.races/1', 'races': [{'name': 'Human', 'folder': 'Races/Humans', 'models': {
            'Male': {'Hero': 'Concept/Hero.png', 'Old': 'Concept/Old.png'}}}]}
        (self.root / 'Races/races.json').write_text(json.dumps(data), encoding='utf8')
        listed = portal.index()
        entry = next(e for e in listed['entries'] if e['name'] == 'Human')
        self.assertEqual((entry['area'], Path(entry['models'][0]['picture']).name), ('Players', 'portrait-Hero.png'))
        steps = entry['models'][0]['process']
        self.assertEqual([(s['id'], s['state']) for s in steps[:3]], [('concept', 'done'), ('source', 'next'), ('regions', 'waiting')])
        self.assertEqual([p['name'] for p in steps[0]['pictures']], ['hero', 'old'])
        data['races'][0]['highs'] = {'Male': {'blend': 'Docs/high.blend', 'pictures': 'Concept/Hero*.png'}}   # its high: asked for, then shown
        (self.root / 'Races/races.json').write_text(json.dumps(data), encoding='utf8')
        self.assertIn('no high', ' '.join(portal.index()['problems']))
        (self.root / 'Races/Humans/Docs').mkdir()
        (self.root / 'Races/Humans/Docs/high.blend').write_bytes(b'x')
        model = next(e for e in portal.index()['entries'] if e['name'] == 'Human')['models'][0]
        self.assertEqual((model['glb'], model['stale'], model['label']), (None, True, 'high'))
        self.assertEqual((model['process'][1]['state'], len(model['process'][1]['pictures'])), ('working', 1))
        data['races'][0]['highs']['Male']['maps'] = 'Docs/maps'   # painted: the maps of a folder, by the name of their set
        (self.root / 'Races/Humans/Docs/maps').mkdir()
        for kind in ('BaseColor', 'Normal'):
            (self.root / f'Races/Humans/Docs/maps/Body_{kind}.png').write_bytes(b'x')
        self.assertEqual({k: sorted(v) for k, v in portal.race_high({**data['races'][0], 'folder': 'Races/Humans'}, 'Male')['maps'].items()}, {'Body': ['basecolor', 'normal']})
        data['races'][0]['highs']['Male']['hair'] = {'strands': 'Docs/lod0.npz', 'tint': {'beard': .1}}   # and the groom on it
        man = {**data['races'][0], 'folder': 'Races/Humans'}
        self.assertRaisesRegex(ValueError, 'no hair', portal.race_high, man, 'Male')
        (self.root / 'Races/Humans/Docs/lod0.npz').write_bytes(b'x')
        self.assertEqual(portal.race_high(man, 'Male')['hair'], {'strands': str(self.root / 'Races/Humans/Docs/lod0.npz'), 'tint': {'beard': .1}, 'share': 1, 'wide': 1})
        (folder / 'Old.png').unlink()   # a picture that is gone is reported, and the rest is still listed
        listed = portal.index()
        self.assertFalse([e for e in listed['entries'] if e['name'] == 'Human'])
        self.assertIn('Old.png', ' '.join(listed['problems']))

    def test_the_levels_of_a_newer_final_belong_to_the_body_not_to_the_hand_item(self):
        self.attempt('low_uv', '03-low_uv/a1', 'low/low.blend', 100)
        self.attempt('engine_check', '07-engine_check/a1', 'deliver/SKM_Test_LOD1.glb', 200)
        final = self.file('Final/SKM_Test_LOD1.glb', 300)
        self.assertEqual(portal.levels(self.creature, self.prod, PIECE), [final.relative_to(self.root).as_posix()])
        self.assertEqual(portal.levels(self.creature, self.prod, '01-Cleaver'), [])

    def test_sixteen_bit_grey_maps_are_scaled_not_clipped(self):
        from PIL import Image
        self.assertEqual(portal.eight_bit(Image.new('I;16', (1, 1), 25700)).getpixel((0, 0)), 100)


if __name__ == '__main__':
    unittest.main()
