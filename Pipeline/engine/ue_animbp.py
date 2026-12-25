"""Inside the Unreal editor (Python, 5.9): build a creature's Animation Blueprint, its blend spaces and its action
montages from the clips that exist. Docs/Production-Spec.md step 9.

  exec this file (or import it), then build(creature_folder='/Game/Walker', name='Walker',
                                            clips_json=None) -> report dict

Expects
  <folder>/Rigs/SK_<Name> (skeleton), <folder>/Meshes/SKM_<Name> (preview mesh) and the clips as
  <folder>/Animations/A_<Name>_<clip>. Clip names are the MMO set: idle, walk, run, walk_backward,
  walk_turn_left/right, run_turn_left/right, turn_left/right (in place), idle breaks stretch and idle_*,
  jump_start/loop/land, swim_idle, swim_forward, swim_turn_left/right, sleep_enter/loop/exit, death_start and its
  variants death_start_right/forward/back (they end on the `ragdoll` marker), death and its variants
  death_right/forward/back/collapse (full fallback), and one-shot actions attack_*, flinch_*, hit_reaction*,
  knockdown_*, spawn_* (being born, out of a parent or the ground), burrow* (into the ground). Only idle is required.
  clips_json is an optional creature-clips-v1 manifest (Pipeline/rig/chain_quadruped_clips.py): its speed_cm_s and
  turn_rate_deg_s (positive = the creature's left) place each blend-space sample, its joins tell which clips go on into
  the next one without a blend, its passage gives the accelerations; without it DEFAULTS are used and every change blends.
  With the passages (walk_start, run_start, walk_stop*, run_stop*, walk_to_run*, run_to_walk*, chain_quadruped_passages.py)
  standing, walking and running are states of their own. The graph itself is written by animbp_graph.py.

Builds (every run rewrites them from what exists, so re-run after new clips are imported)
  Animations/BS_<Name>_Walk, _Run  with the passages: 1D, X = TurnRate deg/s (positive = right, Unreal yaw); the loop and
                                   its turns, one footfall order in each. The play rate follows the speed (StrideRate).
  Animations/BS_<Name>_Locomotion  without them, 2D: X = TurnRate, Y = ForwardSpeed cm/s (negative = walk_backward);
                                   idle, walk, run, walk_backward, walk/run turns.
  Animations/BS_<Name>_Swim        same axes, Y = Speed; swim_idle, swim_forward, swim turns.
  Animations/BS_<Name>_Fly, _Glide a flyer's (clips hover and fly): 1D, X = TurnRate; what it does in the air, its landing and
                                   its death up there are described in animbp_graph.py. Gameplay: movement mode Flying,
                                   bLanding while it comes down, bGlide to hold the wings still.
  Animations/AM_<Name>_<clip>      a DefaultSlot montage per one-shot action clip, blending in and out by inertialization;
                                   a clip that comes out of the ground (through_the_ground in the manifest) starts without a
                                   blend, one that ends under it keeps its last pose until gameplay stops it.
  Blueprints/ABP_<Name>            variables Speed, ForwardSpeed, Direction, TurnRate, IdleTime, LastYaw, bIsFalling,
                                   bIsSwimming (set from the pawn and its movement component every update), NextBreak,
                                   IdleBreak, LastBreak, DeathPick (its own choices), bIsSleeping, bIsDead, bFullDeath,
                                   DeathVariant (set by gameplay); with the passages also Gait, Stride, StrideRate,
                                   TurnScale, LastSpeed, HeldTime (its own) and bOwnMovement (gameplay: keep the
                                   movement component's own accelerations; the paws then fit the ground less). AnimGraph:
                                   state machine Main -> Slot DefaultSlot -> Dead Blending -> output. States: Idle, Walk,
                                   Run, WalkBackward and the passages (or Locomotion), TurnLeft/TurnRight, one per idle
                                   break (Stretch, IdleLook, ...), JumpStart/JumpLoop/JumpLand, Swim, SleepEnter/
                                   SleepLoop/SleepExit, one per death (DeathStart, DeathStartRight, ..., Death, ...).
  A state whose clip is missing is not built and its transitions route round it (jump without jump_start goes straight
  to JumpLoop, sleep without sleep_exit leaves SleepLoop when bIsSleeping clears, ...); a group without its holding
  clip (jump_loop or jump_start, sleep_loop or sleep_enter, any swim clip) is left out whole. Nothing is stubbed.

Variety: standing still plays the idle
breaks at random, 8 to 14 s apart, never the same one twice in a row. DeathVariant picks the fall - 1 to its left, 2 to
its right, 3 forward, 4 thrown back, 5 slow collapse (full deaths only) - so gameplay can set it from the direction of
the blow; 0, the default, draws one. A number without a clip plays the first.

Death (hand-off to physics): bIsDead plays death_start once and holds its last pose; game code turns the mesh to
ragdoll (SetSimulatePhysics) at the `ragdoll` marker / clip end. With bFullDeath set (physics off), or when death_start
does not exist, bIsDead plays the full death clip instead. Clearing bIsDead (respawn) returns to standing.
Attacks and hit reactions: play AM_<Name>_<clip> with Montage Play; the slot sits after the state machine."""
import importlib
import sys
from pathlib import Path

