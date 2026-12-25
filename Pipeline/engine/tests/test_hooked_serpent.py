"""The hooked serpent (Pipeline/rig/hooked_serpent_skeleton.py) in the engine tools: ROM pose set, payload export of a small rig,
ragdoll bodies, Control Rig plan, the montages of the ground and the LODs of a mesh whose sheets touch. What Unreal makes of them is only proven in the editor."""
import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'Pipeline/engine'), str(ROOT / 'Pipeline/engine/tests'), str(ROOT)]
import ragdoll_bodies as rb  # noqa: E402
from Pipeline.engine import engine_check  # noqa: E402
from Pipeline.engine.rom_contract import POSE_SETS, mapped, matrix, quaternion, rom_eye, targets  # noqa: E402
from Pipeline.rig.hooked_serpent_rig_stage import poses  # noqa: E402

BODY = 0.12                                          # metres, length of a body bone
SIDES = (('l', 1), ('r', -1))


def body(count=20, hub=10):
    """(bones, measurement) of a straight body 0.25 m above the ground, a hook a side on every body bone but the last two."""
    y, name = (lambda k: (k - hub) * BODY), 'body_{:02d}'.format
    bones = {'root': ([0, 0, 0], [0, .1, 0], None)}
    for k in [hub, *range(hub - 1, 0, -1), *range(hub + 1, count + 1)]:
        front = k < hub
        bones[name(k)] = ([0, y(k + front), .25], [0, y(k + (not front)), .25], 'root' if k == hub else name(k + 1 if front else k - 1))
    bones['head'] = ([0, y(1), .25], [0, y(1) - .5, .3], name(1))
    bones['tail'] = ([0, y(count + 1), .25], [0, y(count + 1) + .3, .2], name(count))
    for s, x in SIDES:
        bones[f'mandible_01_{s}'] = ([.15 * x, y(1) - .15, .2], [.2 * x, y(1) - .35, .12], 'head')
        bones[f'mandible_02_{s}'] = ([.2 * x, y(1) - .35, .12], [.13 * x, y(1) - .5, .02], f'mandible_01_{s}')
        for k in range(1, count - 1):
            bones[f'hook_{k:02d}_{s}'] = ([.17 * x, y(k) + BODY / 2, .16], [.24 * x, y(k) + BODY / 2, 0], name(k))
    bones['flap_01'], bones['flap_02'] = ([0, y(1) - .1, .2], [0, y(1) - .2, .15], 'head'), ([0, y(1) - .2, .15], [0, y(1) - .3, .1], 'flap_01')
    bones = {n: {'head': [float(v) for v in h], 'tail': [float(v) for v in t], 'parent': p} for n, (h, t, p) in bones.items()}
    room = {n: 12.0 for n in bones if n in ('head', 'tail') or (n.startswith('body_') and n != name(hub))}
    return bones, {'bend_limit_deg': {**room, name(15): 5.5}, 'hook_swing_limit_deg': {n: 20.0 for n in bones if n.startswith('hook_')}}


def skin(bones):
    """Points round every bone: (V, the strongest bone of each)."""
    radius, V, owner = {'body': .16, 'head': .13, 'tail': .05, 'hook': .025, 'mandible': .03, 'flap': .02}, [], []
    a = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    for i, (n, b) in enumerate(bones.items()):
        if n == 'root':
            continue
        h, d, r = np.array(b['head']), np.subtract(b['tail'], b['head']), radius[n.split('_')[0]]
        u = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < .9 * np.linalg.norm(d) else np.cross(d, [1.0, 0, 0]); u /= np.linalg.norm(u)
        v = np.cross(d / np.linalg.norm(d), u)
        for t in (.2, .5, .8):
            V.append(h + t * d + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * v)); owner += [i] * len(a)
    V = np.vstack(V); V[:, 2] = np.maximum(V[:, 2], 0.0)
    return V, np.array(owner)


def in_editor(name, unreal):
    """A tool of the editor loaded with a stand-in for its unreal module."""
    spec = importlib.util.spec_from_file_location(name + '_under_test', ROOT / f'Pipeline/engine/{name}.py')
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, unreal=unreal):
        spec.loader.exec_module(module)
    return module


