"""The game package of an imported creature in Unreal 5.9, built and tried live, without a window.

  python Pipeline/engine/ue_creature_live.py NAME --plan TAILED_BIPED --bodies bodies.json --clips clips.json --out DIR
         [--source DELIVER] [--rig-report rig-report.json] [--jobs import,folders,sockets,physics,rig,blueprint,ragdoll,abp] [--limit-min 20]

The mesh, its material and its clips are in /Game/<Name>, or the first job brings them there from the delivery folder of the export
stage (engine_check.py keeps its own import in /Game/<Name>/Checks).
Bodies: ragdoll_bodies.py on the registered rig. Clips: the clips.json of the animation stage. Jobs, in the order given:
  import     ue_creature_import.Creature on --source and the folder of --clips: textures, material, mesh, its LODs, every clip
  folders    skeleton and physics asset into /Game/<Name>/Rigs, the folder layout of AGENTS.override.md section 4
  sockets    the bones of --rig-report that carry nothing and are named socket_*, *_socket, mount or mouth (the export leaves them out: they do not
             deform) as sockets of the mesh: X along the bone, out of the body, Z as near to up as it goes
  physics    ue_ragdoll.build: the physics asset as a ragdoll
  rig        ue_creature_control_rig.build with the named plan: the Control Rig
  blueprint  ue_animbp.build: blend spaces, montages and the Animation Blueprint
  ragdoll    the creature in a Simulate session, standing and after every start of a death, given to physics: speeds, joints past
             their limits, how much it still moves at the end, pictures DIR/shots/<case>-<k>.png and the sheet DIR/ragdoll.jpg
  abp        ue_animbp_live.check: idle breaks, deaths and attacks as the game chooses them
Report: DIR/live.json; log: DIR/live.log. The level is a template that is never saved. It takes the lock on Unreal
and stops only the editor it started. ue_gait_live.py is the test of the gait changes."""
import json
import os
from pathlib import Path
import sys

try:
    import unreal
except ImportError:
    unreal = None

ROOT = Path(__file__).resolve().parents[2] if '__file__' in globals() else Path(os.environ['CREATURE_ROOT'])
FALLS = ('', '_right', '_forward', '_back', '_collapse')           # DeathVariant 1 to 5


def launch():
    import argparse
    import subprocess
    import time
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('name')
    p.add_argument('--plan', help='a plan of ue_creature_control_rig.py')
    for k in ('bodies', 'clips', 'out'):
        p.add_argument('--' + k, required=True)
    p.add_argument('--source', help='the deliver folder of the export stage, for the job import')
    p.add_argument('--rig-report', help='rig-report.json of the registered rig, for the job sockets')
    p.add_argument('--emissive', type=float, default=1.0, help='EmissiveIntensity of the imported material')
    p.add_argument('--two-sided', action='store_true', help='the material is drawn from both sides (open cloth, plates whose back can be seen)')
    p.add_argument('--px', type=int, default=2048, help='largest side of the imported textures: the delivery size of the class')
    p.add_argument('--jobs', default='folders,physics,rig,blueprint,ragdoll,abp')
    p.add_argument('--limit-min', type=float, default=20)
    p.add_argument('--owner', default='claude/creature-live')
    a = p.parse_args()
    sys.path.insert(0, str(ROOT))
    from Pipeline.engine.engine_check import PROJECT, UNREAL, collab_lock
    out = Path(a.out).resolve()
    (out / 'shots').mkdir(parents=True, exist_ok=True)
    (out / 'live.json').unlink(missing_ok=True)
    env = dict(os.environ, CREATURE_ROOT=str(ROOT), CREATURE_LIVE=json.dumps(
        {'name': a.name, 'plan': a.plan, 'bodies': str(Path(a.bodies).resolve()), 'clips': str(Path(a.clips).resolve()), 'out': str(out), 'jobs': a.jobs.split(','),
         'source': a.source and str(Path(a.source).resolve()), 'rig_report': a.rig_report and str(Path(a.rig_report).resolve()), 'emissive': a.emissive, 'px': a.px, 'two_sided': a.two_sided}))
    token, start = collab_lock('acquire', owner=a.owner)['token'], time.time()
    try:
        with open(out / 'live.log', 'w', encoding='utf-8', errors='replace') as log:
            editor = subprocess.Popen([str(UNREAL), str(PROJECT), '-ExecCmds=py ' + Path(__file__).resolve().as_posix(), '-unattended', '-nop4', '-nosplash',
                                       '-RenderOffscreen', '-stdout', '-FullStdOutLogOutput'], stdout=log, stderr=subprocess.STDOUT, env=env)
            try:
                editor.wait(a.limit_min * 60)
            except subprocess.TimeoutExpired:
                editor.kill()
                print('stopped after the limit')
    finally:
        collab_lock('release', token=token)
    print('exit', editor.returncode, round(time.time() - start), 's')
    if not (out / 'live.json').is_file():
        return 1
    report = json.loads((out / 'live.json').read_text(encoding='utf-8'))
    if report.get('ragdoll'):
        sheet(out, list(report['ragdoll']))
    for job, r in report.items():
        for k, v in (r.items() if job == 'ragdoll' else [('', r)]):
            print(job, k, json.dumps({x: y for x, y in v.items() if x not in ('track', 'hinge_probe', 'bones_moved', 'states', 'transitions', 'clips_found')} if isinstance(v, dict) else v)[:1500])
    return 0 if report.get('done') and not report['failures'] else 1