import unreal

HERE = str(Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve().parent / 'Pipeline/engine')
if HERE not in sys.path:                                       # this file is run as text: it has no folder of its own
    sys.path.insert(0, HERE)
import animbp_graph as graph  # noqa: E402
importlib.reload(graph)                                        # the editor keeps the module of the last run

LOCOMOTION = ['idle', 'walk', 'run', 'walk_backward', 'walk_turn_left', 'walk_turn_right', 'run_turn_left',
              'run_turn_right']
SWIM = ['swim_idle', 'swim_forward', 'swim_turn_left', 'swim_turn_right']
ACTIONS = ('attack_', 'flinch_', 'hit_reaction', 'knockdown_', 'air_hit_', 'spawn_', 'burrow')
FLIGHT_SET = [*graph.AIR, 'takeoff', 'land', 'fly_turn_left', 'fly_turn_right', 'glide_turn_left', 'glide_turn_right', 'air_hit_left',
              'air_hit_right', 'death_air_start', 'death_air_loop', 'death_air_land',              # wanted of a creature that flies
              'fly_start', 'fly_stop', 'glide_start', 'glide_stop']
MMO_SET = (['idle', 'stretch', 'idle_look', 'idle_sniff', 'idle_roar', 'walk', 'walk_backward', 'walk_turn_left',
            'walk_turn_right', 'run', 'run_turn_left', 'run_turn_right', 'walk_start', 'run_start', *graph.CHANGES,
            'turn_left', 'turn_right', 'jump_start', 'jump_loop', 'jump_land'] + SWIM
           + ['sleep_enter', 'sleep_loop', 'sleep_exit'] + [f'death_start{v}' for v in graph.DEATHS[:4]]
           + [f'death{v}' for v in graph.DEATHS] + ['attack_lash', 'attack_bite'])

BS_SMOOTHING_S = 0.25    # blend-space input smoothing per axis
AXIS_SLACK = 1e-3             # an axis end is a 32-bit float: 90.14 became less than the sample at 90.14, and Unreal refused it
MONTAGE_IN_S, MONTAGE_OUT_S = 0.2, 0.25   # by inertialization; longer out carries a paw that is still on its way back


def _ref(asset):
    return asset.get_path_name()


def _clips(folder, name):
    out = {}
    prefix = f'A_{name}_'
    for p in unreal.EditorAssetLibrary.list_assets(f'{folder}/Animations', recursive=False):
        a = unreal.load_asset(p)
        if isinstance(a, unreal.AnimSequence) and a.get_name().startswith(prefix):
            out[a.get_name()[len(prefix):]] = a
    return out


def _new_asset(name, path, cls, factory):
    full = f'{path}/{name}'
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        return unreal.load_asset(full), False
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, path, cls, factory), True


