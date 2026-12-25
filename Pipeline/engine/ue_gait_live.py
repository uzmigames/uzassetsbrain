"""Headless Unreal 5.9: does a creature go through the start, stop and gait-change clips of its Animation Blueprint, and does the body move on without a jump?
  UnrealEditor-Cmd.exe Brain.uproject /Engine/Maps/Entry -nullrhi -unattended -nosplash -nopause -nosound -UseFixedTimeStep -FPS=60 -GaitName=NAME -GaitWalk=130 -GaitRun=400 -GaitOut=<file.json> "-ExecCmds=py <this file>"
  python Pipeline/engine/ue_gait_live.py <file.json>                            (the report, outside the engine: its Python has no numpy)
  python Pipeline/engine/ue_gait_live.py --run NAME --walk 130 --run-speed 400 --out <folder>
      (both in one: takes the lock on Unreal, writes <folder>/gait.json, gait.log and gait-report.json; exit 0 when the run ended by itself)
A character with the mesh and the ABP is pushed over a flat floor: stand, walk, run, walk, stop, run, stop. Per frame: seconds, asked speed, speed, state, bones in component space.
The report: states with their times, and for each change of state the largest jump of a bone's velocity in it against the largest inside the clips (m/s from one frame to the next)."""
import json, os, sys
try: import unreal
except ImportError: unreal = None


def report(S):
    import numpy as np
    R = S['rows']; t = np.array([r[0] for r in R]); state = [r[3] for r in R]; B = np.array(S['bones']) / 100; v = np.diff(B, axis=0) / np.maximum(np.diff(t), 1e-3)[:, None, None]; j = np.linalg.norm(np.diff(v, axis=0), axis=2); top = j.max(1); ch = [i for i in range(1, len(state)) if state[i] != state[i - 1]]; near = np.zeros(len(top), bool); out = []
    for i in ch:
        a, b = max(0, i - 3), min(len(top), i + 14)
        if b > a: near[a:b] = True; k = a + int(np.argmax(top[a:b])); out.append({'t': round(float(t[i]), 2), 'from': state[i - 1], 'to': state[i], 'asked': R[i][1], 'speed': R[i][2], 'jump_m_s': round(float(top[k]), 2), 'at': round(float(t[k + 1]), 2), 'bone': S['names'][int(j[k].argmax())]})
    calm = top[~near]; print('end', S['end'], 'frames', len(R)); [print(json.dumps(o)) for o in out]; print('inside the clips, m/s: p50 %.2f p99 %.2f max %.2f' % (np.median(calm), np.percentile(calm, 99), calm.max()))
    worst, most = max(o['jump_m_s'] for o in out), float(calm.max())
    return {'end': S['end'], 'frames': len(R), 'changes': {'count': len(out), 'worst_jump_m_s': worst, 'worst_over_the_clips': round(worst / most, 3), 'each': out},
            'inside_the_clips_m_s': {'p50': round(float(np.median(calm)), 2), 'p99': round(float(np.percentile(calm, 99)), 2), 'max': round(most, 2)}}


def launch():
    import argparse, subprocess
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
    from Pipeline.engine.engine_check import PROJECT, UNREAL, collab_lock
    p = argparse.ArgumentParser(); p.add_argument('--run', required=True); p.add_argument('--out', required=True); p.add_argument('--limit-min', type=float, default=8)
    p.add_argument('--walk', type=float, default=130); p.add_argument('--run-speed', type=float, default=400); p.add_argument('--owner', default='claude/gait-live'); a = p.parse_args()
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); rows = out / 'gait.json'; rows.unlink(missing_ok=True); (out / 'gait-report.json').unlink(missing_ok=True)
    token = collab_lock('acquire', owner=a.owner)['token']
    try:
        with open(out / 'gait.log', 'w', encoding='utf-8', errors='replace') as log:
            editor = subprocess.Popen([str(UNREAL.with_name('UnrealEditor-Cmd.exe')), str(PROJECT), '/Engine/Maps/Entry', '-nullrhi', '-unattended', '-nosplash', '-nopause', '-nosound', '-UseFixedTimeStep', '-FPS=60',
                                       f'-GaitName={a.run}', f'-GaitWalk={a.walk}', f'-GaitRun={a.run_speed}', '-ExecCmds=py ' + Path(__file__).resolve().as_posix()], stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, GAIT_OUT=str(rows)))
            try: editor.wait(a.limit_min * 60)
            except subprocess.TimeoutExpired: editor.kill(); print('stopped after the limit')
    finally: collab_lock('release', token=token)
    if not rows.is_file(): print('no measurement: see', out / 'gait.log'); return 1
    r = report(json.loads(rows.read_text())); (out / 'gait-report.json').write_text(json.dumps(r, indent=1), encoding='utf8')
    return 0 if r['end'] == 'done' else 1