def sheet(out, rows, columns=('03', '08', '20', 'rest', 'top')):
    from PIL import Image, ImageDraw
    board = Image.new('RGB', (450 * len(columns), 350 * len(rows)))
    draw = ImageDraw.Draw(board)
    for y, r in enumerate(rows):
        for x, c in enumerate(columns):
            if (out / f'shots/{r}-{c}.png').is_file():
                board.paste(Image.open(out / f'shots/{r}-{c}.png').convert('RGB').resize((450, 350)), (450 * x, 350 * y))
            draw.text((450 * x + 8, 350 * y + 6), f'{r} {c}', fill='black')
    board.save(out / 'ragdoll.jpg', quality=88)


if unreal is None:
    sys.exit(launch())

import asyncio
import math
import traceback

C = json.loads(os.environ['CREATURE_LIVE'])
NAME, FOLDER, OUT = C['name'], '/Game/' + C['name'], Path(C['out'])
BODIES = json.loads(Path(C['bodies']).read_text(encoding='utf-8'))['bodies']
HUB = next(n for n, b in BODIES.items() if not b['parent'])           # the pelvis, or the ring a serpent hangs from
CLIPS = {c['name']: c for c in json.loads(Path(C['clips']).read_text(encoding='utf-8'))['clips']}
EAL, ML, stats = unreal.EditorAssetLibrary, unreal.MathLibrary, unreal.GameplayStatics
game, level, actors = (unreal.get_editor_subsystem(s) for s in (unreal.UnrealEditorSubsystem, unreal.LevelEditorSubsystem, unreal.EditorActorSubsystem))
report = {'failures': []}


def tool(name):
    g = {'__name__': 'creature_live', '__file__': str(ROOT / f'Pipeline/engine/{name}.py')}
    exec(compile((ROOT / f'Pipeline/engine/{name}.py').read_text(encoding='utf-8'), name + '.py', 'exec'), g)
    return g


def save():
    (OUT / 'live.json').write_text(json.dumps(report, indent=1, default=str), encoding='utf-8')


async def bring():
    source = Path(C['source'])
    c = tool('ue_creature_import')['Creature'](NAME, skm=source / f'SKM_{NAME}.fbx', anim=Path(C['clips']).parent, emissive=C['emissive'], px=C['px'], two_sided=C.get('two_sided', False),
                                               maps=str(source / f'T_{NAME}_Body_{{}}.png'))
    r = {'folders': c.folders(), 'textures': c.textures(), 'material': c.material(), 'skeletal': c.skeletal()}
    mesh, skeletal = unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}'), unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for k, f in enumerate(sorted(source.glob(f'SKM_{NAME}_LOD*.fbx')), 1):
        if skeletal.import_lod(mesh, k, str(f)) != k:
            report['failures'].append(f'import: {f.name} is not in the mesh')
    EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
    r['lods'] = [skeletal.get_num_verts(mesh, k) for k in range(skeletal.get_lod_count(mesh))]
    r['animations'] = await c.animations()
    if r['animations']['failed']:
        report['failures'].append(f"import: clips {r['animations']['failed']}")
    return r