def _blend_space(name, path, skeleton, mesh, samples, y_axis=None):
    """samples: [(clip, AnimSequence, turn_right_deg_s, speed_cm_s)]. y_axis: the name of the speed axis; None: the samples
    are the turns of one gait, on one axis. Returns (asset path, sample report) or None."""
    if not samples:
        return None
    f = unreal.BlendSpaceFactoryNew() if y_axis else unreal.BlendSpaceFactory1D()
    f.set_editor_property('target_skeleton', skeleton)
    f.set_editor_property('preview_skeletal_mesh', mesh)
    bs, _ = _new_asset(name, path, unreal.BlendSpace if y_axis else unreal.BlendSpace1D, f)
    xs = [abs(s[2]) for s in samples]
    ys = [s[3] for s in samples]
    xr = max(max(xs), 1.0)
    axes = []
    for label, lo, hi in (('TurnRate', -xr, xr), (y_axis, min(0.0, min(ys)), max(max(ys), 1.0)))[:2 if y_axis else 1]:
        p = unreal.BlendParameter()
        p.set_editor_property('display_name', label)
        p.set_editor_property('min', lo - AXIS_SLACK)
        p.set_editor_property('max', hi + AXIS_SLACK)
        p.set_editor_property('grid_num', 4)
        p.set_editor_property('snap_to_grid', False)
        p.set_editor_property('wrap_input', False)
        axes.append(p)
    blend = []
    for _, seq, x, y in samples:
        s = unreal.BlendSample()
        s.set_editor_property('animation', seq)
        s.set_editor_property('sample_value', unreal.Vector(x, y if y_axis else 0.0, 0.0))
        s.set_editor_property('rate_scale', 1.0)
        blend.append(s)
    if bs.setup(axes, blend) < 0:
        raise RuntimeError(f'{name}: the blend space refused its axes or samples')
    smooth = []
    for _ in range(3):
        ip = unreal.InterpolationParameter()
        ip.set_editor_property('interpolation_time', BS_SMOOTHING_S)
        smooth.append(ip)
    bs.set_editor_property('interpolation_param', smooth)
    bs.set_editor_property('axis_to_scale_animation', unreal.BlendSpaceAxis.BSA_Y if y_axis else unreal.BlendSpaceAxis.BSA_NONE)
    bs.set_editor_property('loop', True)
    unreal.EditorAssetLibrary.save_loaded_asset(bs)
    return _ref(bs), [{'clip': c, 'turn_right_deg_s': x, 'speed_cm_s': y} for c, _, x, y in samples]


def _at_the_ground(record):
    """(seconds of the blend in, keep the last pose) of an action clip. One that starts or ends under the ground has no clip to
    join there: blended, the creature would be seen standing first, or be pulled up again at the end."""
    under, joins = (record.get('solve') or {}).get('through_the_ground'), record.get('joins') or {}
    return 0.0 if under and 'start' not in joins else MONTAGE_IN_S, bool(under and 'end' not in joins)


def _montage(name, path, skeleton, seq, blend_in=MONTAGE_IN_S, hold=False):
    f = unreal.AnimMontageFactory()
    f.set_editor_property('target_skeleton', skeleton)
    f.set_editor_property('source_animation', seq)
    m, made = _new_asset(name, path, unreal.AnimMontage, f)
    for way, seconds in (('in', blend_in), ('out', MONTAGE_OUT_S)):
        m.set_editor_property(f'blend_mode_{way}', unreal.MontageBlendMode.INERTIALIZATION)
        blend = m.get_editor_property(f'blend_{way}')
        blend.set_editor_property('blend_time', seconds)
        m.set_editor_property(f'blend_{way}', blend)
    if hold:
        m.set_editor_property('enable_auto_blend_out', False)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return _ref(m), made


def _anim_blueprint(name, path, skeleton, mesh, variables):
    f = unreal.AnimBlueprintFactory()
    f.set_editor_property('target_skeleton', skeleton)
    f.set_editor_property('preview_skeletal_mesh', mesh)
    f.set_editor_property('parent_class', unreal.AnimInstance)
    abp, _ = _new_asset(name, path, unreal.AnimBlueprint, f)
    lib = unreal.BlueprintEditorLibrary
    have = {str(n) for n in lib.list_member_variable_names(abp)}
    for var, kind in variables:
        if var not in have and not lib.add_member_variable(abp, var, lib.get_basic_type_by_name(kind)):
            raise RuntimeError(f'could not add variable {var}')
    return abp


def _dsl_call(toolset, tool, *args):
    return unreal.get_default_object(toolset).call_method(tool, args=args)


def _inertial(abp):
    """Every transition with a fade becomes one by inertialization, which the Dead Blending node takes; one without cuts."""
    done, kinds = [0, 0], unreal.TransitionLogicType
    for n in unreal.ObjectIterator(unreal.AnimStateTransitionNode):
        if n.get_path_name().startswith(abp.get_path_name() + ':'):
            fades = n.get_editor_property('crossfade_duration') > 0
            n.set_editor_property('logic_type', kinds.TLT_INERTIALIZATION if fades else kinds.TLT_STANDARD_BLEND)
            done[fades] += 1
    return {'cuts': done[0], 'inertialized': done[1]}


