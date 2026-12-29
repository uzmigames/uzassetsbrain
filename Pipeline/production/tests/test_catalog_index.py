"""The list and the preview build of the native catalogue (Pipeline/panel/portal.py --index / --build)."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import portal  # noqa: E402

NAME = 'Creatures/Demons/Test/00-Body'


class CatalogIndexCase(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / '_tmp'   # temporary files stay inside the project
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.glb = self.root / 'cache/glb'
        self.file('Creatures/Demons/Test/Project/production.json')
        self.source = {'blend': self.file('Creatures/Demons/Test/one.blend', 100), 'maps': {}, 'label': 'one'}
        self.built = []
        setup = patch.multiple(portal, ROOT=self.root, GLB=self.glb, LAST=self.glb / 'last.json', build_glb=self.fake_build,
                               production=lambda c: self.record(['00-Body', 'Assembly-v1']),
                               model_source=lambda c, p, piece: dict(self.source) if piece == '00-Body' else None)
        setup.start()
        self.addCleanup(setup.stop)
        looks = patch.object(portal.piece_look, 'KEPT', self.root / 'cache/pieces')
        looks.start()
        self.addCleanup(looks.stop)

    def record(self, pieces, events=(), stages=(), refs=()):
        """A runner's record: `stages` is {stage: (status, why)}, the same for every piece."""
        events = list(events)
        return SimpleNamespace(
            pieces=[{'id': p} for p in pieces], events=events, refs=dict(enumerate(refs)), stages=lambda piece: [{'id': s} for s in stages],
            state=lambda piece, stage: {'status': stages[stage][0], 'why': stages[stage][1], 'attempt': 1},
            lifetime=lambda piece, stage: [e for e in events if (e['piece'], e['stage']) == (piece, stage)])

    def picture(self, name, mtime=100, size=(8, 4)):
        from PIL import Image
        path = self.file(name)
        Image.new('RGB', size).save(path)
        os.utime(path, (mtime, mtime))
        return path

    def file(self, name, mtime=100, data=b'x'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.utime(path, (mtime, mtime))
        return path

    def fake_build(self, key, src, out, name):   # what the exporter leaves behind, without Blender
        self.built.append(name)
        out.write_bytes(b'glb')
        out.with_suffix('.json').write_text('{"triangles": 7, "clips": 2}')

    def body(self):
        [entry] = [e for e in portal.index()['entries'] if e['section'] == 'creatures']
        [model] = [m for m in entry['models'] if m['piece'] == '00-Body']
        return entry, model

    def test_a_model_is_listed_before_during_and_after_its_builds(self):
        _entry, model = self.body()
        self.assertEqual((model['glb'], model['stale'], model['picture']), (None, True, None))   # listed at once, to be built
        self.assertEqual((portal.build(NAME), portal.build(NAME), self.built), (0, 0, [NAME]))   # built once
        self.file('Creatures/Demons/Test/preview.png')
        entry, model = self.body()
        first = f'cache/glb/{model["key"]}.glb'
        self.assertEqual((model['glb'], model['stale'], model['picture']), (first, False, 'Creatures/Demons/Test/preview.png'))
        self.assertEqual((entry['name'], entry['family'], model['stats']['triangles']), ('Test', 'Demons', 7))
        self.source.update(blend=self.file('Creatures/Demons/Test/two.blend', 200), label='two')
        _entry, model = self.body()
        self.assertEqual((model['glb'], model['stale'], model['label']), (first, True, 'one'))   # the last one until the new one is there
        self.assertEqual(portal.build(NAME), 0)
        _entry, model = self.body()
        self.assertEqual((model['stale'], model['label']), (False, 'two'))

    def variant(self, folder, maps, mtime=200, **note):
        for m in maps:
            self.file(f'Creatures/Demons/Test/Variants/{folder}/maps/{m}.png', mtime)
        note = {'format': portal.VARIANT, 'piece': '00-Body', 'name': folder, **note}
        self.file(f'Creatures/Demons/Test/Variants/{folder}/variant.json', data=json.dumps(note).encode())

    def painted(self):
        """The creature with an original paint, on the low of its runner."""
        from PIL import Image
        base = {}
        for kind in ('BaseColor', 'Normal'):
            Image.new('RGB', (4, 4)).save(self.file(f'Creatures/Demons/Test/paint/Body_{kind}.png'))
            base[kind.lower()] = str(self.root / f'Creatures/Demons/Test/paint/Body_{kind}.png')
        self.source['maps'] = {'Body': base}
        self.file('Creatures/Demons/Test/low/low/low.blend', 100)
        opened = {'action': 'open', 'piece': '00-Body', 'stage': 'low_uv', 'data': {'dir': 'Creatures/Demons/Test/low'}}
        prod = patch.object(portal, 'production', lambda c: self.record(['00-Body'], [opened]))
        prod.start()
        self.addCleanup(prod.stop)
        return base

    def test_a_variant_is_a_model_with_its_own_maps_on_the_mesh_of_its_piece(self):
        base = self.painted()
        self.variant('Green', ['Body_BaseColor'])
        cdir = self.root / 'Creatures/Demons/Test'
        found = portal.source(cdir, portal.production(cdir), '00-Body@Green')
        own = str(cdir / 'Variants/Green/maps/Body_BaseColor.png')
        self.assertEqual((found['blend'], found['maps']), (self.source['blend'], {'Body': {'basecolor': own, 'normal': base['normal']}}))
        self.file('Creatures/Demons/Test/preview.png')
        self.file('Creatures/Demons/Test/Variants/Green/preview.png')
        with patch.object(portal, 'textures', return_value=[]):
            self.assertEqual((portal.build(f'{NAME}@Green'), self.built), (0, [f'{NAME}@Green']))
            [entry] = portal.index()['entries']
        self.assertEqual([(m['piece'], m['name'], m['variant'], m['picture'], bool(m['glb'])) for m in entry['models']],
                         [('00-Body', 'Original', '', 'Creatures/Demons/Test/preview.png', False),
                          ('00-Body@Green', 'Green', 'Green', 'Creatures/Demons/Test/Variants/Green/preview.png', True)])

    def test_a_variant_of_an_older_uv_or_with_a_bad_note_is_reported_and_the_creature_stays(self):
        self.painted()
        self.variant('Old', ['Body_BaseColor'], mtime=50)
        found = portal.index()
        self.assertEqual(([m['piece'] for e in found['entries'] for m in e['models']], found['problems']),
                         (['00-Body'], ['Creatures/Demons/Test: Creatures/Demons/Test/Variants/Old: no maps of the current UV']))
        self.assertEqual(portal.build(f'{NAME}@Old'), 1)
        self.variant('Bad', ['Body_BaseColor'], name='a/b')
        found = portal.index()
        self.assertEqual([m['name'] for e in found['entries'] for m in e['models']], ['Body'])
        self.assertIn('Variants/Bad/variant.json', found['problems'][0])

    def begun(self, stages, dirs=(), refs=(), pieces=('00-Body',)):
        """The creature with these stages; `dirs` names the attempt folders that were opened, as '<stage>/a<n>'."""
        events = [{'action': action, 'piece': '00-Body', 'stage': d.split('/')[0], 'utc': f'2026-12-23T0{hour}:00:00+00:00',
                   'data': {'dir': f'Creatures/Demons/Test/Project/00-Body/Stages/{d}', 'attempt': 1}}
                  for d in dirs for action, hour in (('open', 1), ('result', 3))]
        prod = patch.object(portal, 'production', lambda c: self.record(pieces, events, stages, refs))
        prod.start()
        self.addCleanup(prod.stop)

    def test_the_steps_say_what_is_done_what_runs_and_what_waits(self):
        base = 'Creatures/Demons/Test'
        for name in ('back', 'three_quarter', 'detail-maw'):
            self.picture(f'{base}/Project/00-Body/Stages/source/a1/review/clay-{name}.png')
        self.picture(f'{base}/Concept/Test-01-ThreeQuarter-v1.png', size=(6, 9))
        self.picture(f'{base}/preview.png')
        self.begun({'source': ('done', None), 'low_uv': ('failed', ['tool failed']), 'paint': ('pending', None), 'final': ('pending', None)},
                   ['source/a1', 'source/a2', 'low_uv/a1'], ['Concept/Test-01-ThreeQuarter-v1.png', 'Concept/contract-v1.json'])
        steps = self.body()[1]['process']
        self.assertEqual([(s['name'], s['state'], [p['name'] for p in s['pictures']]) for s in steps],
                         [('Concept', 'done', ['three quarter']), ('High', 'done', ['three quarter', 'back', 'maw']),   # a2 has none yet
                          ('Low and UV', 'redo', []), ('Paint', 'waiting', []), ('Final', 'waiting', [])])
        self.assertEqual((steps[0]['pictures'][0]['width'], steps[0]['pictures'][0]['height'], steps[2]['why']), (6, 9, 'tool failed'))
        self.assertEqual(steps[1]['end'] - steps[1]['start'], 2 * 3600)
        self.assertEqual((steps[2]['end'], steps[3]['start']), (0, 0))

    def test_a_rig_and_clips_made_beside_the_paint_show_as_made(self):
        self.file('Creatures/Demons/Test/Project/00-Body/Stages/low_uv/a1/low/low.blend', 100)
        self.begun({'low_uv': ('done', None), 'paint': ('open', None), 'rig': ('pending', None), 'engine_check': ('pending', None), 'final': ('pending', None)},
                   ['low_uv/a1', 'paint/a1'])
        states = lambda: [s['state'] for s in self.body()[1]['process'][3:]]
        self.file('Creatures/Demons/Test/Temp/rig/anim/animations.blend', 90)   # clips of an older low
        self.assertEqual(states(), ['waiting', 'waiting', 'waiting'])
        self.file('Creatures/Demons/Test/Temp/rig/rig.blend', 200)
        self.assertEqual(states(), ['working', 'waiting', 'waiting'])
        self.file('Creatures/Demons/Test/Temp/rig/anim/animations.blend', 300)
        self.assertEqual(states(), ['done', 'working', 'waiting'])             # its clips are there, so the rig is made
        names = lambda: [s['name'] for s in self.body()[1]['process'][3:]]
        self.assertEqual(names()[1], 'Animation and engine')
        for clip in ('idle', 'walk'):
            self.file(f'Creatures/Demons/Test/Temp/rig/anim/fbx/{clip}.fbx', 300)
        self.assertEqual((names()[1], states()[1]), ('Animation: 2 clips', 'working'))
        for clip in range(48):
            self.file(f'Creatures/Demons/Test/Temp/rig/anim/fbx/c{clip}.fbx', 300)
        self.assertEqual((names()[1], states()[1]), ('Animation: 50 clips', 'done'))
        fault = {'utc': '2026-12-23T19:01:12+00:00', 'action': 'open', 'id': 'OCC-0001', 'piece': '00-Body', 'title': 'Animation: an arm in the head'}
        self.file('Creatures/Demons/Test/Docs/occurrences.jsonl', data=json.dumps(fault).encode())
        self.assertEqual((names()[1], states()[1]), ('Animation: 50 clips, being fixed', 'working'))
        candidate = {'utc': '2026-12-23T19:30:00+00:00', 'action': 'wip', 'id': 'OCC-0001', 'note': 'corrected clips', 'files': []}
        self.file('Creatures/Demons/Test/Docs/occurrences.jsonl', data='\n'.join(map(json.dumps, (fault, candidate))).encode())
        self.assertEqual((names()[1], states()[1]), ('Animation: 50 clips', 'done'))   # corrected; it is resolved with Final/

    def test_the_running_step_shows_the_newest_work_before_the_runner_has_it(self):
        base, late = 'Creatures/Demons/Test', 2_000_000_000
        self.picture(f'{base}/Project/00-Body/Stages/low_uv/a1/review/checker-front.png', late)
        self.picture(f'{base}/Temp/try-1/review/checker-front.png', late - 5)
        self.picture(f'{base}/Temp/try-1/review/mask.png', late + 50)          # not a picture of this step
        self.begun({'source': ('done', None), 'low_uv': ('open', None)}, ['source/a1', 'low_uv/a1'])
        low = self.body()[1]['process'][2]
        self.assertEqual((low['state'], low['live'], [p['path'].split('/')[3] for p in low['pictures']]), ('working', False, ['Project']))
        self.picture(f'{base}/Temp/try-2/review/checker-front.png', late + 9)
        low = self.body()[1]['process'][2]
        self.assertEqual((low['live'], [p['path'] for p in low['pictures']]), (True, [f'{base}/Temp/try-2/review/checker-front.png']))

    def test_a_paint_in_progress_names_its_materials(self):
        self.begun({'source': ('done', None), 'paint': ('open', None)}, ['source/a1', 'paint/a1'])
        self.assertEqual(self.body()[1]['process'][2]['materials'], [])
        work = self.root / 'Creatures/Demons/Test/Temp/paint/work'
        for name, value in (('lane.json', {}), ('stack.json', {'regions': [{'name': n} for n in ('Skin', 'Horn', 'Iron')]}),
                            ('progress/2/progress.json', {'done': ['Skin']}), ('progress/10/progress.json', {'done': ['Skin', 'Horn']}), ('progress/now.json', {'now': 'Iron'})):
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(json.dumps(value), encoding='utf8')
        os.utime(work / 'stack.json', (2_000_000_000, 2_000_000_000))
        states = lambda: [m['state'] for m in self.body()[1]['process'][2]['materials']]
        self.assertEqual(states(), ['done', 'done', 'now'])
        os.utime(work / 'progress/now.json', (1_000_000_000, 1_000_000_000))   # left by a paint that was stopped
        self.assertEqual(states(), ['done', 'done', 'waiting'])
        (work / 'stack.json').write_text('{"regions": [', encoding='utf8')      # half written
        os.utime(work / 'stack.json', (2_000_000_000, 2_000_000_000))
        self.assertEqual(states(), [])

    def test_a_delivered_creature_is_done_whatever_the_runner_holds_open(self):
        stages = {'engine_check': ('blocked', ['time box of 1 h ran out']), 'final': ('pending', None)}
        self.begun(stages, ['engine_check/a1'])
        self.assertEqual([s['state'] for s in self.body()[1]['process']], ['done', 'late', 'waiting'])
        self.file('Creatures/Demons/Test/Final/final-manifest.json', 900)
        steps = self.body()[1]['process']
        self.assertEqual(([s['state'] for s in steps], steps[-1]['end']), (['done'] * 3, 900))

    def test_a_creature_with_fur_has_a_step_for_it_that_its_final_does_not_close(self):
        steps = lambda: [(s['id'], s['name'], s['state'], len(s['pictures'])) for s in self.body()[1]['process'] if s['id'] == 'hair']
        self.assertEqual(steps(), [])
        base = 'Creatures/Demons/Test/'
        self.picture(base + 'Temp/groom/look/with.png')
        write = lambda text: self.file(base + 'Docs/hair.json', data=text.encode())
        note = lambda state: write(json.dumps({'kind': 'groom', 'state': state, 'pictures': 'Temp/groom/look'}))
        note('working')
        self.assertEqual(steps(), [('hair', 'Fur: groom', 'working', 1)])
        self.file(base + 'Final/final-manifest.json')
        self.assertEqual([s['state'] for s in self.body()[1]['process']], ['done', 'working'])
        note('done')
        self.assertEqual([s['state'] for s in self.body()[1]['process']], ['done', 'done'])
        write('{')
        self.assertEqual(steps(), [])

    def test_a_creature_with_a_sound_plan_has_a_step_for_it_that_its_final_does_not_close(self):
        steps = lambda: [(s['name'], s['state']) for s in self.body()[1]['process'] if s['id'] == 'audio']
        self.assertEqual(steps(), [])
        base = 'Creatures/Demons/Test/'
        write = lambda name, what: self.file(base + name, data=json.dumps(what).encode())
        write('clips.json', {'clips': [{'name': 'idle'}, {'name': 'walk'}]})
        write('Audios/plan.json', {'timing': base + 'clips.json'})
        self.file(base + 'Final/final-manifest.json')
        self.assertEqual(steps(), [('Audio: 0 of 2 clips', 'working')])
        write('Audios/sounds.json', {'clips': {'idle': [{'sound': 'breath'}], 'walk': [{'sound': 'step'}]}})
        self.assertEqual(steps(), [('Audio: 2 of 2 clips', 'working')])
        write('Final/Audios/sounds.json', {'clips': {'idle': [{'sound': 'breath'}], 'walk': [{'sound': 'step'}]}})
        self.assertEqual([s['state'] for s in self.body()[1]['process']], ['done', 'done'])
        write('Audios/sounds.json', {'clips': {'idle': [{'sound': 'breath'}]}})                 # made again: Final/ holds the old ones
        self.assertEqual(steps(), [('Audio: 1 of 2 clips', 'working')])

    def test_the_lods_of_the_newest_delivery_of_the_current_low(self):
        base = 'Creatures/Demons/Test'
        self.begun({'low_uv': ('done', None)}, ['low_uv/a1', 'engine_check/a1'])
        self.file(f'{base}/Project/00-Body/Stages/low_uv/a1/low/low.blend', 200)
        for level in (1, 2):
            self.file(f'{base}/Final/SKM_Test_LOD{level}.glb', 150)
            self.file(f'{base}/Project/00-Body/Stages/engine_check/a1/deliver/SKM_Test_LOD{level}.glb', 100)
        self.assertEqual(self.body()[1]['lods'], [])                           # all older than the low
        for level in (1, 2):
            self.file(f'{base}/Final/SKM_Test_LOD{level}.glb', 300)
        self.assertEqual(self.body()[1]['lods'], [f'{base}/Final/SKM_Test_LOD{n}.glb' for n in (1, 2)])

    def mesh(self, name, meshes, bones=(), mtime=300):
        """A small GLB: `meshes` is {name: (material, points, uv, faces, bone or None)}; its skin has `bones` in that order."""
        import numpy as np
        views, accessors, data = [], [], b''

        def add(values, kind, code, shape):
            nonlocal data
            values = np.array(values, kind)
            views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': values.nbytes})
            accessors.append({'bufferView': len(views) - 1, 'componentType': code, 'count': len(values), 'type': shape})
            data += values.tobytes() + bytes(-values.nbytes % 4)
            return len(accessors) - 1
        doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(bones) + len(meshes)))}],
               'nodes': [{'name': b} for b in bones], 'meshes': [], 'materials': [], 'images': [{'mimeType': 'image/png', 'bufferView': 0}],
               'textures': [{'source': 0}]}
        for label, (material, points, uv, faces, bone) in meshes.items():
            at = {'POSITION': add(points, '<f4', 5126, 'VEC3'), 'TEXCOORD_0': add(uv, '<f4', 5126, 'VEC2')}
            if bone:
                at.update(JOINTS_0=add([[bones.index(bone), 0, 0, 0]] * len(points), '<u1', 5121, 'VEC4'),
                          WEIGHTS_0=add([[1, 0, 0, 0]] * len(points), '<f4', 5126, 'VEC4'))
            doc['meshes'].append({'primitives': [{'attributes': at, 'indices': add(np.reshape(faces, (-1, 1)), '<u2', 5123, 'SCALAR'),
                                                  'material': len(doc['materials'])}]})
            doc['nodes'].append({'name': label, 'mesh': len(doc['meshes']) - 1, **({'skin': 0} if bone else {})})
            doc['materials'].append({'name': material, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}}})
        if bones:
            doc['skins'] = [{'joints': list(range(len(bones)))}]
        text = json.dumps({**doc, 'buffers': [{'byteLength': len(data)}], 'bufferViews': views, 'accessors': accessors}).encode()
        text += b' ' * (-len(text) % 4)
        return self.file(name, mtime, struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(data), len(text), 0x4E4F534A) + text
                         + struct.pack('<II', len(data), 0x004E4942) + data)

    def held(self, view):
        """(meshes and their triangles, the material, points and bones of the last one) of a level the viewer opens."""
        import numpy as np
        from Pipeline.engine.engine_export_stage import glb_document
        doc, data = glb_document(self.root / view)
        self.assertNotIn('images', doc)
        part = doc['meshes'][-1]['primitives'][0]

        def read(index, kind, width):
            a = doc['accessors'][index]
            return np.frombuffer(data, kind, a['count'] * width, doc['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1, width)
        used = read(part['attributes']['JOINTS_0'], '<u1', 4)[:, 0]
        return ([(n['name'], doc['accessors'][doc['meshes'][n['mesh']]['primitives'][0]['indices']]['count'] // 3) for n in doc['nodes'] if 'mesh' in n],
                doc['materials'][part['material']]['name'], read(part['attributes']['POSITION'], '<f4', 3).tolist(),
                {doc['nodes'][doc['skins'][0]['joints'][j]]['name'] for j in used})

    def test_the_levels_of_a_creature_show_the_item_in_its_hand(self):
        base, stages = 'Creatures/Demons/Test', 'Creatures/Demons/Test/Project/00-Body/Stages'
        skin = ('Body', [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 0], [1, 0], [0, 1]], [[0, 1, 2]], 'root')
        square = [[0, 0], [1, 0], [1, 1], [0, 1]]
        hand = ('preview_Cleaver', [[5, 0, 0], [5, 2, 0], [5, 2, 2], [5, 0, 2]], square, [[0, 1, 2], [0, 2, 3]], 'hand_r')

        def preview(key, src, out, name):
            self.fake_build(key, src, out, name)
            self.mesh(out.relative_to(self.root), {'Body': ('preview_Body', *skin[1:]), 'Cleaver': hand}, ('grip', 'hand_r', 'root'))
        self.begun({'low_uv': ('done', None)}, ['low_uv/a1', 'engine_check/a1'], pieces=['00-Body', '01-Cleaver'])
        record = portal.production(None)
        self.file(f'{stages}/low_uv/a1/low/low.blend', 200)
        body = [rel for rel in (f'{stages}/engine_check/a1/deliver/SKM_Test_LOD{n}.glb' for n in (1, 2))
                if self.mesh(rel, {'Body': skin}, ('root', 'hand_r'))]
        delivered = [(self.root / f).read_bytes() for f in body]
        with patch.multiple(portal, build_glb=preview, production=lambda c: record):
            self.assertEqual(portal.build(NAME), 0)
            model = self.body()[1]
            self.assertEqual((model['lods'], model['stale']), (body, False))   # no hand item: the delivered files, as they are
            record.pieces[1]['kind'] = 'hand_item'
            model, before = self.body()[1], model
            self.assertEqual((model['lods'], model['stale']), (body, True))    # to be built, the delivered ones until then
            self.assertNotEqual(model['key'], before['key'])
            self.assertEqual(portal.build(NAME), 0)
            model = self.body()[1]
            self.assertFalse(model['stale'])
            for view in model['lods']:   # an item without levels is shown whole
                self.assertEqual(self.held(view), ([('Body', 1), ('Cleaver', 2)], 'preview_Cleaver', hand[1], {'hand_r'}))
            # its LOD1, in the frame it is delivered in; another item's LOD2, that is no part of this one
            self.mesh(f'{base}/Temp/cleaver/deliver/SM_Test_Cleaver_LOD1.glb', {'L': ('Cleaver', [[0, 0, 0], [0, 0, 2], [2, 0, 2]], square[:3], [[0, 1, 2]], None)})
            self.mesh(f'{base}/Temp/other/deliver/SM_Test_Other_LOD2.glb', {'L': ('Other', [[0, 0, 0], [0, 0, 9], [9, 0, 9]], square[:3], [[0, 1, 2]], None)})
            self.assertTrue(self.body()[1]['stale'])
            self.assertEqual(portal.build(NAME), 0)
            first, second = self.body()[1]['lods']
        self.assertEqual(self.held(first), ([('Body', 1), ('Cleaver', 1)], 'preview_Cleaver', hand[1][:3], {'hand_r'}))
        self.assertEqual(self.held(second)[0], [('Body', 1), ('Cleaver', 2)])
        self.assertEqual([(self.root / f).read_bytes() for f in body], delivered)   # what is delivered is not touched

    def test_a_piece_that_was_not_begun_is_listed_with_its_own_concept(self):
        for name in ('Test-01-Front-v1', 'Test-03-Cleaver-Sheet-v1'):
            self.picture(f'Creatures/Demons/Test/Concept/{name}.png')
        self.begun({'source': ('pending', None)}, refs=['Concept/Test-01-Front-v1.png', 'Concept/Test-03-Cleaver-Sheet-v1.png'], pieces=('00-Body', '01-Cleaver'))
        entry, body = self.body()
        cleaver = entry['models'][1]
        self.assertEqual((cleaver['piece'], cleaver['glb'], cleaver['stale'], Path(cleaver['picture']).stem),
                         ('01-Cleaver', None, False, 'Test-03-Cleaver-Sheet-v1'))
        self.assertEqual((Path(body['picture']).stem, len(body['process'][0]['pictures'])), ('Test-01-Front-v1', 2))

    def test_a_creature_that_was_just_asked_for_shows_its_concept(self):
        now = portal.time.time()
        for version in (1, 2):
            self.picture(f'Creatures/Fey/New One/Concept/New-One-01-Front-v{version}.png', now)
        self.picture('Creatures/Fey/Forgotten/Concept/Forgotten-01-Front-v1.png', now - 90 * 86400)
        self.picture('Creatures/Fey/Shelved/Concept/Shelved-01-Front-v1.png', now)
        self.file('Archives/Creatures/Fey/Shelved/notes.txt')
        entries = [e for e in portal.index()['entries'] if e['name'] != 'Test']
        self.assertEqual([e['name'] for e in entries], ['New One'])
        [model] = entries[0]['models']
        self.assertEqual((model['picture'], model['glb'], model['stale']), ('Creatures/Fey/New One/Concept/New-One-01-Front-v2.png', None, False))
        self.assertEqual([s['state'] for s in model['process']], ['working'] + ['waiting'] * len(portal.STEPS))
        self.assertEqual([p['name'] for p in model['process'][0]['pictures']], ['front'])

    def test_a_failed_build_and_a_second_builder_are_told_apart(self):
        with patch.object(portal, 'build_glb', lambda *a: None):
            self.assertEqual(portal.build(NAME), 1)
        self.assertEqual(portal.build('Creatures/Demons/Test/Assembly-v1'), 1)   # nothing to build it from
        inner = []
        with patch.object(portal, 'build_glb', lambda *a: inner.append(portal.build(NAME))):
            portal.build(NAME)
        self.assertEqual(inner, [2])

    def test_an_environment_lists_its_level_and_its_props(self):
        for name in ('', 'Props/BroodColumn/', 'Props/01-Altar/'):
            self.file(f'Environments/Cave/{name}preview.png')
        self.file('Environments/Cave/Props/Empty/notes.txt')
        self.file('Environments/Cave/Props/01-Altar/Altar.glb', 300)
        [cave] = [e for e in portal.index()['entries'] if e['section'] == 'scenery']
        self.assertEqual([(m['piece'], m['name'], m['glb']) for m in cave['models']],
                         [('', 'Whole level', None), ('01-Altar', 'Altar', 'Environments/Cave/Props/01-Altar/Altar.glb'), ('BroodColumn', 'Brood Column', None)])
        self.assertEqual((cave['time'], cave['models'][2]['picture']), (300, 'Environments/Cave/Props/BroodColumn/preview.png'))

    def test_the_props_of_an_environment_are_one_scene_and_not_one_row_each(self):
        cave = self.root / 'Environments/Cave'
        for name in ('Bell', 'Altar'):
            self.file(f'Environments/Cave/Project/kit/SM_Prop_{name}.npz', 200)
            self.file(f'Environments/Cave/Props/{name}/preview.png')
        self.file('Environments/Cave/preview.png', 300)
        made = []

        def run(command, **_options):   # what props_scene.py leaves behind
            made.append([Path(c).name for c in command])
            out = Path(command[command.index('--out') + 1])
            out.write_bytes(b'glb')
            out.with_suffix('.json').write_text('{"triangles": 9, "objects": 2, "scene": [{"name": "Altar", "triangles": 4, "vertices": 3}]}')
            return SimpleNamespace(returncode=0, stdout='', stderr='')

        def listed():
            [entry] = [e for e in portal.index()['entries'] if e['section'] == 'scenery']
            return entry['models']
        self.glb.mkdir(parents=True)
        props, level = listed()
        self.assertEqual((props['piece'], props['glb'], props['stale'], level['piece'], level['picture']), ('Props', None, True, 'Level', 'Environments/Cave/preview.png'))
        with patch.object(portal.subprocess, 'run', run):
            self.assertEqual(portal.build('Environments/Cave/Props'), 0)
            self.assertEqual(portal.build('Environments/Cave/Props'), 0)
        self.assertEqual([c[1:2] + c[4:] for c in made], [['props_scene.py', 'SM_Prop_Altar.npz', 'SM_Prop_Bell.npz']])   # once
        props = listed()[0]
        self.assertEqual((props['stale'], props['stats'], props['scene'][0]['name'], props['time']), (False, {'triangles': 9, 'objects': 2}, 'Altar', 200))
        first = props['glb']
        self.assertTrue((self.root / first).is_file())
        self.file('Environments/Cave/Project/kit/SM_Prop_Bell.npz', 400)   # a prop was changed: the old scene stays until the new one is made
        props = listed()[0]
        self.assertEqual((props['stale'], props['glb'], props['scene'][0]['name']), (True, first, 'Altar'))
        self.assertGreater(props['after'], portal.time.time())
        self.assertEqual(portal.build('Environments/Cave/Props'), 2)   # it was made a moment ago: not now
        with patch.object(portal, 'REST', 0), patch.object(portal.subprocess, 'run', side_effect=OSError('no python')):
            self.assertEqual(portal.build('Environments/Cave/Props'), 1)
        self.assertIn('no python', (self.glb / f'{portal.scenes(cave)[0]["key"]}.log').read_text(encoding='utf8'))
        self.assertEqual(portal.build('Environments/Empty/Props'), 1)

    def test_an_environment_lists_the_scenes_of_its_own_file(self):
        """A map shows the level that was built, not only its props."""
        for name in ('kit/SM_Prop_Bell', 'kit/SM_Ground_0', 'arena/SM_Rock_0', 'arena/SM_Rock_1'):
            self.file(f'Environments/Cave/Project/{name}.npz', 200)
        self.file('Environments/Cave/Project/plan.json')
        self.picture('Environments/Cave/preview.png', 300)
        self.picture('Environments/Cave/Media/Gate.png', 300)
        self.picture('Environments/Cave/Textures/T_Stone.png', 300)
        note = {'format': 'uz.environment/1', 'textures': 'Textures', 'scenes': [
            {'piece': 'Level', 'name': 'The level', 'unit': 'rooms', 'view': [-45, 52], 'level': 'Project/plan.json', 'kit': ['Project/kit', 'Project/arena'],
             'photos': {'gate': 'Media/Gate.png', 'hall': 'Media/not-taken.png'}},
            {'piece': 'Rocks', 'name': 'Rocks', 'unit': 'pieces', 'files': ['Project/arena/SM_Rock_*.npz', 'Project/arena/SM_Rock_0.npz']},
            {'piece': 'Plants', 'name': 'Plants', 'unit': 'pieces', 'files': ['Project/plants/*.npz']}]}
        self.file('Environments/Cave/catalog.json', data=json.dumps(note).encode())
        made = []

        def run(command, **_options):
            made.append([Path(c).name for c in command[1:2] + command[4:]])
            out = Path(command[command.index('--out') + 1])
            out.write_bytes(b'glb')
            out.with_suffix('.json').write_text('{"triangles": 9, "objects": 2, "scene": [{"name": "Ash Gate", "id": "gate", "triangles": 4, "vertices": 3}, {"name": "Hall", "id": "hall", "triangles": 5, "vertices": 3}]}')
            return SimpleNamespace(returncode=0, stdout='', stderr='')

        def listed():
            found = portal.index()
            [entry] = [e for e in found['entries'] if e['section'] == 'scenery']
            return entry['models'], found['problems']
        self.glb.mkdir(parents=True)
        (level, rocks), problems = listed()   # what has no files yet is not listed
        self.assertEqual((level['piece'], level['picture'], level['photo']['path'], level['view'], level['unit'], level['glb'], level['stale'], problems),
                         ('Level', 'Environments/Cave/preview.png', 'Environments/Cave/preview.png', [-45, 52], 'rooms', None, True, []))
        self.assertEqual((rocks['piece'], rocks['unit'], rocks['picture'], rocks['stale']), ('Rocks', 'pieces', None, True))
        with patch.object(portal.subprocess, 'run', run):
            self.assertEqual([portal.build(f'Environments/Cave/{p}') for p in ('Level', 'Rocks', 'Rocks', 'Plants', 'Other')], [0, 0, 0, 1, 1])
        self.assertEqual(made, [['level_scene.py', '--level', 'plan.json', '--kit', 'kit', '--kit', 'arena', '--textures', 'Textures'],
                                ['props_scene.py', '--textures', 'Textures', 'SM_Rock_0.npz', 'SM_Rock_1.npz']])
        self.assertEqual(portal.previews()['Environments/Cave/Rocks']['stats'], {'triangles': 9, 'objects': 2})   # shown even when one of its files changes before the list is written
        level, rocks = listed()[0]
        self.assertEqual((level['stale'], level['scene'][0]['photo']['path'], level['scene'][0]['photo']['name'], 'photo' in level['scene'][1]),
                         (False, 'Environments/Cave/Media/Gate.png', 'Ash Gate', False))
        self.file('Environments/Cave/Project/kit/SM_Ground_0.npz', 400)   # it stands in the level and is no rock
        level, rocks = listed()[0]
        self.assertEqual((level['stale'], bool(level['glb']), rocks['stale']), (True, True, False))
        self.picture('Environments/Cave/Textures/T_Stone.png', 500)
        self.assertTrue(listed()[0][1]['stale'])
        self.file('Environments/Cave/catalog.json', data=b'{"format": "other"}')   # a bad file hides nothing
        models, problems = listed()
        self.assertEqual(([m['piece'] for m in models], len(problems)), (['Props', 'Level'], 1))

    def test_a_map_is_shown_with_the_meshes_the_game_gets(self):
        """The number of triangles of a map is the one of the meshes of the game, not of the sculptures."""
        cave = self.root / 'Environments/Cave'
        for name in ('kit/SM_Prop_Bell', 'kit/SM_Prop_Urn', 'kit/SM_Prop_Web', 'kit/SM_Rock_0', 'kit/SM_Rock_1', 'low/SM_Rock_0_LOD0', 'low/SM_Rock_0_LOD1'):
            self.file(f'Environments/Cave/Project/{name}.npz', 200)
        self.file('Environments/Cave/Project/plan.json')
        for name in ('Bell/Final/SM_Bell.glb', 'Bell/Project/packed.npz', 'Urn/Project/packed.npz'):
            self.file(f'Environments/Cave/Props/{name}', 200)
        note = {'format': 'uz.environment/1', 'low': ['Project/low'], 'props': 'Props', 'scenes': [
            {'piece': 'Level', 'name': 'The level', 'unit': 'rooms', 'level': 'Project/plan.json', 'kit': ['Project/kit']},
            {'piece': 'All', 'name': 'All', 'unit': 'pieces', 'files': ['Project/kit/*.npz']}]}

        def scenes():
            level, every = portal.scenes(cave, note)
            return level, every, ['|'.join(Path(p).name for p in c.split('|')) for c in every['call'][1:]]
        level, every, call = scenes()
        # finished; low with the look of its sculpture; neither; the low of a stone; a stone without one
        self.assertEqual(call, ['SM_Bell.glb', 'SM_Prop_Urn.npz|packed.npz', 'SM_Prop_Web.npz', 'SM_Rock_0_LOD0.npz', 'SM_Rock_1.npz'])
        self.assertEqual([Path(c).name for c in level['call'][3:]], ['--kit', 'kit', '--low', 'low', '--props', 'Props'])
        self.file('Environments/Cave/Props/Urn/Final/SM_Urn.glb', 400)   # finished: both scenes are to be made again
        later, all_later, call = scenes()
        self.assertEqual(call[1], 'SM_Urn.glb')
        self.assertTrue(level['key'] != later['key'] and every['key'] != all_later['key'])

    def test_a_map_has_the_steps_of_its_pieces(self):
        """The steps of a map are counted over its pieces, from the first picture on."""
        for name in ('BarnDoor', 'Bell', 'Urn', 'Web'):
            self.file(f'Environments/Cave/Project/standins/SM_Prop_{name}.npz', 200)
            self.picture(f'Environments/Cave/Concept/Props/{name}.png', 150)
        self.file('Environments/Cave/Project/plan.json', data=b'["SM_Prop_BarnDoor", "SM_Prop_Bell", "SM_Prop_Urn"]')
        note = {'format': 'uz.environment/1', 'props': 'Props', 'sketches': 'Project/standins', 'scenes': [
            {'piece': 'Pieces', 'name': 'Pieces', 'unit': 'pieces', 'files': ['Project/standins/*.npz']},
            {'piece': 'Level', 'name': 'The level', 'unit': 'rooms', 'level': 'Project/plan.json', 'kit': ['Project/standins']}]}
        self.file('Environments/Cave/catalog.json', data=json.dumps(note).encode())
        self.glb.mkdir(parents=True)

        def run(command, **_options):
            out = Path(command[command.index('--out') + 1])
            out.write_bytes(b'glb')
            out.with_suffix('.json').write_text(json.dumps({'triangles': 9, 'scene': [{'name': n, 'triangles': 4, 'vertices': 3} for n in ('Barn Door', 'Bell', 'Urn', 'Web')]}))
            return SimpleNamespace(returncode=0, stdout='', stderr='')

        def listed():
            [entry] = [e for e in portal.index()['entries'] if e['section'] == 'scenery']
            pieces = entry['models'][0]
            return {s['id']: (s['name'], s['state'], s.get('share')) for s in pieces['process']}, {r['name']: (r['state'], r['share']) for r in pieces.get('scene', [])}, pieces
        with patch.object(portal.subprocess, 'run', run):
            self.assertEqual(portal.build('Environments/Cave/Pieces'), 0)
        steps, rows, pieces = listed()
        self.assertEqual(list(steps), ['concept', 'sketch', 'high', 'low_uv', 'bake', 'paint', 'final', 'level'])
        self.assertEqual((steps['sketch'], steps['high'], steps['low_uv']), (('Pre-high: 4 of 4', 'done', None), ('High: 0 of 4', 'next', None), ('Low and UV: 0 of 4', 'waiting', None)))
        self.assertEqual((rows['Barn Door'], pieces['stale']), (('Pre-high', 1 / 6), False))

        own = 'Environments/Cave/Props/'
        self.file('Environments/Cave/Project/local/Bell-trellis.glb', 200)
        self.file('Environments/Cave/Project/local/Bell-direct.glb', 300)   # the newest generation counts, by whichever generator
        self.file(own + 'Bell/Project/high.npz', 310)
        self.file(own + 'Bell/Project/packed.npz', 290)                      # the low of the form before it
        for name in ('Urn', 'Web'):                                          # built by script: they have only what is delivered
            self.file(own + f'{name}/Final/SM_{name}.glb', 400)
            self.picture(own + f'{name}/preview.png', 400)
        steps, rows, pieces = listed()
        self.assertEqual((steps['high'], steps['low_uv'], steps['final']), (('High: 3 of 4', 'working', .75), ('Low and UV: 2 of 4', 'working', .5), ('Final: 2 of 4', 'working', .5)))
        self.assertEqual(rows, {'Barn Door': ('Pre-high', 1 / 6), 'Bell': ('High', 2 / 6), 'Urn': ('Finished', 1), 'Web': ('Finished', 1)})
        self.assertTrue(pieces['stale'])                                     # the scene shows the high next
        [scene] = [s for s in portal.scenes(self.root / 'Environments/Cave') if s['piece'] == 'Pieces']
        self.assertEqual([Path(c).name for c in scene['call'][1:]], ['SM_Prop_BarnDoor.npz', 'high.npz', 'SM_Urn.glb', 'SM_Web.glb'])
        self.picture('Environments/Cave/preview.png', 500)                   # delivered: what its level does not place does not count any more
        self.assertEqual(listed()[0]['high'], ('High: 2 of 3', 'working', 2 / 3))

    def test_a_piece_alone_has_a_file_of_its_own_for_each_of_its_looks(self):
        """The preview shows each state of a piece (high, low, painted) from a file of its own."""
        import numpy as np
        from PIL import Image
        own, look = self.root / 'Environments/Old Cave/Props/Bell', portal.piece_look
        points, faces = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 2.]]), np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])

        def mesh(name, time, **arrays):
            file = self.file(own / f'Project/{name}.npz')
            np.savez(file, **arrays)
            os.utime(file, (time, time))

        def picture(path, time):
            file = own / f'Project/{path}'
            file.parent.mkdir(parents=True, exist_ok=True)
            Image.new('RGB', (4, 4), (128, 128, 255)).save(file)
            os.utime(file, (time, time))

        def shown(name):
            raw = look.make(own, name).read_bytes()
            doc = json.loads(raw[20:20 + int.from_bytes(raw[12:16], 'little')])
            [part] = doc['meshes'][0]['primitives']
            return doc['accessors'][part['indices']]['count'] // 3, doc['accessors'][part['attributes']['POSITION']]['max'], len(doc.get('images', [])), doc['materials'][0]
        self.assertEqual(look.looks(own), ({}, ''))                          # still a sketch: the scene shows it
        mesh('high', 100, v=points, f=faces)
        self.assertEqual((list(look.looks(own)[0]), look.looks(own)[1]), (['High'], 'High'))
        count, highest, images, material = shown('High')
        self.assertEqual((count, highest, images, material['doubleSided']), (4, [1, 2, 0], 0, True))   # every triangle, upright, seen from inside too
        first = look.make(own, 'High')
        mesh('high', 110, v=points * 3, f=faces)
        self.assertEqual(shown('High')[1], [3, 6, 0])                        # a newer high: another file, and the one before it goes
        self.assertFalse(first.exists())
        mesh('packed', 120, co=points, tri=faces, uv=np.zeros((4, 3, 2)) + [[0, 0], [1, 0], [0, 1]])
        self.assertEqual((list(look.looks(own)[0]), look.looks(own)[1]), (['High', 'Low'], 'High'))    # as in its scene: the high, until its relief is on the low
        self.assertEqual((shown('Low')[0], shown('Low')[2]), (4, 0))
        picture('maps/Bell_Normal.png', 130)
        self.file(own / 'Project/maps/bake.json', 131)
        self.assertEqual((look.looks(own)[1], shown('Low')[2], 'normalTexture' in shown('Low')[3]), ('Low', 1, True))
        for kind in ('BaseColor', 'Normal', 'ORM'):
            picture(f'paint/out/Bell_{kind}.png', 140)
        self.assertEqual((look.looks(own)[1], shown('Painted')[2], sorted(shown('Painted')[3])), ('Painted', 3, ['name', 'normalTexture', 'occlusionTexture', 'pbrMetallicRoughness']))
        final = self.file(own / 'Final/SM_Bell.glb', 150)
        self.assertEqual(look.make(own, 'Painted'), final)                   # delivered: its own file, as it is
        row = portal.piece_state(own.parents[1], 'Bell', {'paint': 140}, ['high', 'low_uv', 'bake', 'paint', 'final'])
        self.assertEqual((row['folder'], row['look'], [v['name'] for v in row['looks']]), ('Environments/Old Cave/Props/Bell', 'Painted', ['High', 'Low', 'Painted']))
        self.assertEqual(row['looks'][2], {'name': 'Painted', 'glb': 'Environments/Old Cave/Props/Bell/Final/SM_Bell.glb', 'time': 150})
        self.assertRegex(row['looks'][0]['glb'], r'^cache/pieces/OldCave-Bell-High-[0-9a-f]{12}\.glb$')

    def test_a_creature_is_seen_as_a_sketch_until_its_high_can_be_shown(self):
        """The pre-high: a sketch in flat colours stands in the catalogue until the high replaces it."""
        now = portal.time.time()
        self.picture('Creatures/Undead/Walker/Concept/Walker-01-Front-v1.png', now)
        self.file('Creatures/Undead/Walker/Docs/sketch/sketch.npz', now)

        def first(name):
            [entry] = [e for e in portal.index()['entries'] if e['name'] == name]
            return entry['models'][0]
        model = first('Walker')
        self.assertEqual(([s['id'] for s in model['process'][:3]], model['process'][1]['state'], model['glb'], model['stale']), (['concept', 'sketch', 'source'], 'done', None, True))
        self.glb.mkdir(parents=True, exist_ok=True)

        def run(command, **_options):
            out = Path(command[command.index('--out') + 1])
            out.write_bytes(b'glb')
            out.with_suffix('.json').write_text('{"triangles": 9, "scene": []}')
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch.object(portal.subprocess, 'run', run):
            self.assertEqual(portal.build('Creatures/Undead/Walker/'), 0)   # as the window asks for it: the piece has no name yet
        model = first('Walker')
        self.assertEqual((bool(model['glb']), model['stale'], model['sketch'], model['stats']), (True, False, True, {'triangles': 9}))

        self.file('Creatures/Demons/Test/Docs/sketch/sketch.glb')            # one of the runner: until its high is built
        model = first('Test')
        self.assertEqual((model['glb'], model['sketch'], model['stale']), ('Creatures/Demons/Test/Docs/sketch/sketch.glb', True, True))
        self.assertEqual(portal.build(NAME), 0)
        model = first('Test')
        self.assertEqual((model['glb'].startswith('cache/glb/'), 'sketch' in model), (True, False))

    def test_creatures_and_maps_are_listed_in_the_first_biome_that_names_them(self):
        self.file('Environments/Cave/preview.png')
        self.picture('Creatures/Undead/Walker/Concept/Walker-01-Front-v1.png', portal.time.time())
        found = portal.index()
        self.assertEqual((found['groups'], {e['group'] for e in found['entries']}), ([], {''}))   # without the file nothing is grouped

        def grouped(*biomes, **note):
            note = {'format': 'uz.biomes/1', 'biomes': [{'name': n, 'members': m} for n, m in biomes], **note}
            self.file(portal.BIOMES, data=json.dumps(note).encode())
            found = portal.index()
            return found['groups'], {e['name']: e['group'] for e in found['entries']}, found['problems']
        self.assertEqual(grouped(('Swamp', ['Creatures/*/Nobody']), ('Green', ['Creatures/Demons/*', 'Environments/Cave']), ('All', ['Creatures/Demons/Test'])),
                         (['Green', portal.NO_BIOME], {'Test': 'Green', 'Cave': 'Green', 'Walker': portal.NO_BIOME}, []))
        groups, names, problems = grouped(format='something else')   # a bad file hides nothing
        self.assertEqual((groups, set(names), len(problems)), ([], {'Test', 'Cave', 'Walker'}, 1))
        self.assertIn(portal.BIOMES, problems[0])

    def test_a_finished_creature_of_a_biome_with_a_map_has_its_screenshots(self):
        note = {'format': 'uz.biomes/1', 'biomes': [{'name': 'Green', 'members': ['Creatures/Demons/*', 'Environments/Cave']}]}
        self.file(portal.BIOMES, data=json.dumps(note).encode())
        state = ['done']

        def screenshots():
            with patch.object(portal, 'process', lambda c, p, piece: [{'id': 'final', 'state': state[0], 'pictures': []}]):
                found = portal.index()
            return next(e for e in found['entries'] if e['name'] == 'Test')['models'][0].get('screenshots'), found['problems']
        self.assertEqual(screenshots(), (None, []))              # the biome has no map yet
        self.file('Environments/Cave/preview.png')
        self.picture('Creatures/Demons/Test/Screenshots/01-lair.png', size=(16, 9))
        self.assertEqual(screenshots(), (None, []))              # no tab before its scene is set up
        shots = [{'name': '01-lair', 'title': 'Lair'}, {'name': '02-soon', 'title': 'Soon'}, {'name': '03-gone', 'title': 'Gone'}]
        listing = 'Creatures/Demons/Test/Screenshots/scene.json'
        self.file(listing, data=json.dumps({'format': 'uz.photo-set/1', 'shots': shots}).encode())
        self.assertEqual(screenshots(), ([{'name': 'Lair', 'path': 'Creatures/Demons/Test/Screenshots/01-lair.png', 'width': 16, 'height': 9}], []))
        # its 3D set, once it is made; and the views the owner kept in the viewer, after the others
        sets = self.root / 'Pipeline/panel/cache/sets'
        self.file('Pipeline/panel/cache/sets/Demons/Test/01-lair.uzset')
        self.file('Pipeline/panel/cache/sets/Demons/Test/02-soon.uzset')
        self.picture('Creatures/Demons/Test/Screenshots/view-1.png', size=(16, 9))
        view = {'name': 'view-1', 'title': 'My view 1', 'set': '01-lair', 'state': 'waiting', 'lens': [0] * 10, 'light': 0, 'camera': {}}
        kept = 'Creatures/Demons/Test/Screenshots/views.json'
        self.file(kept, data=json.dumps({'format': 'uz.views/1', 'views': [view]}).encode())
        with patch.object(portal, 'SETS', sets):
            lair, soon, own = screenshots()[0]
        self.assertEqual((soon['name'], soon['path'], 'set' in soon), ('Soon', 'Creatures/Demons/Test/Screenshots/02-soon.png', True))   # its set is there, not yet its picture
        self.assertEqual((lair['set'], 'own' in lair), ('Pipeline/panel/cache/sets/Demons/Test/01-lair.uzset', False))
        self.assertEqual((own['name'], own['own'], own['state'], own['set'], own['lens']), ('My view 1', True, 'waiting', lair['set'], [0] * 10))

        def viewer(call, **_):                                   # the final picture takes the place of the quick one
            (self.root / 'Creatures/Demons/Test/Screenshots/view-1.png').write_bytes(b'final')
            return subprocess.CompletedProcess(call, 0)
        turn = patch.object(portal, 'gpu_turn').start()          # the card is not waited for here
        self.addCleanup(patch.stopall)
        with patch.object(portal.subprocess, 'run', viewer):
            self.assertEqual(portal.take_photograph('Creatures/Demons/Test', 'view-1'), 0)
        self.assertEqual((turn.take.call_count, turn.give.call_count), (1, 1))
        self.assertEqual(json.loads((self.root / kept).read_text(encoding='utf8'))['views'][0]['state'], 'done')
        with patch.object(portal.subprocess, 'run', lambda call, **_: subprocess.CompletedProcess(call, 1)):
            self.assertEqual(portal.take_photograph('Creatures/Demons/Test', 'view-1'), 1)
        self.assertEqual(json.loads((self.root / kept).read_text(encoding='utf8'))['views'][0]['state'], 'failed')
        self.assertEqual(portal.take_photograph('Creatures/Demons/Test', 'nobody'), 1)
        (self.root / kept).unlink()
        state[0] = 'working'
        self.assertIsNone(screenshots()[0])                      # reopened: no tab until it is finished again
        state[0] = 'done'
        self.file(listing, data=b'{"format": "other"}')
        pictures, problems = screenshots()
        self.assertEqual((pictures, len(problems)), (None, 1))

    def test_a_broken_creature_is_reported_and_hides_nothing(self):
        self.file('Creatures/Demons/Broken/Project/production.json')
        good = portal.production

        def production(cdir):
            if cdir.name == 'Broken':
                raise ValueError('no record')
            return good(cdir)
        with patch.object(portal, 'production', production):
            found = portal.index()
        self.assertEqual([e['name'] for e in found['entries']], ['Test'])
        self.assertIn('Creatures/Demons/Broken: ValueError: no record', found['problems'])

    def test_the_command_writes_the_file_the_program_reads(self):
        def run(*args):
            with patch.object(portal, 'INDEX', self.root / 'cache/catalog.json'), self.assertRaises(SystemExit) as end:
                portal.main(list(args))
            return end.exception.code, json.loads((self.root / 'cache/catalog.json').read_text(encoding='utf8'))
        code, written = run('--index')
        self.assertEqual((code, written['format'], [e['name'] for e in written['entries']]), (0, 'uz.catalog/1', ['Test']))
        self.assertIsNone(written['entries'][0]['models'][0]['glb'])
        code, written = run('--build', NAME)   # the list names the preview that was just built
        self.assertEqual((code, written['entries'][0]['models'][0]['stale']), (0, False))
        self.assertIsNotNone(written['entries'][0]['models'][0]['glb'])
        self.assertEqual([f.name for f in (self.root / 'cache').glob('*.tmp')], [])


if __name__ == '__main__':
    unittest.main()