if unreal is None: sys.exit(launch() if '--run' in sys.argv else report(json.load(open(sys.argv[1]))) and 0)
L = unreal.SystemLibrary; cmd = L.get_command_line(); arg = lambda k, d=None: next((w.split('=', 1)[1].strip('"') for w in cmd.split() if w.startswith(f'-{k}=')), d)
NAME, OUT, WALK, RUN = arg('GaitName'), arg('GaitOut') or os.environ.get('GAIT_OUT'), float(arg('GaitWalk', 130)), float(arg('GaitRun', 400)); G = f'/Game/{NAME}'; PLAN = [(0, 0), (1.5, WALK), (5, RUN), (8.5, WALK), (12, 0), (14.5, RUN), (18, 0), (20.5, None)]
les, ues, eas = (unreal.get_editor_subsystem(c) for c in (unreal.LevelEditorSubsystem, unreal.UnrealEditorSubsystem, unreal.EditorActorSubsystem)); S = {'n': 0, 'rows': [], 'bones': [], 'machine': None, 'on': False}


def end(why): unreal.unregister_slate_post_tick_callback(H); json.dump({'end': why, 'names': S.get('names'), 'rows': S['rows'], 'bones': S['bones']}, open(OUT, 'w')); les.editor_request_end_play(); L.quit_editor()


def tick(dt):
    try:
        S['n'] += 1
        if not S['on']:
            if S['n'] < 60: return
            f = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -50)); f.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube')); f.set_actor_scale3d(unreal.Vector(400, 400, 1)); a = eas.spawn_actor_from_class(unreal.Character, unreal.Vector(-9000, 0, 150)); a.set_editor_property('tags', ['GAIT']); b = a.get_editor_property('mesh')
            b.set_skeletal_mesh_asset(unreal.load_asset(f'{G}/Meshes/SKM_{NAME}')); b.set_anim_instance_class(unreal.load_object(None, f'{G}/Blueprints/ABP_{NAME}.ABP_{NAME}_C')); b.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES); a.get_editor_property('character_movement').set_editor_property('run_physics_with_no_controller', True)
            S['on'] = True; S['n'] = 0; les.editor_request_begin_play(); return
        w = ues.get_game_world(); A = unreal.GameplayStatics.get_all_actors_with_tag(w, 'GAIT') if w else []
        if not A: return end('no creature') if S['n'] > 3000 else None
        a = A[0]; b = a.get_editor_property('mesh'); mv = a.get_editor_property('character_movement'); t = unreal.GameplayStatics.get_time_seconds(w); inst = b.get_anim_instance(); at = lambda i: str(inst.call_method('GetCurrentStateName', args=(i,)))
        if S['machine'] is None: S['machine'] = next((i for i in range(200) if at(i) != 'None'), None); S['names'] = [str(b.get_bone_name(i)) for i in range(b.get_num_bones())]; return
        want = [s for q, s in PLAN if t >= q][-1]
        if want is None: return end('done')
        if want: mv.set_editor_property('max_walk_speed', want); a.add_movement_input(unreal.Vector(1, 0, 0), 1.0, True)
        S['rows'].append([round(t, 3), want, round(a.get_velocity().length()), at(S['machine'])]); S['bones'].append([[round(x, 4) for x in b.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_COMPONENT).translation.to_tuple()] for n in S['names']])
    except Exception as e: end('error ' + repr(e))


H = unreal.register_slate_post_tick_callback(tick)
