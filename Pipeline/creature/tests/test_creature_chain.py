"""The shared chain of a creature: the data files reach UzPainter as they should. No UzPainter, Blender or UzPainter runs here."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
SCRATCH = ROOT / '_tmp'


def load(name):
    spec = importlib.util.spec_from_file_location('creature_' + name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class Scratch(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=SCRATCH); self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def write(self, name, value):
        path = self.dir / name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def python(self, script, *arguments):
        return subprocess.run([sys.executable, str(HERE / script), *map(str, arguments)], capture_output=True, text=True, encoding='utf-8', errors='replace')


class Paint(Scratch):
    def setUp(self):
        super().setUp()
        self.paint = load('uz_paint'); self.sent = []
        self.paint.send = lambda code, name, work, L: self.sent.append((name, code))
        self.stage = self.dir / 'Creature/Project/00-Body/Stages'
        for f in ('export/X_Low.fbx', *(f'maps/X_Body_{k}.png' for k in ('Normal', 'AO', 'WorldNormal', 'Position', 'Curvature', 'Thickness', 'ID'))):
            p = self.stage / '04-bake/a1' / f; p.parent.mkdir(parents=True, exist_ok=True); p.touch()
        legend = self.write('legend.json', {'layers': [{'colour': 'skin', 'material': 'Skin', 'rgb': [10, 200, 30]}]})
        self.lane = {'name': 'Demon Tester', 'attempt': str(self.stage / '05-paint/a1'), 'bake': str(self.stage / '04-bake/a1'), 'legend': str(legend), 'extent_m': 2.5}
        self.write('work/lane.json', self.lane)
        self.write('work/stack.json', {'tolerance': .1, 'glow': [{'name': 'Glow', 'mask': 'M_g.png'}], 'regions': [{'name': 'Skin', 'id': 'skin', 'layers': []}]})

    def step(self, *names):
        self.sent.clear(); self.paint.step(self.dir / 'work', names[0], list(names[1:])); return self.sent

    def test_the_creature_and_its_swatches_come_from_the_attempt(self):
        L = self.paint.lane(self.dir / 'work')
        self.assertEqual(L['creature'], self.dir / 'Creature')
        self.assertEqual(L['swatches'], self.dir / 'Creature/Concept/Swatches')
        self.assertEqual((L['set'], L['piece']), ('Body', '00-Body'))

    def test_an_ordered_variant_is_painted_in_the_preview_folder_with_its_own_mesh(self):
        folder = self.dir / 'Creature/Temp/painter-preview/Black'
        self.write('work/lane.json', {**self.lane, 'attempt': str(folder), 'fbx': str(folder / 'Low.fbx')})
        self.assertEqual(self.paint.lane(self.dir / 'work')['creature'], self.dir / 'Creature')
        self.assertIn((folder / 'Low.fbx').as_posix(), self.step('create')[0][1])
        self.assertIn((folder / 'Demon Tester.uzp').as_posix(), self.step('maps')[0][1])
        self.write('work/lane.json', {**self.lane, 'attempt': str(self.dir / 'Creature/Temp/Black')})   # not the folder of an order
        with self.assertRaises(SystemExit):
            self.paint.lane(self.dir / 'work')

    def test_only_an_ordered_variant_loads_its_maps_without_an_open_attempt(self):
        import sys, types
        from unittest import mock
        seen = []
        tool = types.SimpleNamespace(execute=lambda code, token: seen.append(token) or {}, owner_preview_paint=lambda path: 'painter-preview' in str(path),
                                     runner_paint_lanes=lambda creature: {'lanes': {'00-Body': {'token': 'open'}}}, route_guard=lambda name: 'guarded')
        send = load('uz_paint').send; work = self.dir / 'work'
        with mock.patch.dict(sys.modules, {'painter_mcp_client': tool}), mock.patch('builtins.print'):
            for attempt in ('Project/00-Body/Stages/05-paint/a1', 'Temp/painter-preview/Black'):
                for name in ('create', 'maps', 'save'):
                    send('', name, work, {'creature': self.dir, 'piece': '00-Body', 'set': 'Body', 'attempt': attempt})
        self.assertEqual(seen, [None, 'open', 'guarded', None, None, 'guarded'])       # the guard itself lets an ordered folder pass

    def test_the_card_comes_before_the_place_and_both_go_back_at_the_end_of_the_run(self):
        import contextlib, types
        uz_paint = load('uz_paint')
        seen = []

        @contextlib.contextmanager
        def turn(name, work):
            seen.append('place')
            try:
                yield
            finally:
                seen.append('place back')
        card = types.SimpleNamespace(take=lambda: seen.append('card'), give=lambda: seen.append('card back'))
        with mock.patch.dict(sys.modules, {'gpu_turn': card}), mock.patch.object(uz_paint, 'turn', turn):
            with self.assertRaises(ValueError), uz_paint.card_and_place('export', 'bake'):
                seen.append('run'); raise ValueError
        self.assertEqual(seen, ['card', 'place', 'run', 'place back', 'card back'])

    def test_an_attempt_outside_a_project_is_refused(self):
        self.write('work/lane.json', {**self.lane, 'attempt': str(self.dir / 'loose')})
        with self.assertRaises(SystemExit):
            self.paint.lane(self.dir / 'work')

    def test_every_step_is_valid_python_with_nothing_left_to_fill(self):
        for names in (['create'], ['maps'], ['poll'], ['id-export'], ['channels'], ['fallback'], ['region', 'Skin'], ['glow'], ['save'], ['export'], ['progress'], ['id-map']):
            with self.subTest(names[0]):
                (_, code), = self.step(*names)
                compile(self.paint.IDLE + code, names[0], 'exec')
                self.assertNotRegex(code, r'%\(\w+\)')

    def test_a_fill_of_iron_sets_the_metallic_channel(self):
        layer = {'type': 'fill', 'label': 'Iron', 'channels': ['Roughness', 'Metallic'], 'rough': .4, 'metal': .9}
        self.write('work/stack.json', {'tolerance': .1, 'glow': [], 'regions': [{'name': 'Skin', 'id': 'skin', 'layers': [layer]}]})
        (_, code), = self.step('region', 'Skin')
        self.assertIn('"metal": 0.9', code)
        self.assertIn('node.set_source(CT["Metallic"], grey(L["metal"]))', code)

    def test_a_region_carries_its_id_colour_and_size(self):
        (name, code), = self.step('region', 'Skin')
        self.assertEqual(name, 'region-Skin')
        self.assertIn('"id_rgb": [10, 200, 30]', code); self.assertIn('EXTENT_CM = 2.5 * 100', code); self.assertIn('"tester").identifier()', code)

    def test_the_export_goes_to_the_attempt(self):
        (_, code), = self.step('export')
        self.assertIn((self.stage / '05-paint/a1/maps').as_posix(), code); self.assertIn('"name": "tester"', code)

    def test_only_the_heavy_steps_take_a_place_and_give_it_back(self):
        with mock.patch.object(self.paint, 'LOCKS', self.dir):
            with self.paint.turn('region:Skin', 'x'):
                self.assertEqual(list(self.dir.glob('uzpainter-*.lock')), [])
            with self.assertRaises(KeyError), self.paint.turn('progress', 'x'):
                self.assertTrue(self.held(1)); raise KeyError                       # the place goes back after a failure too
            self.assertFalse(self.held(1))

    def held(self, place):
        import gpu_turn
        got = gpu_turn.grab(self.dir / f'uzpainter-{place}.lock')
        if got:
            got.close()
        return not got

    def test_a_second_export_runs_beside_the_first_only_when_the_memory_holds_it(self):
        with mock.patch.object(self.paint, 'LOCKS', self.dir), self.paint.turn('export', 'first'):
            with mock.patch.object(self.paint, 'memory', lambda: (42, 35.1)), self.paint.turn('export', 'second'):
                self.assertTrue(self.held(1) and self.held(2)); self.assertFalse(self.held(3))
            with mock.patch.object(self.paint, 'memory', lambda: (10, 34)), self.assertRaises(SystemExit), self.paint.turn('export', 'second', wait=-1):
                pass
        self.assertFalse(self.held(1))
        with mock.patch.object(self.paint, 'memory', lambda: (20, 5)):        # the first one has only begun: it still grows to its peak
            self.assertFalse(self.paint.fits(1))
        with mock.patch.object(self.paint, 'memory', lambda: (30, 5)):
            self.assertTrue(self.paint.fits(1)); self.assertFalse(self.paint.fits(2))

    def test_a_repaired_id_replaces_the_baked_one(self):
        baked = self.step('maps')[0][1]
        new = self.dir / 'ID-repaired.png'; self.write('work/lane.json', {**self.lane, 'id_map': str(new)})
        with self.assertRaises(SystemExit):
            self.step('maps')
        new.touch()
        for cmd in ('maps', 'id-map'):
            (_, code), = self.step(cmd)
            self.assertIn(new.as_posix(), code); self.assertNotIn('_ID.png', code)
        self.assertIn('_ID.png', baked)

    def test_a_call_that_paints_ends_with_a_look_unless_it_exports(self):
        for steps, last in ((['region:A', 'region:B', 'save'], 'progress'), (['region:A', 'export'], 'export'), (['region:A', 'progress', 'save'], 'save'), (['create', 'maps'], 'maps')):
            with self.subTest(steps):
                self.assertEqual(self.paint.with_progress(steps)[-1], last)
                self.assertLessEqual(self.paint.with_progress(steps).count('progress'), 1)

    def test_progress_shows_the_painted_regions_and_the_rest_in_grey(self):
        legend = self.write('legend.json', {'layers': [{'colour': 'skin', 'rgb': [10, 200, 30]}, {'colour': 'horn', 'rgb': [200, 20, 20]}]})
        self.write('work/lane.json', {**self.lane, 'legend': str(legend)})
        self.write('work/stack.json', {'tolerance': .1, 'glow': [], 'regions': [{'name': 'Skin', 'id': 'skin', 'layers': []}, {'name': 'Horn', 'id': 'horn', 'layers': []}]})
        self.write('work/reply-progress.json', {'result': {'files': [], 'roots': ['Skin', 'Seam fallback']}})
        ids = np.zeros((8, 8, 3), np.uint8); ids[:, :4] = (30, 200, 10); ids[:, 4:7] = (20, 20, 200)      # BGR; the last column is outside the islands
        cv2.imwrite(str(self.stage / '04-bake/a1/maps/X_Body_ID.png'), ids)
        self.paint.LOOK = 4
        for _ in range(3):
            raw = self.dir / 'work/progress/raw'; raw.mkdir(parents=True)
            cv2.imwrite(str(raw / 'Body_BaseColor.png'), np.full((8, 8, 3), 60, np.uint8)); cv2.imwrite(str(raw / 'Body_Normal.png'), np.zeros((8, 8, 3), np.uint8))
            self.assertEqual(self.paint.publish(self.dir / 'work'), '1 of 2 materials')
        self.assertEqual(sorted(d.name for d in (self.dir / 'work/progress').iterdir()), ['002', '003'])
        new = self.dir / 'work/progress/003'
        self.assertEqual(sorted(f.name for f in new.iterdir()), ['Body_BaseColor.png', 'Body_Normal.png', 'progress.json'])
        self.assertEqual(cv2.imread(str(new / 'Body_Normal.png')).shape, (4, 4, 3))
        self.assertEqual(cv2.imread(str(new / 'Body_BaseColor.png'))[0, :, 0].tolist(), [60, 60, self.paint.UNPAINTED, self.paint.UNPAINTED])
        maps = self.dir / 'attempt-maps'; maps.mkdir()                                                    # an export: the whole paint, and its folder stays
        cv2.imwrite(str(maps / 'Body_BaseColor.png'), np.full((8, 8, 3), 90, np.uint8)); cv2.imwrite(str(maps / 'Body_ORM.png'), np.zeros((8, 8, 3), np.uint8))
        self.assertEqual(self.paint.publish(self.dir / 'work', maps), '2 of 2 materials')
        new = self.dir / 'work/progress/004'
        self.assertEqual(cv2.imread(str(new / 'Body_BaseColor.png'))[0, :, 0].tolist(), [90] * 4)
        self.assertEqual((json.loads((new / 'progress.json').read_text())['done'], len(list(maps.iterdir()))), (['Skin', 'Horn'], 2))

    def test_an_export_reaches_the_list(self):
        """The list once stood at the first part of the paint for hours although the whole paint had been exported."""
        self.write('work/lane.json', self.lane); (self.dir / 'work/work').mkdir(parents=True, exist_ok=True)
        done = SimpleNamespace(returncode=0, stdout='ok', stderr='')
        with mock.patch.object(self.paint.subprocess, 'run', return_value=done), mock.patch.object(self.paint, 'turn', lambda *a: contextlib.nullcontext()), mock.patch.object(self.paint, 'publish', return_value='all') as publish, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.paint.run(self.dir / 'work', ['save', 'export']), 0)
        self.assertEqual([(len(c.args), c.args[-1].name) for c in publish.call_args_list], [(2, 'maps')])


class Uv(Scratch):
    def test_rules_become_the_parts_file(self):
        """The exe is replaced by one that fails, so only the input is made."""
        co = np.array([[1, 0, 0], [2, 0, 0], [1, 1, 0], [-1, 0, 0], [-2, 0, 0], [-1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1]], float)
        np.savez(self.dir / 'low.npz', co=co, tri=np.arange(9).reshape(3, 3), part=np.arange(3), names=np.array(['claw_L', 'claw_R', 'belly']), mat=np.zeros(3, int))
        rules = self.write('uv.json', {'gap_px': 32, 'rules': [{'part': 'claw*', 'density': 1.4, 'seen_from': [1, -.3, .5], 'outward': True}, {'part': 'belly', 'up': [0, -1, 0]}, {'part': '*', 'density': .6}]})
        script = (HERE / 'uz_uv.py').read_text(encoding='utf-8').replace("EXE = Path(__file__).resolve().parents[2] / 'Tools/uzpainter/zig-out/bin/UzPainter.exe'", 'EXE = Path(sys.executable)')
        (self.dir / 'uz_uv.py').write_text(script, encoding='utf-8')
        subprocess.run([sys.executable, str(self.dir / 'uz_uv.py'), str(self.dir / 'low.npz'), str(self.dir / 'out'), str(self.dir / 'packed.npz'), str(rules)], capture_output=True)
        made = json.loads((self.dir / 'out/in/parts.json').read_text(encoding='utf-8')); left, right, belly = made['parts']
        self.assertEqual((made['schema'], made['gap_px'], made['face_part']), ('uzpainter/uv-parts/1', 32, [0, 1, 2]))
        self.assertEqual((left['density'], right['density'], belly['density']), (1.4, 1.4, .6))
        self.assertEqual((left['seen_from'], right['seen_from']), ([1, .5, .3], [-1, .5, .3]))        # y up, the right one mirrored
        self.assertEqual((belly['up'], belly['seen_from']), ([0, 0, 1], [0, 1, 0]))
        self.assertNotIn('rules', made); self.assertNotIn('cuts', left)

    def test_a_rule_that_matches_nothing_is_an_error(self):
        np.savez(self.dir / 'low.npz', co=np.eye(3), tri=np.array([[0, 1, 2]]), part=np.zeros(1, int), names=np.array(['body']), mat=np.zeros(1, int))
        r = self.python('uz_uv.py', self.dir / 'low.npz', self.dir / 'out', self.dir / 'p.npz', self.write('uv.json', {'rules': [{'part': 'claw*', 'density': 2}]}))
        self.assertNotEqual(r.returncode, 0); self.assertIn('match no part', r.stderr)


class Compose(Scratch):
    """Two parts side by side, Skin (left) and Plate (right), 64 px, two passes."""
    SKIN, PLATE, RIM = (200, 40, 40), (40, 200, 40), (40, 40, 200)

    def passes(self, first, second):
        for i, image in enumerate((first, second)):
            for kind, value in (('ID', image[..., ::-1]), ('AO', np.full((64, 64), 1000 * (i + 1), np.uint16)), ('Normal', np.full((64, 64, 3), 100 * (i + 1), np.uint16))):
                p = self.dir / f'uz/{i}-{kind}/X_{kind}.png'; p.parent.mkdir(parents=True, exist_ok=True); cv2.imwrite(str(p), value)
        quad = lambda x: [[[x, .1], [x + .35, .1], [x + .35, .9]], [[x, .1], [x + .35, .9], [x, .9]]]
        np.savez(self.dir / 'packed.npz', uv=np.array(quad(.1) + quad(.55)), part=np.array([0, 0, 1, 1]), names=np.array(['skin', 'plate']), mat=np.array([0, 1]))
        self.write('legend.json', {'layers': [{'colour': m.lower(), 'material': m, 'rgb': c} for m, c in (('Skin', self.SKIN), ('Plate', self.PLATE), ('Rim', self.RIM))]})

    def compose(self, **config):
        r = self.python('uz_compose.py', self.dir / 'uz', 'X', self.dir / 'packed.npz', self.dir / 'legend.json', self.dir / 'maps', 'Body', self.write('bake.json', config))
        if r.returncode:
            return r
        return json.loads((self.dir / 'maps/compose.json').read_text()), cv2.imread(str(self.dir / 'maps/X_Body_ID.png'))[..., ::-1]

    def sheet(self):
        image = np.zeros((64, 64, 3), np.uint8); image[:, :32], image[:, 32:] = self.SKIN, self.PLATE
        return image

    def test_a_longer_ray_counts_only_with_the_material_of_the_face_or_its_kin(self):
        first, second = self.sheet(), self.sheet(); first[20:40, 10:20] = 0; second[20:40, 10:20] = self.RIM
        self.passes(first, second)
        report, image = self.compose(); self.assertEqual(report['texels_by_pass'][1], 0); self.assertLess(report['hit_fraction'], 1)
        report, image = self.compose(kin={'Skin': ['Skin', 'Rim']}); self.assertEqual(report['texels_by_pass'][1], 200); self.assertEqual(report['hit_fraction'], 1)
        self.assertEqual(tuple(image[30, 15]), self.RIM)

    def test_a_loose_sheet_in_front_is_a_miss(self):
        first, second = self.sheet(), self.sheet(); first[20:40, 10:20] = self.PLATE
        self.passes(first, second)
        self.assertEqual(tuple(self.compose()[1][30, 15]), self.PLATE)
        report, image = self.compose(loose='Plate')
        self.assertEqual(tuple(image[30, 15]), self.SKIN); self.assertEqual(report['loose_sheet_in_front_of_another_piece_texels'], 200)

    def test_own_first_takes_the_later_pass_only_where_that_one_shows_the_material_of_the_face(self):
        first, second = self.sheet(), self.sheet(); first[20:40, 10:20] = self.PLATE; first[20:40, 40:50] = second[20:40, 40:50] = self.RIM
        self.passes(first, second)
        self.assertEqual(tuple(self.compose()[1][30, 15]), self.PLATE)
        report, image = self.compose(own_first=True)
        self.assertEqual(tuple(image[30, 15]), self.SKIN); self.assertEqual(tuple(image[30, 45]), self.RIM); self.assertEqual(report['texels_by_pass'][1], 200); self.assertEqual(report['hit_fraction'], 1)

    def test_a_material_the_legend_does_not_have_is_an_error(self):
        self.passes(self.sheet(), self.sheet())
        for config in ({'kin': {'Bone': ['Bone']}}, {'loose': 'Bone'}):
            with self.subTest(config):
                self.assertIn('legend does not have', self.compose(**config).stderr)


class Low(unittest.TestCase):
    def test_an_open_sheet_keeps_its_border(self):
        """A flat grid of two parts goes to few triangles: the outline, the seam and the area stay."""
        code = '''
import sys; sys.path.insert(0, "Pipeline/creature"); import numpy as np, simplify
n = 13; g = np.arange(n * n).reshape(n, n); y, x = np.divmod(np.arange(n * n), n); co = np.c_[x, y, np.zeros(n * n)] / (n - 1.) * .1
a, b, c, d = (q.ravel() for q in (g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1])); tri = np.r_[np.c_[a, b, c], np.c_[a, c, d]]; part = (co[tri].mean(1)[:, 0] > .05).astype(np.int64)
c2, t2, p2, left = simplify.run(co, tri, part, np.ones(len(co)), 24, .2, 3.); area = [np.linalg.norm(np.cross(c2[t2[p2 == i][:, 1]] - c2[t2[p2 == i][:, 0]], c2[t2[p2 == i][:, 2]] - c2[t2[p2 == i][:, 0]]), axis=1).sum() / 2 for i in (0, 1)]
used = c2[np.unique(t2)]; print(len(t2), *np.round(area, 9), *np.round(np.r_[used.min(0)[:2], used.max(0)[:2]], 9))
'''
        r = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT / 'Tools/uv-relax-lib'), PYTHONDONTWRITEBYTECODE='1'), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        faces, left, right, x0, y0, x1, y1 = map(float, r.stdout.split())
        self.assertLessEqual(faces, 60); self.assertAlmostEqual(left, .005, 6); self.assertAlmostEqual(right, .005, 6)
        self.assertEqual((round(x0, 6), round(y0, 6), round(x1, 6), round(y1, 6)), (0, 0, .1, .1))


if __name__ == '__main__':
    unittest.main()