def build(creature_folder='/Game/Walker', name='Walker', clips_json=None):
    skeleton = unreal.load_asset(f'{creature_folder}/Rigs/SK_{name}')
    mesh = unreal.load_asset(f'{creature_folder}/Meshes/SKM_{name}')
    if skeleton is None or mesh is None:
        raise RuntimeError(f'need {creature_folder}/Rigs/SK_{name} and {creature_folder}/Meshes/SKM_{name}')
    clips = {c: a for c, a in _clips(creature_folder, name).items() if a.get_editor_property('skeleton') == skeleton}
    if 'idle' not in clips:
        raise RuntimeError(f'no A_{name}_idle in {creature_folder}/Animations: the locomotion has no base')
    known = graph.Clips({c: _ref(a) for c, a in clips.items()},
                        {c: a.get_editor_property('sequence_length') for c, a in clips.items()}, clips_json)
    anims, gaited = f'{creature_folder}/Animations', known.gaited()
    have = lambda group: [(c, clips[c], *known.place(c)) for c in group if c in clips]
    if gaited:
        loco = {g: _blend_space(f'BS_{name}_{g.capitalize()}', anims, skeleton, mesh,
                                have([g, f'{g}_turn_left', f'{g}_turn_right'])) for g in ('walk', 'run')}
    else:
        loco = {'locomotion': _blend_space(f'BS_{name}_Locomotion', anims, skeleton, mesh, have(LOCOMOTION), 'ForwardSpeed')}
    swim = _blend_space(f'BS_{name}_Swim', anims, skeleton, mesh, have(SWIM), 'Speed')
    air = {g: _blend_space(f'BS_{name}_{g.capitalize()}', anims, skeleton, mesh, have([g, f'{g}_turn_left', f'{g}_turn_right']))
           for g in ('fly', 'glide') if known.flies() and f'{g}_turn_left' in clips and f'{g}_turn_right' in clips}
    spaces = {**{k: v[0] for k, v in {**loco, **air}.items()}, **({'swim': swim[0]} if swim else {})}
    montages = {}
    for c in sorted(clips):
        if c.startswith(ACTIONS):
            montages[c] = _montage(f'AM_{name}_{c}', anims, skeleton, clips[c], *_at_the_ground(known.records.get(c, {})))[0]

    abp = _anim_blueprint(f'ABP_{name}', f'{creature_folder}/Blueprints', skeleton, mesh, graph.variables(known))
    path = abp.get_path_name()
    machine, states, transitions = graph.Machine(known, spaces).text()
    w = _dsl_call(unreal.AnimBlueprintDslToolset, 'Write', path, graph.ANIMGRAPH + '\n' + machine, '')
    warnings = list(w.warnings)
    inertial = _inertial(abp)
    w = _dsl_call(unreal.BlueprintDslToolset, 'Write', path, graph.event_graph(known), 'EventGraph')
    warnings += list(w.warnings)
    gone = ([] if swim else ['Swim']) + (['Locomotion'] if gaited else ['Walk', 'Run'])
    for stale in (f'{anims}/BS_{name}_{k}' for k in gone):     # the graph no longer uses it
        if unreal.EditorAssetLibrary.does_asset_exist(stale):
            unreal.EditorAssetLibrary.delete_asset(stale)
    compile_error, messages = None, []
    try:
        messages = list(unreal.BlueprintToolset.compile_blueprint(abp))
    except Exception as e:                                     # the toolset raises with the compiler's errors
        compile_error = str(e)
    unreal.EditorAssetLibrary.save_loaded_asset(abp)
    return {'abp': path, 'gait_states': gaited, 'locomotion_bs': loco, 'swim_bs': swim, 'flight_bs': air, 'montages': montages, 'states': states,
            'transitions': transitions, 'transition_kinds': inertial, 'clips_found': sorted(clips),
            'mmo_missing': [c for c in MMO_SET + (FLIGHT_SET if known.flies() else []) if c not in clips], 'declared_from': clips_json,
            'dsl_warnings': warnings, 'compiled': compile_error is None, 'compile_error': compile_error,
            'compile_messages': messages}