class Rom(unittest.TestCase):
    def test_the_set_is_the_one_of_the_rig_stage(self):
        self.assertEqual(tuple(poses(*body())), POSE_SETS['hooked_serpent'])
        eye = rom_eye('hooked_serpent', [270, 357, 114])
        self.assertTrue(all(a > 0 for a in eye))                    # from the front, its left and above

    def test_every_set_is_offered_and_gets_the_distance_of_a_deep_body(self):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), self.assertRaises(SystemExit):
            engine_check.main(['--help'])
        offered = set(re.search(r'--rom-pose-set \{([^}]*)\}', re.sub(r'\s+', ' ', text.getvalue())).group(1).replace(' ', '').split(','))
        self.assertEqual(offered, set(POSE_SETS))
        editor = (ROOT / 'Pipeline/engine/engine_check_editor.py').read_text(encoding='utf8')
        deep = re.search(r"get\('pose_set'\) in \(('quadruped'[^)]*)\)", editor).group(1)
        self.assertEqual(set(re.findall(r"'(\w+)'", deep)), set(POSE_SETS) - {'humanoid'})


MAKE_RIG = '''import bpy, json, sys
from pathlib import Path
out = Path(sys.argv[sys.argv.index('--') + 1])
data = json.loads((out / 'rig-report.json').read_text())
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
arm = bpy.data.objects.new('Rig', bpy.data.armatures.new('Rig')); bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
for n, b in data['bones'].items():
    e = arm.data.edit_bones.new(n); e.head, e.tail = b['head'], b['tail']
for n, b in data['bones'].items():
    if b['parent']: arm.data.edit_bones[n].parent = arm.data.edit_bones[b['parent']]
bpy.ops.object.mode_set(mode='OBJECT')
me = bpy.data.meshes.new('Low'); me.from_pydata(data['V'], [], []); low = bpy.data.objects.new('Low', me); bpy.context.scene.collection.objects.link(low)
for i, n in enumerate(data['owner']): (low.vertex_groups.get(n) or low.vertex_groups.new(name=n)).add([i], 1.0, 'REPLACE')
low.modifiers.new('Armature', 'ARMATURE').object = arm
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'rig.blend'))'''


@unittest.skipUnless(engine_check.BLENDER.is_file(), 'Blender is not installed')
class RomExport(unittest.TestCase):
    def test_the_payload_holds_the_nine_poses_and_needs_the_report_of_this_rig(self):
        bones, limits = body()
        V, owner = skin(bones)
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as temp:
            out = Path(temp)
            report = {'bones': bones, 'measurement': limits, 'V': V.tolist(), 'owner': [list(bones)[i] for i in owner]}
            (out / 'rig-report.json').write_text(json.dumps(report))
            (out / 'make.py').write_text(MAKE_RIG)
            blender = lambda script, *a: subprocess.run([str(engine_check.BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, a)],
                                                        capture_output=True, text=True, encoding='utf8', errors='replace')
            made = blender(out / 'make.py', out)
            self.assertEqual(made.returncode, 0, made.stdout[-1500:] + made.stderr[-1500:])
            export = lambda name: blender(ROOT / 'Pipeline/engine/export_rom_blender.py', '--rig', out / 'rig.blend', '--out', out / name, '--pose-set', 'hooked_serpent')
            done = export('rom.json')
            self.assertEqual(done.returncode, 0, done.stdout[-1500:] + done.stderr[-1500:])
            payload = json.loads((out / 'rom.json').read_text())
            self.assertEqual(payload['pose_source'], 'Pipeline/rig/hooked_serpent_rig_stage.py:poses')
            imported = {}
            for n, b in payload['bones'].items():
                m = mapped(b['rest_world_m'])
                imported[n] = {'parent': b['parent'], 'translation_cm': [m[i][3] for i in range(3)], 'rotation_xyzw': quaternion(m), 'scale': [1, 1, 1]}
            self.assertEqual({p: t['frame'] for p, t in targets(payload, imported).items()},
                             dict(zip(POSE_SETS['hooked_serpent'], range(15, 256, 30))))
            lift = [payload['poses'][p]['world_m']['head'][2][3] for p in ('rest', 'raised')]
            self.assertGreater(lift[1], lift[0] + .2)
            bones['head']['head'][2] += .01                         # the report of another rig
            (out / 'rig-report.json').write_text(json.dumps(report))
            refused = export('other.json')
            self.assertIn('describes another skeleton', refused.stdout + refused.stderr)