async def folders():
    mesh = unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}')
    for k, prefix in (('skeleton', 'SK_'), ('physics_asset', 'PHYS_')):
        asset, target = mesh.get_editor_property(k), f'{FOLDER}/Rigs/{prefix}{NAME}'
        if asset.get_path_name().split('.')[0] != target and not EAL.rename_loaded_asset(asset, target):
            raise RuntimeError(f'cannot move {asset.get_path_name()} to {target}')
    for f in ('Animations', 'Blueprints', 'Materials', 'Meshes', 'Rigs', 'Scenes', 'StaticMeshes', 'Textures'):
        EAL.make_directory(f'{FOLDER}/{f}')
    EAL.save_directory(FOLDER, only_if_is_dirty=True, recursive=True)
    return {'skeleton': mesh.get_editor_property('skeleton').get_path_name(), 'physics': mesh.get_editor_property('physics_asset').get_path_name()}


async def sockets():
    """ue_build.add_sockets for a rig of ours: Blender metres (x, y, z) are component centimetres (x, -y, z)."""
    bones, rest = json.loads(Path(C['rig_report']).read_text(encoding='utf-8'))['bones'], rest_pose()
    mesh, skeletal = unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}'), unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    at = lambda p: unreal.Vector(100 * p[0], -100 * p[1], 100 * p[2])
    off = max((at(bones[n]['head']) - T.translation).length() for n, T in rest.items() if n in bones)
    if off > 0.05:
        raise RuntimeError(f'the bones of the rig report lie {off:.2f} cm from those of the mesh')
    made = {}
    for name, b in bones.items():
        if b['deform'] or not (name.startswith('socket_') or name.endswith('_socket') or name in ('mount', 'mouth')):
            continue
        way = at(b['tail']) - at(b['head'])
        way = way / way.length()
        world = unreal.Transform(at(b['head']), ML.make_rot_from_xz(way, unreal.Vector(0, 0, 1) if abs(way.z) < 0.99 else unreal.Vector(0, 1, 0)), unreal.Vector(1, 1, 1))
        rel = ML.make_relative_transform(world, rest[b['parent']])
        if mesh.find_socket(name):
            mesh.remove_socket(name)
        new = unreal.SkeletalMeshSocket(mesh)                       # its names are read-only to Python: added without one, then renamed
        new.set_editor_property('relative_location', rel.translation)
        new.set_editor_property('relative_rotation', rel.rotation.rotator())
        new.set_socket_parent(mesh, b['parent'])
        mesh.add_socket(new)
        skeletal.rename_socket(mesh, new.get_editor_property('socket_name'), name)
        found = mesh.find_socket(name)
        if found is None or str(found.get_editor_property('bone_name')) != b['parent']:
            report['failures'].append(f"sockets: {name} is not on {b['parent']}")
        made[name] = {'bone': b['parent'], 'component_cm': [round(v, 1) for v in (world.translation.x, world.translation.y, world.translation.z)]}
    EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
    return {'made': made, 'bones_off_cm': round(off, 4)}


async def physics():
    return tool('ue_ragdoll')['build'](C['bodies'], f'{FOLDER}/Rigs/PHYS_{NAME}')


async def rig():
    g = tool('ue_creature_control_rig')
    r = g['build'](NAME, g[C['plan']])
    if r['failed'] or r['never_moved'] or r['rest_error_cm'] > 0.05:
        report['failures'].append(f"rig: failed {r['failed']}, never moved {r['never_moved']}, rest error {r['rest_error_cm']} cm")
    return r


async def blueprint():
    r = tool('ue_animbp')['build'](FOLDER, NAME, C['clips'])
    if not r['compiled']:
        report['failures'].append(f"blueprint: {r['compile_error']}")
    return r


async def abp():
    r = await tool('ue_animbp_live')['check'](FOLDER, NAME, out=str(OUT / 'abp-live.json'))
    report['failures'] += [f'abp: {f}' for f in r['failures']]
    return r


def put(inst, name, value):
    kind = 'SetBoolPropertyByName' if isinstance(value, bool) else 'SetIntPropertyByName'
    unreal.get_default_object(unreal.SystemLibrary).call_method(kind, args=(inst, name, value))


def camera(tag, where, at, fov=50):
    c = actors.spawn_actor_from_class(unreal.SceneCapture2D, where, ML.find_look_at_rotation(where, at), False)
    c.set_editor_property('tags', [tag])
    k = c.get_editor_property('capture_component2d')
    for key, value in (('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ('capture_every_frame', False), ('fov_angle', fov)):
        k.set_editor_property(key, value)
    return c


class Stage:
    """The creature as a character in a Simulate session of the open level, with a camera at its side and one above."""
    async def __aenter__(self):
        mesh = unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}')
        box = mesh.get_bounds().box_extent
        half, wide, reach = max(box.z, 20.0), min(box.x, box.y, box.z), 1.5 * max(box.x, box.y, box.z)
        self.actor = actors.spawn_actor_from_class(unreal.Character, unreal.Vector(0, 0, half + 3), unreal.Rotator(0, 0, 0), False)
        self.actor.set_editor_property('tags', ['CREATURE'])
        body = self.actor.get_editor_property('mesh')
        body.set_skeletal_mesh_asset(mesh)
        body.set_anim_instance_class(unreal.load_object(None, f'{FOLDER}/Blueprints/ABP_{NAME}.ABP_{NAME}_C'))
        self.actor.get_editor_property('capsule_component').set_capsule_size(wide, half)
        body.set_relative_location(unreal.Vector(0, 0, -half), False, False)
        body.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        V = unreal.Vector
        self.mine = [self.actor, camera('CAM_A', V(1.2 * reach, 1.6 * reach, reach), V(0, 0, 0.3 * half)), camera('CAM_B', V(-10, -10, 2.4 * reach), V(0, 0, 0))]
        level.editor_play_simulate()
        for _ in range(120):
            await asyncio.sleep(0.25)
            self.world = game.get_game_world()
            if self.world and stats.get_all_actors_with_tag(self.world, 'CREATURE'):
                break
        self.pawn = stats.get_all_actors_with_tag(self.world, 'CREATURE')[0]
        self.mesh = self.pawn.get_editor_property('mesh')
        self.inst = self.mesh.get_anim_instance()
        await asyncio.sleep(0.5)
        at = lambda i: str(self.inst.call_method('GetCurrentStateName', args=(i,)))
        machine = next(i for i in range(300) if at(i) != 'None')
        self.state = lambda: at(machine)
        self.target = unreal.RenderingLibrary.create_render_target2d(self.world, 900, 700, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        return self

    async def __aexit__(self, *exc):
        level.editor_request_end_play()
        await asyncio.sleep(1.5)
        for a in self.mine:
            actors.destroy_actor(a)

    def shot(self, tag, name):
        k = stats.get_all_actors_with_tag(self.world, tag)[0].get_editor_property('capture_component2d')
        k.set_editor_property('texture_target', self.target)
        for _ in range(2):
            k.capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, self.target, str(OUT / 'shots'), name + '.png')

    def now(self):
        return stats.get_time_seconds(self.world)

    async def wait(self, seconds):
        end = self.now() + seconds
        while self.now() < end:
            await asyncio.sleep(0)


def rest_pose():
    unreal.load_module('PhysicsAssetEditor')
    sub, mesh = unreal.get_editor_subsystem(unreal.PhysicsAssetEditorSubsystem), unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}')
    return {str(sub.get_skeleton_bone_name(mesh, i)): sub.get_skeleton_bone_component_space_transform(mesh, i) for i in range(sub.get_skeleton_bone_count(mesh))}