class Ragdoll(unittest.TestCase):
    def setUp(self):
        self.bones, self.limits = body()
        self.V, self.owner = skin(self.bones)

    def fit(self, bend=()):
        return rb.fit(self.bones, self.V, self.owner, list(self.bones), bend)

    def test_the_hooks_are_capsules_of_their_body_bone_and_carry_it(self):
        out = self.fit()
        B, sole = out['bodies'], out['sole_z']
        self.assertEqual(set(B), {n for n in self.bones if n.startswith(('body_', 'mandible_')) or n in ('head', 'tail')})
        self.assertEqual([len(B[f'body_{k:02d}'].get('more', ())) for k in (1, 10, 18, 19)], [2, 2, 2, 0])
        self.assertEqual(len(B['head']['more']), 2)                 # a wide flat skull
        low = lambda c: min(c['head'][2], c['tail'][2]) - c['radius'] - sole
        hook = B['body_05']['more'][0]
        self.assertAlmostEqual(low(hook), rb.SOLE_GAP, delta=1e-4)  # it reaches the ground and keeps its thickness
        self.assertGreater(hook['radius'], .02)
        self.assertGreater(low(B['body_05']), .05)                  # without the hooks the body would lie this deep in the floor

    def test_the_joints_bend_as_far_as_the_rig_measured(self):
        B = self.fit(self.limits['bend_limit_deg'])['bodies']
        self.assertEqual((B['body_15']['limits'], B['head']['limits']), ((18, 5.5, 6), (18, 12.0, 6)))
        self.assertEqual((B['mandible_02_l']['class'], B['mandible_02_l']['limits'], B['mandible_02_l']['parent']), ('mandible', (9, 13, 5), 'mandible_01_l'))
        self.assertIsNone(B['body_10']['parent'])
        self.assertEqual(self.fit()['bodies']['body_15']['limits'], rb.LIMITS['ring'])

    def test_what_overlaps_is_near_and_does_not_collide(self):
        out = self.fit()
        B, off = out['bodies'], {frozenset(p) for p in out['disable_collision']}
        shapes = lambda n: (B[n], *B[n].get('more', ()))
        ends = lambda c: (np.array(c['head']), np.array(c['tail']))
        up = lambda n: [n, *(up(B[n]['parent']) if B[n]['parent'] else [])]
        for i, x in enumerate(B):
            for y in list(B)[i + 1:]:
                if B[x]['parent'] == y or B[y]['parent'] == x or frozenset((x, y)) in off:
                    continue
                for X in shapes(x):
                    for Y in shapes(y):
                        self.assertGreater(rb.segments_distance(*ends(X), *ends(Y)) + 2e-4, X['radius'] + Y['radius'], (x, y))
        for x, y in map(tuple, off):
            a, b = up(x), up(y)
            self.assertLessEqual(min(a.index(n) + b.index(n) for n in a if n in b), rb.RING_REACH)

    def test_the_report_beside_the_rig_gives_the_limits(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as temp:
            out, n = Path(temp), len(self.V)
            np.savez(out / 'rig.npz', V=self.V, rows=np.arange(n), cols=self.owner, vals=np.ones(n), groups=np.array(list(self.bones)))
            (out / 'bones.json').write_text(json.dumps(self.bones))
            for report, limits in ((None, [24, 24, 12]), ({'measurement': self.limits}, [18, 5.5, 6])):
                if report:
                    (out / 'rig-report.json').write_text(json.dumps(report))
                with contextlib.redirect_stdout(io.StringIO()):
                    rb.main(['--dump', str(out), '--out', str(out / 'bodies.json')])
                self.assertEqual(json.loads((out / 'bodies.json').read_text())['bodies']['body_15']['limits'], limits)


class ControlRig(unittest.TestCase):
    def setUp(self):
        self.parent = {n: b['parent'] or 'None' for n, b in body()[0].items()}

    def test_every_bone_has_a_control_and_a_hook_rides_on_its_body_bone(self):
        rig = in_editor('ue_creature_control_rig', mock.MagicMock())
        plan = rig.HOOKED_SERPENT(self.parent)
        links = {m: c for m, _, c in plan}
        self.assertEqual(len(links), len(plan))
        reached = {b for c in links.values() for k, b in c.items() if k != 'Parent Control'}
        inside = {f'body_{k:02d}' for k in (*range(2, 9), *range(12, 21))}       # between the ends of the two chains
        self.assertEqual(reached | inside, set(self.parent))
        self.assertEqual((links['Front']['Start Bone'], links['Front']['End Bone'], links['Rear']['Start Bone']), ('body_09', 'body_01', 'body_11'))
        self.assertEqual([links[m]['Parent Control'] for m in ('Hook_l_03', 'Hook_r_10', 'Hook_l_15', 'MandibleTip_r')],
                         ['Front/body_03_ctrl', 'Hub/body_10_ctrl', 'Rear/tail_05_rig_fk_ctrl', 'Mandible_r/mandible_01_r_ctrl'])
        self.assertNotIn('Jaw', links)
        self.assertEqual([c['Parent Control'] for m, _, c in rig.SERPENT if m.startswith('Hooks_')], ['Rear/tail_12_rig_fk_ctrl'] * 4)   # the serpent stays

    def test_build_reads_the_skeleton_for_a_plan_that_is_a_function(self):
        unreal = mock.MagicMock()
        unreal.RigElementKey = lambda name, type: types.SimpleNamespace(name=name, type=type)
        bone = unreal.RigElementType.BONE
        asset = unreal.load_asset.return_value
        asset.get_hierarchy.return_value.get_all_keys.return_value = [types.SimpleNamespace(name=n, type=bone) for n in [*self.parent, 'Front/helper']]
        asset.get_hierarchy.return_value.get_first_parent.side_effect = lambda k: types.SimpleNamespace(name=self.parent.get(k.name, 'None'))
        asset.get_modular_rig_controller.return_value.get_all_modules.return_value = []
        asset.get_modular_rig_controller.return_value.connect_connector_to_element.return_value = True
        rig = in_editor('ue_creature_control_rig', unreal)
        with mock.patch.object(rig, 'moved', return_value={}):
            done = rig.build('X', rig.HOOKED_SERPENT)
        self.assertEqual((done['failed'], done['connected']), ({}, sum(len(c) for _, _, c in rig.HOOKED_SERPENT(self.parent))))


class Ground(unittest.TestCase):
    def test_nothing_is_blended_under_the_ground(self):
        unreal = mock.MagicMock()
        unreal.Paths.convert_relative_path_to_full.return_value = str(ROOT / 'Unreal')
        abp = in_editor('ue_animbp', unreal)
        self.assertTrue(all(c.startswith(abp.ACTIONS) for c in ('burrow', 'spawn_emerge', 'attack_lash')))
        under, idle = {'through_the_ground': True}, ['idle', 0]
        self.assertEqual([abp._at_the_ground(r) for r in ({'solve': under, 'joins': {'end': idle}}, {'solve': under, 'joins': {'start': idle}},
                                                          {'solve': {}, 'joins': None}, {})],         # comes out, goes in, the worm's spawn_emerge, no manifest
                         [(0.0, False), (abp.MONTAGE_IN_S, True), (abp.MONTAGE_IN_S, False), (abp.MONTAGE_IN_S, False)])
        montage = unreal.load_asset.return_value
        for hold in (False, True):
            montage.reset_mock()
            abp._montage('AM_X', '/Game/X/Animations', None, None, 0.0, hold)
            self.assertEqual(mock.call('enable_auto_blend_out', False) in montage.set_editor_property.call_args_list, hold)
            self.assertEqual([c.args[1] for c in montage.get_editor_property.return_value.set_editor_property.call_args_list if c.args[0] == 'blend_time'],
                             [0.0, abp.MONTAGE_OUT_S])


TOUCHING = '''import bpy, sys
sys.path[:0] = [r'%s', r'%s']
import engine_export_stage as stage
def tetra(k, n): return [tuple(k + i for i in f) for f in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2))]
one = [(0, 0, 0), (1, 0, 0), (.5, 1, 0), (.5, .4, 1)]; two = [(0, 0, 0), (1, 0, 0), (.5, -1, 0), (.5, -.4, -1)]
def crowded(me):
    n = {}
    for p in me.polygons:
        for e in p.edge_keys:
            k = tuple(sorted(tuple(me.vertices[i].co) for i in e)); n[k] = n.get(k, 0) + 1
    return sum(v > 2 for v in n.values())
for name, points, faces in (('touching', one + two, tetra(0, 4) + tetra(4, 4)), ('apart', one + [(x + 3, y, z) for x, y, z in two], tetra(0, 4) + tetra(4, 4))):
    me = bpy.data.meshes.new(name); me.from_pydata(points, [], faces)
    before, moved = crowded(me), stage.part_coincident(me)
    far = max((v.co - __import__('mathutils').Vector(p)).length for v, p in zip(me.vertices, points))
    print('RESULT', name, before, moved, crowded(me), round(far * 1000, 3))'''


class Lods(unittest.TestCase):
    @unittest.skipUnless(engine_check.BLENDER.is_file(), 'Blender is not installed')
    def test_two_sheets_that_touch_are_parted_and_nothing_else_moves(self):
        run = subprocess.run([str(engine_check.BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python-expr', TOUCHING % (ROOT / 'Pipeline/engine', ROOT)],
                             capture_output=True, text=True, encoding='utf8', errors='replace')
        self.assertEqual([line for line in run.stdout.splitlines() if line.startswith('RESULT')],
                         ['RESULT touching 1 2 0 0.1', 'RESULT apart 0 0 0 0.0'], run.stdout[-800:] + run.stderr[-800:])

    def test_a_fan_wider_than_the_table_runs_the_same_script_with_a_wider_one(self):
        import engine_export_stage as stage
        from test_lod_collapse import write_skinned
        spokes, rings = 120, 5
        a = np.linspace(0, 2 * np.pi, spokes, endpoint=False)
        points = np.vstack([[0, 0, 0], *(np.c_[r * np.cos(a), r * np.sin(a), 0 * a] for r in np.linspace(.2, 1, rings))])
        at = lambda ring, k: 1 + ring * spokes + k % spokes
        faces = np.array([(0, at(0, k), at(0, k + 1)) for k in range(spokes)] + [f for r in range(rings - 1) for k in range(spokes)
                         for f in ((at(r, k), at(r + 1, k), at(r + 1, k + 1)), (at(r, k), at(r + 1, k + 1), at(r, k + 1)))])
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as temp:
            disc, script = Path(temp) / 'disc.glb', stage.LOD_COLLAPSE
            write_skinned(disc, points, (points[:, :2] * .4 + .5)[faces], faces, np.c_[np.ones(len(points)), np.zeros(len(points))])
            go = lambda out, *start: subprocess.run([sys.executable, '-S', '-E', *start, str(disc), str(disc), str(Path(temp) / out), '0.6'], capture_output=True, text=True)
            self.assertIn(f'more than {stage.COLLAPSE_CAP} triangles meet', go('a.glb', str(script)).stderr)
            wide = go('b.glb', '-c', stage.WIDER, str(script), str(4 * spokes))
            self.assertEqual(wide.returncode, 0, wide.stderr[-800:])
            self.assertLessEqual(len(stage.glb_triangles(Path(temp) / 'b.glb')[0]), int(.6 * len(faces)))


if __name__ == '__main__':
    unittest.main()