def joint_excess(mesh, rest):
    """Degrees each joint is past what its limits allow, from the rotation of child against parent since the rest pose."""
    out, T = {}, {n: mesh.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_WORLD) for n in BODIES}
    for n, b in BODIES.items():
        p = b['parent']
        if p:
            a, c = ML.make_relative_transform(rest[n], rest[p]).rotation, ML.make_relative_transform(T[n], T[p]).rotation
            angle = math.degrees(2 * math.acos(min(1.0, abs(a.x * c.x + a.y * c.y + a.z * c.z + a.w * c.w))))
            s1, s2, tw = b['limits']
            s1 = max(b['hinge']['extend'], b['hinge']['flex']) if b.get('hinge') else s1
            out[n] = round(angle - math.sqrt(s1 * s1 + s2 * s2 + tw * tw), 1)
    return out


async def ragdoll():
    rest, out = rest_pose(), {}
    report['ragdoll'] = out
    for tag, variant in [('stand', None), *((f'death_start{v}', i) for i, v in enumerate(FALLS, 1) if f'death_start{v}' in CLIPS)]:
        async with Stage() as s:
            await s.wait(1.0)
            if variant:
                clip = CLIPS[tag]
                limp = next((m['frame'] for m in clip['markers'] if m.get('name') == 'ragdoll'), clip['frames'] - 1) / clip['fps']
                put(s.inst, 'DeathVariant', variant)
                put(s.inst, 'bIsDead', True)
                await s.wait(max(limp - 0.03, 0.1))
            state, before = s.state(), s.mesh.get_socket_location(HUB)
            s.pawn.get_editor_property('character_movement').disable_movement()
            s.pawn.get_editor_property('capsule_component').set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            s.mesh.set_collision_profile_name('Ragdoll')
            s.mesh.set_simulate_physics(True)
            t0, track, still = s.now(), [], None
            for k in range(80):
                await s.wait(0.1)
                v = {n: s.mesh.get_physics_linear_velocity(n).length() for n in BODIES}
                fast, low = max(v, key=v.get), min((s.mesh.get_socket_location(n).z, n) for n in BODIES)
                track.append([round(s.now() - t0, 2), round(v[fast], 1), fast, round(s.mesh.get_socket_location(HUB).z, 1), round(low[0], 1), low[1]])
                if k in (3, 8, 20):
                    s.shot('CAM_A', f'{tag}-{k:02d}')
                still = (still or track[-1][0]) if v[fast] < 3.0 else None
                if still and track[-1][0] > still + 1.0:
                    break
            seen = {n: [] for n in BODIES}                             # what the eye sees: how far each body still travels in a second
            for _ in range(20):
                await s.wait(0.05)
                for n in BODIES:
                    seen[n].append(s.mesh.get_socket_location(n))
            travel = {n: max((a - b).length() for a in v for b in v[::4]) for n, v in seen.items()}
            s.shot('CAM_A', f'{tag}-rest')
            s.shot('CAM_B', f'{tag}-top')
            top = lambda d, n: {k: round(x, 2) for k, x in sorted(d.items(), key=lambda q: -q[1])[:n]}
            out[tag] = {'state': state, 'still_at_s': still, 'hub_moved_cm': round((s.mesh.get_socket_location(HUB) - before).length(), 1), 'peak_speed': max(t[1] for t in track),
                        'travel_last_s_cm': top(travel, 4), 'past_limits': top(joint_excess(s.mesh, rest), 8), 'last': track[-1], 'track': track[::5]}
            save()
    return out


async def main():
    try:
        level.load_level('/Engine/Maps/Templates/Template_Default')
        await asyncio.sleep(3)
        for job in C['jobs']:
            try:
                report[job] = await {'import': bring, 'folders': folders, 'sockets': sockets, 'physics': physics, 'rig': rig, 'blueprint': blueprint, 'ragdoll': ragdoll, 'abp': abp}[job]()
            except Exception:
                report['failures'].append(job + ': ' + traceback.format_exc())
                if game.get_game_world():
                    level.editor_request_end_play()
                    await asyncio.sleep(2)
            save()
    finally:
        report['done'] = True
        save()


loop = asyncio.new_event_loop()
task = loop.create_task(main())


def tick(_):
    loop.call_soon(loop.stop)
    loop.run_forever()
    if task.done():
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
